"""The connector client: the request it builds, and how each way a request can end is told apart."""
from __future__ import annotations

import threading
import time

import pytest
from house import DONE, Router, answer, hub_error, said
from ovos_utils.fakebus import FakeBus

from thalovant_skill_sonos.connector import (
    ANSWER,
    ANSWER_MARGIN,
    CONNECTOR,
    HUB_ERRORS,
    REQUEST,
    ROUTER,
    ROUTER_DEADLINE,
    STAMP,
    TIMEOUT,
    UNROUTED,
    ConnectorLink,
    new_request_id,
    session_id_of,
)


@pytest.fixture
def bus() -> FakeBus:
    made = FakeBus()
    yield made
    made.close()


@pytest.fixture
def link(bus: FakeBus) -> ConnectorLink:
    made = ConnectorLink(bus, "thalovant-skill-sonos.thalovant", routed_wait=0.15, answer_wait=0.3)
    yield made
    made.close()


def test_the_request_is_addressed_to_the_router_and_keeps_the_stamp(bus, link) -> None:
    router = Router(bus)
    sentence = said("pause the music in the séjour", lang="fr-FR", device="41", session="tour-9")

    outcome = link.ask(sentence, "playback", {"value": "pause", "target": {"name": "séjour"}},
                       lang="fr-FR")

    request = router.last()
    assert request.msg_type == REQUEST
    assert request.data == {"request_id": outcome.request_id, "connector": CONNECTOR,
                            "verb": "playback", "lang": "fr-FR",
                            "args": {"value": "pause", "target": {"name": "séjour"}}}
    assert request.context["destination"] == ROUTER
    assert request.context["source"] == sentence.context["peer"]
    # The router's stamp is added to, never replaced: `device` is what binds the request.
    assert request.context[STAMP] == {"device": "41", "device_name": "client-41",
                                      "link": {"sonos": "online"},
                                      "request_id": outcome.request_id, "session_id": "tour-9"}
    assert STAMP in sentence.context and "request_id" not in sentence.context[STAMP]


def test_a_request_id_is_one_printable_word_and_never_repeats() -> None:
    ids = {new_request_id() for _ in range(500)}
    assert len(ids) == 500
    assert all(1 <= len(one) <= 128 and one.isascii() and one.isalnum() for one in ids)


def test_the_session_is_the_turn_s_own() -> None:
    assert session_id_of(said("next", session="tour-3")) == "tour-3"
    bare = said("next")
    bare.context.pop("session")
    assert session_id_of(bare) == "default"


def test_routed_then_answered(bus, link) -> None:
    router = Router(bus)
    router.default = answer("music_paused", player="Cuisine")
    outcome = link.ask(said("pause"), "playback", {"value": "pause"})
    assert outcome.kind == ANSWER
    assert outcome.answer["speech_key"] == "music_paused"
    assert outcome.hub_error is None
    assert link.in_flight() == 0


def test_an_answer_that_arrives_before_routed_still_counts(bus, link) -> None:
    router = Router(bus)
    router.mode = "hold"
    done: list = []
    worker = threading.Thread(target=lambda: done.append(link.ask(said("pause"), "playback", {})))
    worker.start()
    request = router.wait_for(1)[0]
    router.respond(request, DONE)
    router.routed(request)
    worker.join(2)
    assert done and done[0].kind == ANSWER


def test_no_router_at_all_is_told_apart_from_a_slow_home(bus, link) -> None:
    router = Router(bus)
    router.mode = "silent"
    started = time.monotonic()
    outcome = link.ask(said("pause"), "playback", {})
    assert outcome.kind == UNROUTED and outcome.answer is None
    assert time.monotonic() - started < 0.3  # the short wait, not the long one
    assert link.in_flight() == 0


def test_routed_and_never_answered_times_out(bus, link) -> None:
    router = Router(bus)
    router.mode = "routed"
    outcome = link.ask(said("pause"), "playback", {})
    assert outcome.kind == TIMEOUT and outcome.answer is None
    assert link.in_flight() == 0


def test_the_wait_outlasts_the_router_s_own_deadline() -> None:
    link = ConnectorLink(FakeBus(), "skill")
    try:
        assert ROUTER_DEADLINE == 12.0
        assert link.answer_wait == ROUTER_DEADLINE + ANSWER_MARGIN > ROUTER_DEADLINE + 1
    finally:
        link.close()


@pytest.mark.parametrize("code", sorted(HUB_ERRORS))
def test_a_hub_error_is_an_answer_that_names_itself(bus, link, code) -> None:
    router = Router(bus)
    router.default = hub_error(code)
    outcome = link.ask(said("pause"), "playback", {})
    assert outcome.kind == ANSWER and outcome.hub_error == code
    assert outcome.delivered is False


def test_a_dropped_link_says_whether_the_request_had_left(bus, link) -> None:
    router = Router(bus)
    router.default = hub_error("agent_unavailable", delivered=True)
    assert link.ask(said("pause"), "playback", {}).delivered is True


def test_a_bridge_error_is_not_a_hub_error(bus, link) -> None:
    router = Router(bus)
    router.default = answer("music_not_found", "error", "not_found", query="Zoé Bérubé")
    outcome = link.ask(said("play"), "play_media", {})
    assert outcome.kind == ANSWER and outcome.hub_error is None


def test_an_answer_to_another_request_is_ignored(bus, link) -> None:
    router = Router(bus)
    router.mode = "hold"
    done: list = []
    worker = threading.Thread(target=lambda: done.append(link.ask(said("pause"), "playback", {})))
    worker.start()
    request = router.wait_for(1)[0]
    router.routed(request)
    router.respond(request, answer("music_stopped"), request_id="somebody-else")
    router.respond(request, answer("music_next"), session="another-turn")
    assert not done
    router.respond(request, answer("music_paused"))
    worker.join(2)
    assert done[0].answer["speech_key"] == "music_paused"


def test_the_first_answer_wins_and_a_late_one_changes_nothing(bus, link) -> None:
    router = Router(bus)
    router.mode = "hold"
    done: list = []
    worker = threading.Thread(target=lambda: done.append(link.ask(said("pause"), "playback", {})))
    worker.start()
    request = router.wait_for(1)[0]
    router.respond(request, answer("music_paused"))
    router.respond(request, answer("music_stopped"))
    worker.join(2)
    assert done[0].answer["speech_key"] == "music_paused"
    router.respond(request, answer("music_stopped"))  # after the wait is gone: nothing to wake
    assert link.in_flight() == 0


def test_an_answer_after_the_timeout_is_not_kept_for_the_next_request(bus, link) -> None:
    router = Router(bus)
    router.mode = "routed"
    assert link.ask(said("pause"), "playback", {}).kind == TIMEOUT
    late = router.last()
    router.mode = "hold"
    done: list = []
    worker = threading.Thread(target=lambda: done.append(link.ask(said("next"), "playback", {})))
    worker.start()
    second = router.wait_for(2)[1]
    router.respond(late, answer("music_paused"))  # the first request's answer, far too late
    router.routed(second)
    assert not done
    router.respond(second, answer("music_next"))
    worker.join(2)
    assert done[0].answer["speech_key"] == "music_next"


def test_closing_releases_whoever_is_waiting(bus) -> None:
    link = ConnectorLink(bus, "skill", routed_wait=5, answer_wait=5)
    router = Router(bus)
    router.mode = "hold"
    done: list = []
    worker = threading.Thread(target=lambda: done.append(link.ask(said("pause"), "playback", {})))
    worker.start()
    router.wait_for(1)
    link.close()
    worker.join(2)
    assert done and done[0].kind != ANSWER
