"""The skill behind a real OVOS core, in English, French and Catalan.

The other suites call the handlers. Here a sentence enters the bus as an utterance, OVOS matches
it against the skill's published intent files with the stages a hub runs, in the hub's order
(without the prototype stage, which needs a download: `test_parsing.py` has it), and the request
that reaches the fake home router is checked letter for letter. It also proves the hand-back on a
real core: the sentence goes through the pipeline again and this skill is not asked twice.
"""
from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest

ovoscope = pytest.importorskip("ovoscope")

from house import SKILL_ID, Router, answer, said  # noqa: E402
from ovos_bus_client.message import Message  # noqa: E402
from ovos_bus_client.session import Session  # noqa: E402
from parsing import HUB  # noqa: E402
from thalovant_skillkit.testing_ovos import capture_turn, managed_minicroft  # noqa: E402

from thalovant_skill_sonos import SonosSkill  # noqa: E402

PIPELINE = [stage for stage in HUB if "m2v" not in stage]
pytestmark = pytest.mark.skipif(not ovoscope.is_pipeline_available(PIPELINE),
                                reason="needs the Padatious, Adapt, stop, converse and fallback stages")


@pytest.fixture(scope="module")
def croft() -> Iterator[Any]:
    # A hub's core waits for every skill of its image before it takes a sentence; here there is one.
    with managed_minicroft([SKILL_ID], extra_skills={SKILL_ID: SonosSkill}, default_pipeline=PIPELINE,
                           pipeline_config={"ready_gate": {"skills_required": False}},
                           lang="en-US", secondary_langs=["fr-FR", "ca-ES"], max_wait=120) as running:
        yield running


@pytest.fixture
def router(croft: Any) -> Iterator[Router]:
    made = Router(croft.bus)
    yield made
    made.close()


def utterance(text: str, lang: str, name: str, **stamps: Any) -> Message:
    """One utterance as the hub's router leaves it on the bus, with its own session."""
    session = Session(f"pipeline-{name}")
    session.lang = lang
    session.pipeline = PIPELINE
    source = said(text, lang=lang, **stamps)
    context = {**source.context, "session": session.serialize(), "source": "household-test",
               "destination": "skills"}
    return Message("recognizer_loop:utterance", {"utterances": [text], "lang": lang}, context)


def matched(turn: Any) -> list[str]:
    """The intents OVOS matched during a turn, this skill's only."""
    return [found.data.get("intent_name") or found.data.get("intent_type") or ""
            for found in turn.of_type("ovos.intent.matched")
            if found.data.get("skill_id") == SKILL_ID]


@pytest.mark.parametrize(("lang", "text", "verb", "args", "reply", "spoken"), [
    ("en-US", "Play the album Rumours in the Kitchen", "play_media",
     {"target": {"name": "Kitchen"}, "media": {"query": "Rumours", "type": "album"}},
     answer("music_playing_by", title="Rumours", artist="Fleetwood Mac", player="Kitchen"),
     {"Playing Rumours by Fleetwood Mac on Kitchen.", "Okay, Rumours by Fleetwood Mac on Kitchen."}),
    ("en-US", "turn up the volume in the kitchen", "volume",
     {"target": {"name": "kitchen"}, "value": 10, "mode": "relative"},
     answer("music_volume_up", level=40, player="Kitchen"), {"Volume up to 40 percent."}),
    ("en-US", "group the kitchen with the bedroom", "join",
     {"target": {"name": "kitchen"}, "other": {"name": "bedroom"}},
     answer("music_joined", player="Kitchen", other="Bedroom"), {"Kitchen and Bedroom now play together."}),
    ("fr-FR", "mets la musique en pause dans la cuisine", "playback",
     {"target": {"name": "cuisine"}, "value": "pause"},
     answer("music_paused", player="Cuisine"), {"C'est en pause."}),
    ("fr-FR", "Joue la chanson Formidable de Stromae sur Spotify dans le Bureau de Zoé", "play_media",
     {"target": {"name": "Bureau de Zoé"}, "media": {"query": "Formidable", "type": "track", "artist": "Stromae",
                                                     "provider": "Spotify"}},
     answer("music_playing_by", title="Formidable", artist="Stromae", player="Séjour"),
     {"Je joue Formidable de Stromae sur Séjour.", "D'accord, Formidable de Stromae sur Séjour."}),
    ("fr-FR", "active le mode nuit dans le séjour", "home_theater",
     {"target": {"name": "séjour"}, "value": "night_on"},
     answer("sonos_night_on", player="Séjour"), {"Le mode nuit est activé sur Séjour."}),
    ("ca-ES", "pausa la música a sonos", "playback", {"value": "pause"},
     answer("music_paused", player="Cuina"), {"Paused."}),
])
def test_a_sentence_goes_from_the_bus_to_the_router_and_back(
        croft, router, lang, text, verb, args, reply, spoken) -> None:
    router.default = reply
    turn = capture_turn(croft, utterance(text, lang, f"{lang}-{verb}"), timeout=20)
    assert matched(turn), "OVOS did not give the sentence to this skill"
    request = router.last().data
    assert (request["connector"], request["verb"]) == ("sonos", verb)
    assert request["args"] == args
    assert len(turn.spoken) == 1 and turn.spoken[0] in spoken
    speech = (turn.of_type("ovos.utterance.speak") or turn.of_type("speak"))[0]
    assert speech.data["lang"] == lang


def test_a_household_without_sonos_is_handed_back_and_not_asked_twice(croft, router) -> None:
    source = utterance("pause the music in the kitchen", "en-US", "no-link", sonos="none")
    turn = capture_turn(croft, source, timeout=20)
    assert router.requests == []
    assert turn.spoken == []
    assert len(matched(turn)) == 1  # matched once; the replay left this skill out
    replays = [again for again in turn.messages
               if again.msg_type in ("ovos.utterance.handle", "recognizer_loop:utterance")
               and SKILL_ID in ((again.context.get("session") or {}).get("blacklisted_skills") or [])]
    assert len(replays) == 1
    # With no other skill on this bus the replay ends unmatched; on a hub the next skill answers.
    assert turn.of_type("ovos.intent.unmatched") or turn.of_type("complete_intent_failure")


def test_an_offline_home_is_told_so_through_the_real_pipeline(croft, router) -> None:
    turn = capture_turn(croft, utterance("pause the music in the kitchen", "en-US", "offline", sonos="offline"),
                        timeout=20)
    assert router.requests == []
    assert turn.spoken == ["I can't reach your home right now. "
                           "Check that your Thalovant home bridge is switched on and online."]
