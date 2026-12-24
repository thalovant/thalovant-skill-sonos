"""Ask a household's Sonos through the hub's home router, and hand each answer to its own question.

A hub in the cloud cannot reach a speaker on a home network. The household's home bridge keeps an
outbound link to the hub, and the hub's home router carries each request to
the bridge of the household whose device spoke. This module is the skill's side of that exchange:

    skill  --thalovant.connector.request {request_id, connector, verb, args, lang}-->  router
    router --thalovant.connector.routed {request_id}-->                                skill
    router --thalovant.connector.response {request_id, origin, response_type, ...}-->  skill

Nothing here knows a household. A request is forwarded from the utterance it answers, so the
router's own stamp and the speaking connection travel with it, and the router decides where it
goes. Each wait is kept under its own ``request_id`` (a fresh 128-bit id), and an answer counts
only when it names that id AND the router's stamp on it names the session that asked. Two
households asking at the same moment, with the same session id and the same room name, can
therefore never read each other's answer: see ``test/test_households.py``.

The skill waits longer than everything under it. The router gives the bridge 12 seconds and
answers ``timeout`` itself after that, so the wait here is that deadline plus a margin.
"""
from __future__ import annotations

import logging
import threading
import uuid
from dataclasses import dataclass
from time import monotonic
from typing import Any

LOG = logging.getLogger(__name__)

#: The connector id of Sonos on the hub's router.
CONNECTOR = "sonos"

REQUEST = "thalovant.connector.request"
ROUTED = "thalovant.connector.routed"
RESPONSE = "thalovant.connector.response"
#: Where a request is addressed: the router, never a connection.
ROUTER = "thalovant.connector.router"
#: The context key the router owns: its stamp on an utterance, and its correlation on an answer.
STAMP = "thalovant_connector"

#: Seconds the router has to say ``routed`` (or to answer) before the skill decides that nothing
#: is routing. The router stamped the utterance a moment ago, so this is rarely reached; it is
#: long enough that a busy router is not mistaken for a missing one.
ROUTED_WAIT = 3.0
#: The router's own deadline for the bridge (the connector's ``request_timeout_s``).
ROUTER_DEADLINE = 12.0
#: Seconds waited beyond the router's deadline, so the router is always the first to give up.
#: Its timeout sweep runs twice a second, so its own ``timeout`` can be half a second late.
ANSWER_MARGIN = 1.5

#: What the ROUTER answers itself (``origin: "hub"``): the request never produced an answer at home.
HUB_ERRORS = frozenset({
    "not_linked",         # this household has no Sonos link on this hub
    "agent_unavailable",  # linked, but the home bridge is not connected (or dropped meanwhile)
    "busy",               # too many requests for this household just now
    "not_available",      # this device cannot use a household link
    "invalid_request",    # the router's own check refused the request
    "unsupported",        # the hub or the bridge does not know this connector or verb yet
    "timeout",            # the bridge did not answer within the router's deadline
})

#: How an exchange ended, as `Outcome.kind`.
ANSWER, UNROUTED, TIMEOUT = "answer", "unrouted", "timeout"

#: The longest request id the router accepts.
_MAX_REQUEST_ID = 128


@dataclass(frozen=True)
class Outcome:
    """How one request ended.

    ``kind`` is ``answer`` (``answer`` then holds the router's or the bridge's reply), ``unrouted``
    (nothing said ``routed`` and nothing answered: the hub's router is out of reach) or ``timeout``
    (it was routed and nothing came back in time).
    """

    kind: str
    request_id: str
    answer: dict | None = None

    @property
    def hub_error(self) -> str | None:
        """The router's OWN error code when the router answered instead of the home, else None.

        A bridge's error that uses the same word (``timeout`` from the speakers, ``unsupported``
        from the adapter) arrives with ``origin: "connector"`` and is not a hub error.
        """
        answer = self.answer
        if not isinstance(answer, dict) or answer.get("origin") != "hub":
            return None
        if answer.get("response_type") != "error":
            return None
        code = answer.get("error_code")
        return code if isinstance(code, str) and code in HUB_ERRORS else None

    @property
    def delivered(self) -> bool:
        """Whether the router had already SENT the request home when it answered
        ``agent_unavailable``: a verb that changes something may then have worked."""
        answer = self.answer
        return (isinstance(answer, dict) and answer.get("origin") == "hub"
                and answer.get("delivered") is True)


def new_request_id() -> str:
    """A fresh id for one request: 128 random bits, printable, no spaces."""
    return uuid.uuid4().hex


def session_id_of(message: Any) -> str:
    """The session id of the turn `message` belongs to, as the router will echo it."""
    context = getattr(message, "context", None)
    session = context.get("session") if isinstance(context, dict) else None
    if isinstance(session, dict):
        session_id = session.get("session_id")
        if isinstance(session_id, str) and session_id:
            return session_id
    return "default"


def _stamp(context: Any) -> dict:
    """The router's stamp in a message context, or {} when there is none."""
    stamp = context.get(STAMP) if isinstance(context, dict) else None
    return stamp if isinstance(stamp, dict) else {}


class _Wait:
    """One question in flight. Nothing in it names a household, a room or a device."""

    __slots__ = ("answer", "answered", "routed", "session_id")

    def __init__(self, session_id: str) -> None:
        """A wait for the answer to one request of the turn `session_id`."""
        self.session_id = session_id
        self.routed = threading.Event()
        self.answered = threading.Event()
        self.answer: dict | None = None


class ConnectorLink:
    """The skill's line to the hub's router: one listener per message type, one wait per request.

    The only state is the table of requests in flight, keyed by request id and emptied as each one
    ends. There is no "last request", no memory of an answer, and nothing keyed by a room, a
    device or a session alone.
    """

    def __init__(self, bus: Any, skill_id: str, *, routed_wait: float = ROUTED_WAIT,
                 answer_wait: float = ROUTER_DEADLINE + ANSWER_MARGIN) -> None:
        """Listen on `bus` for the router's two message types. `skill_id` names the sender."""
        self.bus = bus
        self.skill_id = skill_id
        self.routed_wait = float(routed_wait)
        self.answer_wait = float(answer_wait)
        self._waits: dict[str, _Wait] = {}
        self._lock = threading.Lock()
        self._handlers = ((ROUTED, self._on_routed), (RESPONSE, self._on_response))
        for event, handler in self._handlers:
            bus.on(event, handler)

    def close(self) -> None:
        """Stop listening and release every request still waiting."""
        for event, handler in self._handlers:
            try:
                self.bus.remove(event, handler)
            except Exception:
                LOG.debug("sonos: could not remove a listener", exc_info=True)
        with self._lock:
            waits, self._waits = list(self._waits.values()), {}
        for wait in waits:
            wait.routed.set()
            wait.answered.set()

    def in_flight(self) -> int:
        """How many requests are waiting for their answer right now."""
        with self._lock:
            return len(self._waits)

    # -- answers ------------------------------------------------------------------------------

    def _wait_for(self, message: Any) -> _Wait | None:
        """The wait `message` belongs to, or None: an id nobody here waits on, a stamp that names
        another request or another session, or no stamp at all."""
        data = getattr(message, "data", None)
        request_id = data.get("request_id") if isinstance(data, dict) else None
        if not isinstance(request_id, str) or not request_id:
            return None
        stamp = _stamp(getattr(message, "context", None))
        if stamp.get("request_id") not in (None, request_id):
            return None
        with self._lock:
            wait = self._waits.get(request_id)
        if wait is None or stamp.get("session_id") != wait.session_id:
            return None
        return wait

    def _on_routed(self, message: Any) -> None:
        """The router took a request of ours: its answer is now worth the long wait."""
        wait = self._wait_for(message)
        if wait is not None:
            wait.routed.set()

    def _on_response(self, message: Any) -> None:
        """Keep the first answer to a request of ours, and wake the handler waiting for it."""
        wait = self._wait_for(message)
        if wait is None or wait.answered.is_set():
            return  # not ours, or a second answer to a question already answered
        data = getattr(message, "data", None)
        wait.answer = dict(data) if isinstance(data, dict) else {}
        wait.routed.set()  # an answer is final whenever it arrives, before `routed` included
        wait.answered.set()

    # -- asking -------------------------------------------------------------------------------

    def request(self, message: Any, verb: str, args: dict | None, lang: str,
                request_id: str) -> Any:
        """The request for `verb`, forwarded from the utterance `message` and addressed to the router.

        `forward` keeps the context, so the speaking connection, its session and the router's own
        stamp travel with the request: the router routes on them and refuses a request that lost
        them. The correlation is ADDED to the stamp, never put in its place.
        """
        payload = {"request_id": request_id, "connector": CONNECTOR, "verb": verb,
                   "args": dict(args or {}), "lang": lang}
        request = message.forward(REQUEST, payload)
        context = dict(request.context or {})
        context["source"] = context.get("peer") or self.skill_id
        context["destination"] = ROUTER
        context[STAMP] = {**_stamp(context), "request_id": request_id,
                          "session_id": session_id_of(message)}
        request.context = context
        return request

    def ask(self, message: Any, verb: str, args: dict | None = None, *, lang: str = "en-US",
            request_id: str | None = None) -> Outcome:
        """Send `verb` for the household whose device said `message`, and wait for its answer.

        Blocks the calling handler for at most `routed_wait` seconds until the router says
        ``routed`` (or answers), then for at most `answer_wait` seconds more. The listener is in
        place before the request is put on the bus, and the wait is removed whatever happens.
        """
        request_id = request_id or new_request_id()
        if len(request_id) > _MAX_REQUEST_ID or any(c.isspace() for c in request_id):
            raise ValueError("a request id is at most 128 printable characters without spaces")
        wait = _Wait(session_id_of(message))
        with self._lock:
            if request_id in self._waits:
                raise ValueError("this request id is already waiting for its answer")
            self._waits[request_id] = wait
        kind, started = UNROUTED, monotonic()
        try:
            self.bus.emit(self.request(message, verb, args, lang, request_id))
            if not wait.routed.wait(self.routed_wait):
                return Outcome(UNROUTED, request_id)
            kind = TIMEOUT
            if not wait.answered.wait(max(0.0, self.answer_wait)) or wait.answer is None:
                return Outcome(TIMEOUT, request_id)
            kind = ANSWER
            return Outcome(ANSWER, request_id, wait.answer)
        finally:
            with self._lock:
                self._waits.pop(request_id, None)
            # One line per request, with the id the router logs too. No name, room or title.
            LOG.info("sonos: %s request %s: %s after %.1f s", verb, request_id, kind,
                     monotonic() - started)


__all__ = [
    "ANSWER", "ANSWER_MARGIN", "CONNECTOR", "HUB_ERRORS", "REQUEST", "RESPONSE", "ROUTED",
    "ROUTED_WAIT", "ROUTER", "ROUTER_DEADLINE", "STAMP", "TIMEOUT", "UNROUTED", "ConnectorLink",
    "Outcome", "new_request_id", "session_id_of",
]
