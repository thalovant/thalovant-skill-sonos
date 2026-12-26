"""A hub in miniature for the tests: the live skill, the bus it is on, and a fake home router.

The bus is OVOS' own `FakeBus` (through SkillKit's `skill_harness`), so a message emitted by the
skill reaches the fake router in the same thread, as on a real bus client's handler. The router
is SkillKit's `testing.FakeRouter`: the skill asks through SkillKit's client
(`thalovant_skillkit.connector.ConnectorLink`), and the kit ships the router that client is
tested against.
"""
from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from ovos_bus_client.message import Message
from thalovant_skillkit.connector import ANSWER_MARGIN, ROUTED_WAIT, ROUTER_DEADLINE
from thalovant_skillkit.connector import CONNECTOR as DIALECT
from thalovant_skillkit.testing import FakeRouter, message
from thalovant_skillkit.testing_ovos import skill_harness

from thalovant_skill_sonos import PROBE, PROBE_REPLY, SonosSkill

#: The message type of a request, where it is addressed, and the context key the router owns.
REQUEST, ROUTER, STAMP = DIALECT.request, DIALECT.router, DIALECT.stamp

SKILL_ID = "thalovant-skill-sonos.thalovant"
SPEAK = ("speak", "ovos.utterance.speak")
UTTERANCE = "recognizer_loop:utterance"

#: The stages of a session on a hub, in its order, by the names the public plugins give them.
STAGES = ["ovos-stop-pipeline-plugin-high", "ovos-converse-pipeline-plugin",
          "ovos-padatious-pipeline-plugin-high", "ovos-adapt-pipeline-plugin-high",
          "ovos-m2v-prototype-pipeline-high", "ovos-persona-pipeline-plugin-high",
          "ovos-m2v-prototype-pipeline-medium", "ovos-fallback-pipeline-plugin-low",
          "ovos-persona-pipeline-plugin-low"]
#: Another skill of the hub, for the sentences this one would hand back.
OTHER_SKILL = "another-skill.thalovant"

#: What the bridge answers when a test does not care: a plain success.
DONE = {"origin": "connector", "response_type": "action_done", "speech_key": "music_paused",
        "placeholders": {}}


def said(text: str, *, lang: str = "en-US", sonos: str | None = "online", music: str | None = None,
         device: str = "7", session: str | None = None, stamped: bool = True,
         **data: Any) -> Message:
    """A sentence as it reaches an intent handler on a hub: the utterance and the router's stamps.

    `sonos` and `music` are the household's link states as the router wrote them (None: the
    connector is not in the stamp at all). `stamped=False` is a hub whose router says nothing.
    """
    sent = message(text, lang=lang, session={"session_id": session or f"session-{device}",
                                             "lang": lang, "pipeline": list(STAGES)}, **data)
    sent.context["peer"] = f"android::{device}::mini::{session or device}"
    if stamped:
        who = {"device": device, "device_name": f"client-{device}"}
        links = {name: state for name, state in (("sonos", sonos), ("music_assistant", music))
                 if state is not None}
        sent.context["thalovant_home"] = {"link": "unavailable", **who}
        sent.context[STAMP] = {"link": links, **who}
    return sent


def answer(key: str, kind: str = "action_done", code: str | None = None, items: list | None = None,
           **placeholders: Any) -> dict:
    """A bridge answer for `key`, as the connector contract shapes it."""
    out: dict[str, Any] = {"origin": "connector", "response_type": kind, "speech_key": key,
                           "placeholders": placeholders}
    if code is not None:
        out["error_code"] = code
    if items is not None:
        out["items"] = items
    return out


#: One of the router's own errors (`origin: "hub"`): nothing at home answered.
hub_error = FakeRouter.hub_error


def home_router(bus: Any) -> FakeRouter:
    """SkillKit's fake home router on `bus`. It answers a plain success (`DONE`) unless a test
    sets `default`, `answers` (by verb) or `script` (the next requests, in order)."""
    router = FakeRouter(bus)
    router.default = dict(DONE)
    return router


class Pipeline:
    """What the hub's core does when the skill asks which intent a sentence would match.

    `taker` is the skill that would take a sentence this skill hands back: a skill id, None for
    nobody, or a function of the sentence that returns one of the two. `mode` "silent" is a core
    that does not know the question.
    """

    def __init__(self, bus: Any) -> None:
        """Listen for the skill's questions on `bus`."""
        self.bus = bus
        self.asked: list[Message] = []
        self.taker: Any = OTHER_SKILL
        self.mode = "answer"
        bus.on(PROBE, self.match)

    def close(self) -> None:
        """Stop listening."""
        self.bus.remove(PROBE, self.match)

    def match(self, question: Message) -> None:
        """Record one question and say which skill would take the sentence."""
        self.asked.append(question)
        if self.mode == "silent":
            return
        sentence = question.data.get("utterance")
        taker = self.taker(sentence) if callable(self.taker) else self.taker
        intent = {"skill_id": taker, "intent_name": f"{taker}:something"} if taker else None
        self.bus.emit(question.reply(PROBE_REPLY, {"intent": intent, "utterance": sentence}))


class House:
    """The live skill, its bus, a fake router, and everything the skill put on the bus."""

    def __init__(self, harness: Any) -> None:
        """Wrap a running `skill_harness`."""
        self.skill: SonosSkill = harness.skill
        self.bus = harness.bus
        self.router = home_router(self.bus)
        self.pipeline = Pipeline(self.bus)
        self.messages: list[Message] = []
        self._lock = threading.Lock()
        self.bus.on("message", self._record)

    @classmethod
    @contextmanager
    def open(cls) -> Iterator[House]:
        """A skill on a fake bus, shut down on the way out."""
        with skill_harness(SonosSkill, skill_id=SKILL_ID, scheduler=False) as harness:
            house = cls(harness)
            try:
                yield house
            finally:
                house.router.close()
                house.pipeline.close()

    def _record(self, serialized: str) -> None:
        """Keep every message that crosses the bus."""
        with self._lock:
            self.messages.append(Message.deserialize(serialized))

    def reset(self) -> None:
        """Forget what was recorded, and put back a router that answers and the real waits."""
        self.router.close()
        self.router = home_router(self.bus)
        self.pipeline.close()
        self.pipeline = Pipeline(self.bus)
        self.skill._probe_rest = 0.0
        link = self.skill.home
        link.routed_wait, link.answer_wait = ROUTED_WAIT, ROUTER_DEADLINE + ANSWER_MARGIN
        with self._lock:
            self.messages.clear()

    def of_type(self, *types: str) -> list[Message]:
        """What crossed the bus with one of these types, in order."""
        with self._lock:
            return [sent for sent in self.messages if sent.msg_type in types]

    def spoken(self) -> list[str]:
        """Every sentence the skill said."""
        return [str(sent.data.get("utterance") or "") for sent in self.of_type(*SPEAK)]

    def speech(self) -> list[Message]:
        """The speak messages themselves."""
        return self.of_type(*SPEAK)

    def handed_back(self) -> list[Message]:
        """The sentences the skill gave back to the other skills."""
        from thalovant_skillkit.handback import _utterance_topic

        # The replay goes out on the entry topic of whichever core is loaded in the process.
        return self.of_type(UTTERANCE, _utterance_topic())

    def hear(self, intent: str, sentence: Message) -> None:
        """Run the handler of `intent` (a file name) on `sentence`, as the pipeline would."""
        self.skill.handle_intent(intent, sentence)

    def lines(self, dialog: str, lang: str) -> tuple[str, ...]:
        """The lines `dialog` can say in `lang`, through the skill's own fallback chain."""
        return self.skill.locale_resources.dialog_lines(dialog, lang)
