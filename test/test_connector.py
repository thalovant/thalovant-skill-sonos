"""How the skill asks through SkillKit's client of the home router, and how each end is said.

The send-and-wait is `thalovant_skillkit.connector.ConnectorLink`, with tests of its own in the
kit. What is checked here is the skill's side of it: the request it hands the link, the link it
builds (the kit's waits and cap, closed with the skill), each `Outcome.kind` told apart on the
way back, and the line a person hears for each. The router is SkillKit's `FakeRouter`.
"""
from __future__ import annotations

import threading
import time

import pytest
from house import DONE, REQUEST, ROUTER, SKILL_ID, STAMP, answer, home_router, hub_error, said
from thalovant_skillkit import connector as kit
from thalovant_skillkit.connector import (
    ANSWER,
    ANSWER_MARGIN,
    BUSY,
    CLOSED,
    HUB_ERROR,
    HUB_ERRORS,
    KINDS,
    MAX_IN_FLIGHT,
    ROUTED_WAIT,
    ROUTER_DEADLINE,
    TIMEOUT,
    UNROUTED,
    ConnectorLink,
    Outcome,
)
from thalovant_skillkit.testing import DeliveringBus, FakeBus
from thalovant_skillkit.testing_ovos import skill_harness

from thalovant_skill_sonos import HUB_DIALOGS, UNANSWERED, SonosSkill, hub_dialog, verbs
from thalovant_skill_sonos.verbs import CONNECTOR

PAUSE = verbs.playback("pause")
WHAT = "sonos.what.is.playing.intent"
PAUSE_INTENT = "sonos.pause.music.intent"


@pytest.fixture
def bus() -> DeliveringBus:
    return DeliveringBus()


@pytest.fixture
def link(bus: DeliveringBus) -> ConnectorLink:
    made = ConnectorLink(bus, SKILL_ID, routed_wait=0.15, answer_wait=0.3)
    yield made
    made.close()


def ask_in_thread(link: ConnectorLink, sentence, verb: str = "playback") -> tuple[threading.Thread, list]:
    """One request on its own thread, as a handler of the hub is; and where its outcome lands."""
    done: list = []
    worker = threading.Thread(target=lambda: done.append(link.ask(sentence, CONNECTOR, verb, {})),
                              daemon=True)
    worker.start()
    return worker, done


# -- the request the skill sends ----------------------------------------------------------------

def test_the_connector_is_sonos() -> None:
    assert CONNECTOR == "sonos"


def test_the_request_names_sonos_is_addressed_to_the_router_and_keeps_the_stamp(house) -> None:
    sentence = said("mets la musique en pause dans le séjour", lang="fr-FR", device="41",
                    session="tour-9")
    house.hear(PAUSE_INTENT, sentence)

    request = house.router.last()
    assert request.msg_type == REQUEST == "thalovant.connector.request"
    request_id = request.data["request_id"]
    assert request.data == {"request_id": request_id, "connector": "sonos", "verb": "playback",
                            "lang": "fr-FR",
                            "args": {"value": "pause", "target": {"name": "séjour"}}}
    assert len(request_id) == 32 and set(request_id) <= set("0123456789abcdef")
    assert request.context["destination"] == ROUTER == "thalovant.connector.router"
    assert request.context["source"] == sentence.context["peer"]
    # The router's stamp is added to, never replaced: `device` is what binds the request.
    assert request.context[STAMP] == {"device": "41", "device_name": "client-41",
                                      "link": {"sonos": "online"},
                                      "request_id": request_id, "session_id": "tour-9"}
    assert STAMP in sentence.context and "request_id" not in sentence.context[STAMP]


def test_no_two_requests_share_an_id(house) -> None:
    for _ in range(40):
        house.hear(PAUSE_INTENT, said("pause the music"))
    ids = [request.data["request_id"] for request in house.router.requests]
    assert len(ids) == len(set(ids)) == 40


def test_the_language_sent_is_the_sentence_s_own(house) -> None:
    for lang, sentence in (("en-US", "pause the music"), ("fr-FR", "mets la musique en pause")):
        house.reset()
        house.hear(PAUSE_INTENT, said(sentence, lang=lang))
        assert house.router.last().data["lang"] == lang


# -- the link the skill builds ------------------------------------------------------------------

def test_the_skill_s_link_is_the_kit_s_with_the_kit_s_numbers(house) -> None:
    link = house.skill.home
    assert type(link) is ConnectorLink
    assert link.skill_id == SKILL_ID and link.bus is house.bus
    # The numbers the skill's own client had, to the tenth of a second.
    assert (ROUTED_WAIT, ROUTER_DEADLINE, ANSWER_MARGIN) == (3.0, 12.0, 1.5)
    assert (link.routed_wait, link.answer_wait) == (3.0, 13.5)
    assert link.max_in_flight == MAX_IN_FLIGHT == 4
    assert link.validate is None  # `verbs` refuses a bad request before the link is asked


def test_the_link_is_made_before_any_sentence_can_arrive_and_closed_with_the_skill() -> None:
    with skill_harness(SonosSkill, skill_id=SKILL_ID, scheduler=False) as harness:
        link = harness.skill.home
        assert isinstance(link, ConnectorLink) and link.closed is False
        harness.skill.initialize()  # a second call keeps the link it has
        assert harness.skill.home is link
    assert link.closed is True
    # A sentence that comes after the unload is not sent.
    assert link.ask(said("pause"), CONNECTOR, "playback", {}).kind == CLOSED


def test_a_skill_that_is_unloaded_lets_go_of_whoever_waits(bus) -> None:
    link = ConnectorLink(bus, SKILL_ID, routed_wait=5, answer_wait=5)
    router = home_router(bus)
    router.mode = "hold"
    worker, done = ask_in_thread(link, said("pause"))
    router.wait_for(1)
    started = time.monotonic()
    link.close()
    worker.join(2)
    assert done and done[0].kind == CLOSED and done[0].answer is None
    assert time.monotonic() - started < 1


# -- how a request can end ----------------------------------------------------------------------

def test_routed_then_answered(bus, link) -> None:
    router = home_router(bus)
    router.default = answer("music_paused", player="Cuisine")
    outcome = link.ask(said("pause"), CONNECTOR, "playback", {"value": "pause"})
    assert outcome.kind == ANSWER
    assert outcome.answer["speech_key"] == "music_paused"
    assert outcome.answer["placeholders"] == {"player": "Cuisine"}
    assert outcome.hub_error is None
    assert link.in_flight() == 0


def test_an_answer_that_arrives_before_routed_still_counts(bus, link) -> None:
    router = home_router(bus)
    router.mode = "hold"
    worker, done = ask_in_thread(link, said("pause"))
    request = router.wait_for(1)[0]
    router.respond(request, DONE)
    router.routed(request)
    worker.join(2)
    assert done and done[0].kind == ANSWER


def test_no_router_at_all_is_told_apart_from_a_slow_home(bus, link) -> None:
    router = home_router(bus)
    router.mode = "silent"
    started = time.monotonic()
    outcome = link.ask(said("pause"), CONNECTOR, "playback", {})
    assert outcome.kind == UNROUTED and outcome.answer is None
    assert time.monotonic() - started < 0.3  # the short wait, not the long one
    assert link.in_flight() == 0


def test_routed_and_never_answered_times_out(bus, link) -> None:
    router = home_router(bus)
    router.mode = "routed"
    outcome = link.ask(said("pause"), CONNECTOR, "playback", {})
    assert outcome.kind == TIMEOUT and outcome.answer is None
    assert link.in_flight() == 0


@pytest.mark.parametrize("code", sorted(HUB_ERRORS))
def test_a_router_error_is_its_own_kind_and_names_itself(bus, link, code) -> None:
    router = home_router(bus)
    router.default = hub_error(code)
    outcome = link.ask(said("pause"), CONNECTOR, "playback", {})
    assert outcome.kind == HUB_ERROR and outcome.hub_error == code
    assert outcome.delivered is False


def test_the_router_errors_are_the_ones_the_skill_has_a_line_for() -> None:
    assert set(HUB_DIALOGS) == set(HUB_ERRORS)


def test_a_dropped_link_says_whether_the_request_had_left(bus, link) -> None:
    router = home_router(bus)
    router.default = hub_error("agent_unavailable", delivered=True)
    assert link.ask(said("pause"), CONNECTOR, "playback", {}).delivered is True


def test_a_bridge_error_is_not_a_router_error(bus, link) -> None:
    router = home_router(bus)
    router.default = answer("music_not_found", "error", "not_found", query="Zoé Bérubé")
    outcome = link.ask(said("play"), CONNECTOR, "play_media", {})
    assert outcome.kind == ANSWER and outcome.hub_error is None


def test_an_answer_to_another_request_or_another_turn_is_ignored(bus, link) -> None:
    router = home_router(bus)
    router.mode = "hold"
    worker, done = ask_in_thread(link, said("pause"))
    request = router.wait_for(1)[0]
    router.routed(request)
    router.respond(request, answer("music_stopped"), request_id="somebody-else")
    router.respond(request, answer("music_next"), session_id="another-turn")
    router.respond(request, answer("music_resumed"), stamp=False)  # nothing of the router's on it
    assert not done
    router.respond(request, answer("music_paused"))
    worker.join(2)
    assert done[0].answer["speech_key"] == "music_paused"


def test_the_first_answer_wins_and_a_late_one_changes_nothing(bus, link) -> None:
    router = home_router(bus)
    router.mode = "hold"
    worker, done = ask_in_thread(link, said("pause"))
    request = router.wait_for(1)[0]
    router.respond(request, answer("music_paused"))
    router.respond(request, answer("music_stopped"))
    worker.join(2)
    assert done[0].answer["speech_key"] == "music_paused"
    router.respond(request, answer("music_stopped"))  # after the wait is gone: nothing to wake
    assert link.in_flight() == 0


def test_an_answer_after_the_timeout_is_not_kept_for_the_next_request(bus, link) -> None:
    router = home_router(bus)
    router.mode = "routed"
    assert link.ask(said("pause"), CONNECTOR, "playback", {}).kind == TIMEOUT
    late = router.last()
    router.mode = "hold"
    worker, done = ask_in_thread(link, said("next"))
    second = router.wait_for(2)[1]
    router.respond(late, answer("music_paused"))  # the first request's answer, far too late
    router.routed(second)
    assert not done
    router.respond(second, answer("music_next"))
    worker.join(2)
    assert done[0].answer["speech_key"] == "music_next"


def test_a_fifth_request_while_four_wait_is_not_sent(bus) -> None:
    link = ConnectorLink(bus, SKILL_ID, routed_wait=5, answer_wait=5)
    router = home_router(bus)
    router.mode = "hold"
    waiting = [ask_in_thread(link, said("pause", device=str(100 + n))) for n in range(4)]
    requests = router.wait_for(4)
    assert link.in_flight() == 4

    started = time.monotonic()
    fifth = link.ask(said("pause", device="105"), CONNECTOR, "playback", {})
    assert fifth.kind == BUSY and fifth.answer is None
    assert time.monotonic() - started < 0.5  # told at once: it waits for nothing
    assert len(router.requests) == 4  # and nothing reached the router

    for request in requests:
        router.respond(request, DONE)
    for worker, done in waiting:
        worker.join(2)
        assert done and done[0].kind == ANSWER
    # A place is free again.
    router.mode = "answer"
    assert link.ask(said("pause", device="105"), CONNECTOR, "playback", {}).kind == ANSWER
    link.close()


class NotConnected(DeliveringBus):
    """A bus client that says itself that it is not connected."""

    connected_event = threading.Event()  # never set


def test_a_bus_that_is_not_connected_is_a_hub_out_of_reach_and_nothing_is_sent() -> None:
    bus = NotConnected()
    router = home_router(bus)
    link = ConnectorLink(bus, SKILL_ID, routed_wait=5, answer_wait=5)
    started = time.monotonic()
    outcome = link.ask(said("pause"), CONNECTOR, "playback", {})
    assert outcome.kind == UNROUTED
    assert time.monotonic() - started < 0.5 and router.requests == []
    link.close()


class Broken(FakeBus):
    """A bus that cannot send."""

    def emit(self, msg) -> None:
        raise ConnectionError("the socket is gone")


def test_a_bus_that_cannot_send_is_a_hub_out_of_reach_too() -> None:
    link = ConnectorLink(Broken(), SKILL_ID, routed_wait=5, answer_wait=5)
    assert link.ask(said("pause"), CONNECTOR, "playback", {}).kind == UNROUTED
    assert link.in_flight() == 0


# -- what a person hears for each end -----------------------------------------------------------

def test_every_end_without_an_answer_has_a_line() -> None:
    assert set(UNANSWERED) == set(KINDS) - {ANSWER, HUB_ERROR}
    assert UNANSWERED == {UNROUTED: "hub.unreachable", TIMEOUT: "link.timeout",
                          CLOSED: "link.timeout", BUSY: "error.busy"}
    assert HUB_DIALOGS["busy"] == UNANSWERED[BUSY]  # the router's own "busy" is said the same


@pytest.mark.parametrize(("mode", "dialog"), [("silent", "hub.unreachable"), ("routed", "link.timeout")])
@pytest.mark.parametrize("lang", ["en-US", "fr-FR"])
def test_a_request_nobody_answers_is_said_by_how_it_ended(house, mode, dialog, lang) -> None:
    link = house.skill.home
    link.routed_wait, link.answer_wait = 0.1, 0.2
    house.router.mode = mode
    sentence = "pause the music" if lang == "en-US" else "mets la musique en pause"
    house.hear(PAUSE_INTENT, said(sentence, lang=lang))
    assert house.handed_back() == []
    assert house.spoken() == list(house.lines(dialog, lang))


@pytest.mark.parametrize("code", sorted(HUB_ERRORS))
def test_a_router_error_is_said_by_its_code(house, code) -> None:
    house.router.default = hub_error(code)
    house.hear(PAUSE_INTENT, said("pause the music"))
    assert house.spoken() == list(house.lines(HUB_DIALOGS[code], "en-US"))


def test_a_fifth_household_asking_while_four_wait_is_told_to_try_again(house) -> None:
    """The cap of the kit's link: four requests wait, the fifth is not sent and hears the line of
    the router's own "busy". The four are answered as if nobody else had asked."""
    house.router.mode = "hold"
    workers = []
    for n in range(4):
        sentence = said("what is playing in the kitchen", device=str(301 + n), session="default")
        worker = threading.Thread(target=house.hear, args=(WHAT, sentence), daemon=True)
        worker.start()
        workers.append(worker)
    requests = house.router.wait_for(4)
    assert house.skill.home.in_flight() == 4

    house.hear(WHAT, said("what is playing in the kitchen", device="305", session="default"))
    assert len(house.router.requests) == 4
    told = {speech.context["thalovant_home"]["device"]: speech.data["utterance"]
            for speech in house.speech()}
    assert told == {"305": "Too many requests right now. Try again in a moment."}
    assert "thalovant_claimed" not in (house.speech()[0].data.get("meta") or {})

    for request in requests:
        device = request.context["thalovant_home"]["device"]
        house.router.respond(request, answer("music_now_playing", "query_answer",
                                             title=f"Chanson {device}"))
    for worker in workers:
        worker.join(3)
        assert not worker.is_alive()
    told = {speech.context["thalovant_home"]["device"]: speech.data["utterance"]
            for speech in house.speech()}
    assert told == {"305": "Too many requests right now. Try again in a moment.",
                    **{str(301 + n): f"Chanson {301 + n}, on kitchen." for n in range(4)}}
    assert house.skill.home.in_flight() == 0


def test_a_request_that_was_waiting_when_the_skill_was_unloaded_is_said_as_a_timeout() -> None:
    """What a person heard before the kit told this end apart: the line of a timeout, at once."""
    from house import House

    with skill_harness(SonosSkill, skill_id=SKILL_ID, scheduler=False) as harness:
        house = House(harness)
        house.router.mode = "hold"
        worker = threading.Thread(target=house.hear, args=(PAUSE_INTENT, said("pause the music")),
                                  daemon=True)
        worker.start()
        house.router.wait_for(1)
        harness.skill.home.close()
        worker.join(3)
        assert not worker.is_alive()
        assert house.spoken() == list(house.lines("link.timeout", "en-US"))
        house.router.close()
        house.pipeline.close()


# -- the router's own answers, as this skill reads them -------------------------------------------

def test_a_hub_answer_that_is_no_error_is_a_plain_failure() -> None:
    """The router's own answers are errors. One that is not is nothing this version knows, even
    with a code it has a line for."""
    odd = Outcome(HUB_ERROR, "r1", {"origin": "hub", "response_type": "action_done",
                                    "error_code": "busy"})
    assert hub_dialog(odd, PAUSE) == "music.failed"
    assert hub_dialog(Outcome(HUB_ERROR, "r1", hub_error("busy")), PAUSE) == "error.busy"


def test_a_hub_code_of_a_newer_router_is_a_plain_failure() -> None:
    newer = Outcome(HUB_ERROR, "r1", hub_error("new_one"))
    assert newer.hub_error == kit.OTHER_HUB_ERROR
    assert hub_dialog(newer, PAUSE) == "music.failed"


def test_lost_is_said_only_for_a_request_that_left_and_changes_something() -> None:
    left = Outcome(HUB_ERROR, "r1", hub_error("agent_unavailable", delivered=True))
    stayed = Outcome(HUB_ERROR, "r1", hub_error("agent_unavailable", delivered=False))
    assert hub_dialog(left, PAUSE) == "link.lost"
    assert hub_dialog(left, verbs.now_playing(None)) == "link.offline"  # a question changes nothing
    assert hub_dialog(stayed, PAUSE) == "link.offline"
    # `delivered` belongs to a dropped link: beside another code it says nothing.
    assert hub_dialog(Outcome(HUB_ERROR, "r1", {**hub_error("timeout"), "delivered": True}),
                      PAUSE) == "link.timeout"


def test_an_outcome_without_an_answer_is_never_read_as_one(house) -> None:
    for kind in (ANSWER, HUB_ERROR):  # neither can be built by the link; said as a timeout
        house.reset()
        assert house.skill.speak_outcome(said("…"), PAUSE, Outcome(kind, "r1", None), "en-US") is False
        assert house.spoken() == list(house.lines("link.timeout", "en-US"))
