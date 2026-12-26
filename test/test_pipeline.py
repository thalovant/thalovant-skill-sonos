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

from house import SKILL_ID, answer, home_router, said  # noqa: E402
from ovos_bus_client.message import Message  # noqa: E402
from ovos_bus_client.session import Session  # noqa: E402
from ovos_workshop.intents import IntentBuilder  # noqa: E402
from ovos_workshop.skills.ovos import OVOSSkill  # noqa: E402
from parsing import HUB  # noqa: E402
from thalovant_skillkit.testing import FakeRouter  # noqa: E402
from thalovant_skillkit.testing_ovos import capture_turn, managed_minicroft  # noqa: E402

from thalovant_skill_sonos import SonosSkill  # noqa: E402

PIPELINE = [stage for stage in HUB if "m2v" not in stage]
pytestmark = pytest.mark.skipif(not ovoscope.is_pipeline_available(PIPELINE),
                                reason="needs the Padatious, Adapt, stop, converse and fallback stages")
#: A second skill on the same core, as a hub has many.
NEIGHBOUR = "neighbour-skill.test"


class Neighbour(OVOSSkill):
    """A skill that takes any sentence holding "comes next", through the keyword stage."""

    def initialize(self) -> None:
        """Register the one keyword intent."""
        for lang in ("en-US", "fr-FR"):
            self.register_vocabulary("comes next", "NeighbourWords", lang=lang)
        self.register_intent(IntentBuilder("NeighbourIntent").require("NeighbourWords"), self.answer)

    def answer(self, message: Message) -> None:
        """Say that this skill answered."""
        self.speak("The neighbour answers.")


@pytest.fixture(scope="module")
def croft() -> Iterator[Any]:
    # A hub's core waits for every skill of its image before it takes a sentence; here there are two.
    with managed_minicroft([SKILL_ID, NEIGHBOUR],
                           extra_skills={SKILL_ID: SonosSkill, NEIGHBOUR: Neighbour},
                           default_pipeline=PIPELINE,
                           pipeline_config={"ready_gate": {"skills_required": False}},
                           lang="en-US", secondary_langs=["fr-FR", "ca-ES"], max_wait=120) as running:
        yield running


@pytest.fixture
def router(croft: Any) -> Iterator[FakeRouter]:
    made = home_router(croft.bus)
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
    # The second round of verbs. Catalan above has a file without a sentence for each of them.
    ("en-US", "set a sleep timer for 30 minutes in the kitchen", "sleep_timer",
     {"target": {"name": "kitchen"}, "minutes": 30},
     answer("sonos_sleep_set", player="Kitchen", minutes=30), {"The music in Kitchen stops in 30 minutes."}),
    ("en-US", "skip forward 30 seconds in the kitchen", "seek",
     {"target": {"name": "kitchen"}, "value": "forward", "seconds": 30},
     answer("sonos_seek_done", player="Kitchen"), {"Done."}),
    ("en-US", "set the bass to minus 3 in the kitchen", "tone",
     {"target": {"name": "kitchen"}, "setting": "bass", "value": -3, "mode": "absolute"},
     answer("sonos_bass_set", player="Kitchen", level=-3), {"Bass is at minus 3 in Kitchen."}),
    ("en-US", "turn off the status light on the kitchen speaker", "device_option",
     {"target": {"name": "kitchen"}, "setting": "status_light", "value": "off"},
     answer("sonos_light_off", player="Kitchen"), {"The status light is off in Kitchen."}),
    ("en-US", "move the music from the kitchen to the bedroom", "transfer",
     {"target": {"name": "bedroom"}, "other": {"name": "kitchen"}},
     answer("music_transferred", player="Bedroom"), {"The music is now playing in Bedroom."}),
    ("fr-FR", "mets une minuterie de sommeil de 45 minutes dans le Bureau de Zoé", "sleep_timer",
     {"target": {"name": "Bureau de Zoé"}, "minutes": 45},
     answer("sonos_sleep_set", player="Bureau de Zoé", minutes=45),
     {"La musique s'arrêtera dans 45 minutes sur Bureau de Zoé."}),
    ("fr-FR", "quelle est la prochaine chanson dans le séjour", "queue_next_up",
     {"target": {"name": "séjour"}},
     answer("sonos_next_up", "query_answer", title="Formidable", artist="Stromae", player="Séjour"),
     {"Ensuite sur Séjour : Formidable de Stromae."}),
    ("fr-FR", "quel est le niveau de batterie de la cuisine", "battery",
     {"target": {"name": "cuisine"}},
     answer("sonos_battery", "query_answer", player="Cuisine", percent=64),
     {"La batterie de Cuisine est à 64 pour cent."}),
    # The room goes out as it was said, without its article, with the language of the sentence:
    # the home, which knows the rooms' names, is the one that finds "Office" behind « bureau ».
    ("fr-FR", "qu'est-ce qui joue dans le bureau", "now_playing", {"target": {"name": "bureau"}},
     answer("music_player_unavailable", "error", "player_unavailable", player="bureau"),
     {"Je n'arrive pas à joindre une enceinte Sonos appelée bureau."}),
])
def test_a_sentence_goes_from_the_bus_to_the_router_and_back(
        croft, router, lang, text, verb, args, reply, spoken) -> None:
    router.default = reply
    turn = capture_turn(croft, utterance(text, lang, f"{lang}-{verb}"), timeout=20)
    assert matched(turn), "OVOS did not give the sentence to this skill"
    request = router.last().data
    assert (request["connector"], request["verb"]) == ("sonos", verb)
    assert request["args"] == args and request["lang"] == lang
    assert len(turn.spoken) == 1 and turn.spoken[0] in spoken, turn.spoken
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


# -- with Music Assistant online: the core is asked who else would take the sentence -------------

def test_with_music_assistant_online_a_sentence_no_other_skill_takes_is_answered_here(
        croft, router) -> None:
    """Handed back, "what is the next song" reached nobody on this core: it is asked first."""
    router.default = answer("sonos_next_up", "query_answer", title="Formidable", artist="Stromae",
                            player="Séjour")
    turn = capture_turn(croft, utterance("what is the next song", "en-US", "asked-nobody",
                                         music="online"), timeout=20)
    assert [(sent.data["verb"], sent.data["args"]) for sent in router.requests] == [
        ("queue_next_up", {})]
    assert len(turn.spoken) == 1 and "Formidable" in turn.spoken[0]
    assert turn.of_type("intent.service.intent.reply")[0].data["intent"] is None
    # The question was asked in a session of its own: the person's session keeps this skill.
    asked = turn.of_type("intent.service.intent.get")[0].context["session"]
    assert asked["session_id"].endswith(":sonos_probe")
    assert SKILL_ID in asked["blacklisted_skills"]
    assert all("padatious" in stage or "adapt" in stage for stage in asked["pipeline"])


def test_with_music_assistant_online_a_sentence_another_skill_takes_is_handed_to_it(
        croft, router) -> None:
    """ "what comes next" is a line of this skill and holds the neighbour's keyword."""
    turn = capture_turn(croft, utterance("what comes next", "en-US", "asked-somebody",
                                         music="online"), timeout=20)
    assert router.requests == []
    assert turn.spoken == ["The neighbour answers."]
    found = turn.of_type("intent.service.intent.reply")[0].data["intent"]
    assert found["skill_id"] == NEIGHBOUR


def test_without_music_assistant_nothing_is_asked_and_the_sentence_is_answered_here(
        croft, router) -> None:
    router.default = answer("sonos_queue_empty", "query_answer", player="Séjour")
    turn = capture_turn(croft, utterance("what comes next", "en-US", "not-asked"), timeout=20)
    assert [sent.data["verb"] for sent in router.requests] == ["queue_next_up"]
    assert turn.of_type("intent.service.intent.get") == []
    assert len(turn.spoken) == 1
