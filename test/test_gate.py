"""Whose sentence it is: the gate on the router's stamp, in each link state, and the hand-back that
leaves exactly one skill answering on a hub that also runs the music, media, home and volume skills."""
from __future__ import annotations

import pytest
from house import SKILL_ID, said

PAUSE = "sonos.pause.music.intent"


def blacklisted(replayed) -> list:
    """The skills the replayed sentence leaves out."""
    return replayed.context["session"]["blacklisted_skills"]


def assert_handed_back(house, sentence: str) -> None:
    """Nothing said, nothing sent home, and the sentence back in the pipeline without this skill."""
    assert house.spoken() == []
    assert house.router.requests == []
    back = house.handed_back()
    assert len(back) == 1
    assert back[0].data["utterances"] == [sentence]
    assert SKILL_ID in blacklisted(back[0])


def test_online_sends_the_request_and_says_the_answer(house) -> None:
    house.hear(PAUSE, said("pause the music in the kitchen"))
    assert house.router.last().data["verb"] == "playback"
    assert house.spoken() == ["Paused."]
    assert house.handed_back() == []
    assert house.speech()[0].data["meta"]["thalovant_claimed"] is True


def test_offline_says_the_home_is_not_reachable_and_sends_nothing(house) -> None:
    house.hear(PAUSE, said("pause the music in the kitchen", sonos="offline"))
    assert house.router.requests == []
    assert house.spoken() == list(house.lines("link.offline", "en-US"))
    assert house.handed_back() == []
    assert "thalovant_claimed" not in (house.speech()[0].data.get("meta") or {})


def test_offline_in_french(house) -> None:
    house.hear(PAUSE, said("mets la musique en pause dans la cuisine", lang="fr-FR", sonos="offline"))
    assert house.spoken() == list(house.lines("link.offline", "fr-FR"))
    assert "passerelle" in house.spoken()[0]


@pytest.mark.parametrize("state", ["none", "unavailable", None, "ONLINE", "maybe", 1])
def test_a_household_without_a_sonos_link_is_never_claimed(house, state) -> None:
    house.hear(PAUSE, said("pause the music in the kitchen", sonos=state))
    assert_handed_back(house, "pause the music in the kitchen")


def test_a_hub_whose_router_says_nothing_is_never_claimed(house) -> None:
    house.hear(PAUSE, said("pause the sonos", stamped=False))
    assert_handed_back(house, "pause the sonos")


def test_a_stamp_that_names_another_device_is_not_believed(house) -> None:
    sentence = said("pause the sonos")
    sentence.context["thalovant_connector"]["device"] = "8"
    house.hear(PAUSE, sentence)
    assert_handed_back(house, "pause the sonos")


def test_a_link_the_client_wrote_itself_is_not_believed(house) -> None:
    sentence = said("pause the sonos", stamped=False)
    sentence.context["thalovant_connector"] = {"link": {"sonos": "online"}, "device": "7"}
    house.hear(PAUSE, sentence)
    assert_handed_back(house, "pause the sonos")


# -- beside the Music Assistant skill ---------------------------------------------------------

@pytest.mark.parametrize(("intent", "lang", "sentence"), [
    (PAUSE, "en-US", "pause the music"),  # no room: the home's music is Music Assistant's
    ("sonos.what.is.playing.intent", "en-US", "what is currently playing"),
    ("sonos.repeat.on.intent", "en-US", "enable repeat mode"),
    ("sonos.album.intent", "en-US", "play the album Rumours in the kitchen"),  # starting music
    ("sonos.station.intent", "en-US", "play the station FIP in the kitchen"),
    ("sonos.next.music.intent", "en-US", "next song in the kitchen"),  # skipping a track
    ("sonos.previous.music.intent", "en-US", "previous song in the kitchen"),
    ("sonos.track.intent", "fr-FR", "joue la chanson Formidable dans la cuisine"),
    (PAUSE, "fr-FR", "mets la musique en pause"),
])
def test_music_assistant_online_takes_its_sentences_when_sonos_is_not_said(
        house, intent, lang, sentence) -> None:
    house.hear(intent, said(sentence, lang=lang, music="online"))
    assert_handed_back(house, sentence)


@pytest.mark.parametrize(("intent", "lang", "sentence", "verb", "room"), [
    (PAUSE, "en-US", "pause the music in the kitchen", "playback", "kitchen"),
    ("sonos.stop.music.intent", "en-US", "stop the music in the kitchen", "playback", "kitchen"),
    ("sonos.mute.intent", "en-US", "mute the speaker in the kitchen", "mute", "kitchen"),
    ("sonos.volume.set.intent", "en-US", "set the volume to 30 in the kitchen", "volume", "kitchen"),
    ("sonos.what.is.playing.intent", "en-US", "what is playing in the kitchen", "now_playing", "kitchen"),
    ("sonos.group.intent", "en-US", "group the kitchen with the bedroom", "join", "kitchen"),
    ("sonos.repeat.on.intent", "en-US", "turn on repeat in the kitchen", "repeat", "kitchen"),
    (PAUSE, "fr-FR", "mets la musique en pause dans la cuisine", "playback", "cuisine"),
])
def test_music_assistant_online_leaves_what_names_a_room_and_is_not_its_own(
        house, intent, lang, sentence, verb, room) -> None:
    """Handed back, these were answered by no skill or by the wrong one (measured, see AUDIT.md)."""
    house.hear(intent, said(sentence, lang=lang, music="online"))
    assert house.handed_back() == []
    request = house.router.last().data
    assert request["verb"] == verb and request["args"]["target"] == {"name": room}


@pytest.mark.parametrize(("lang", "sentence", "target"), [
    ("en-US", "pause the sonos", None),
    ("en-US", "pause the music on the sonos", None),
    ("en-US", "pause the music on sonos", None),
    ("fr-FR", "mets le sonos en pause", None),
    ("fr-FR", "mets la musique en pause sur le sonos", None),
    ("de-DE", "Pausiere Musik auf Sonos", None),
    ("fa-IR", "موسیقی را روی سونوس مکث کن", None),
    ("uk-UA", "призупини музику на сонос", None),
])
def test_saying_sonos_keeps_the_sentence_even_with_music_assistant_online(
        house, lang, sentence, target) -> None:
    house.hear(PAUSE, said(sentence, lang=lang, music="online"))
    assert house.handed_back() == []
    request = house.router.last()
    assert request.data["verb"] == "playback"
    assert request.data["args"] == {"value": "pause"}  # "Sonos" names the system, not a room
    assert len(house.spoken()) == 1


@pytest.mark.parametrize("state", ["offline", "none", "unavailable", None])
def test_music_assistant_not_online_leaves_the_sentence_here(house, state) -> None:
    house.hear(PAUSE, said("pause the music in the kitchen", music=state))
    assert house.handed_back() == []
    assert house.router.last().data["args"] == {"value": "pause", "target": {"name": "kitchen"}}


def test_sonos_offline_with_music_assistant_online_still_hands_back(house) -> None:
    """Music Assistant can answer; this skill saying "not reachable" would be a second voice."""
    house.hear(PAUSE, said("pause the music", sonos="offline", music="online"))
    assert_handed_back(house, "pause the music")


# -- beside the Volume skill ------------------------------------------------------------------

VOLUME = [
    ("sonos.volume.up.intent", "en-US", "volume up", "raise the volume in the kitchen"),
    ("sonos.volume.down.intent", "en-US", "turn down the volume", "volume down in the kitchen"),
    ("sonos.volume.louder.intent", "en-US", "much louder", "much louder in the kitchen"),
    ("sonos.volume.quieter.intent", "en-US", "much quieter", "much quieter in the kitchen"),
    ("sonos.volume.set.intent", "en-US", "set the volume to 40", "set the volume to 40 in the kitchen"),
    ("sonos.mute.intent", "en-US", "mute", "mute the speaker in the kitchen"),
    ("sonos.unmute.intent", "en-US", "unmute", "unmute the speaker in the kitchen"),
    ("sonos.volume.up.intent", "fr-FR", "monte le son", "monte le son dans la cuisine"),
    ("sonos.mute.intent", "fr-FR", "coupe le son", "coupe le son dans la cuisine"),
]


@pytest.mark.parametrize(("intent", "lang", "bare", "roomed"), VOLUME)
def test_a_volume_sentence_without_a_room_is_the_device_s_own(house, intent, lang, bare, roomed) -> None:
    house.hear(intent, said(bare, lang=lang))
    assert_handed_back(house, bare)


@pytest.mark.parametrize(("intent", "lang", "bare", "roomed"), VOLUME)
def test_a_volume_sentence_with_a_room_is_sent(house, intent, lang, bare, roomed) -> None:
    house.hear(intent, said(roomed, lang=lang))
    assert house.handed_back() == []
    assert house.router.last().data["args"]["target"] in ({"name": "kitchen"}, {"name": "cuisine"})


@pytest.mark.parametrize(("intent", "lang", "sentence"), [
    ("sonos.volume.up.intent", "en-US", "turn up the sonos"),
    ("sonos.mute.intent", "en-US", "mute the sonos"),
    ("sonos.volume.down.intent", "fr-FR", "baisse le son du sonos"),
    ("sonos.volume.up.intent", "es-ES", "sube el volumen en sonos"),
])
def test_a_volume_sentence_that_says_sonos_is_sent_without_a_room(house, intent, lang, sentence) -> None:
    house.hear(intent, said(sentence, lang=lang))
    assert house.handed_back() == []
    assert "target" not in house.router.last().data["args"]


# -- sentences this skill cannot make a request of -------------------------------------------

def test_a_play_sentence_the_skill_cannot_read_a_title_from_is_handed_back(house) -> None:
    """A classifier names the intent and extracts nothing; a paraphrase leaves no title to send."""
    house.hear("sonos.album.intent", said("could you maybe put that record on downstairs"))
    assert_handed_back(house, "could you maybe put that record on downstairs")


def test_a_sentence_is_handed_back_only_once(house) -> None:
    sentence = said("pause the music", sonos="none")
    house.hear(PAUSE, sentence)
    replayed = house.handed_back()[0]
    house.hear(PAUSE, replayed)  # a pipeline that ignores the blacklist brings it back
    assert len(house.handed_back()) == 1
    assert house.spoken() == [] and house.router.requests == []


def test_a_broken_message_is_handed_back_not_answered(house) -> None:
    sentence = said("pause the sonos")
    sentence.context["thalovant_connector"] = "online"
    house.hear(PAUSE, sentence)
    assert house.spoken() == [] and house.router.requests == []


def test_a_level_that_is_no_number_is_explained_and_not_sent(house) -> None:
    house.hear("sonos.volume.set.intent", said("set the volume to banana in the kitchen"))
    assert house.router.requests == []
    assert house.spoken() == ["banana is not a volume I can set. Say a whole number from zero to one hundred."]


def test_a_level_out_of_range_is_explained_and_not_sent(house) -> None:
    house.hear("sonos.volume.set.intent", said("règle le volume à 140 dans la cuisine", lang="fr-FR"))
    assert house.router.requests == []
    assert house.spoken()[0].startswith("140 n'est pas un volume")


# -- what no intent stage matched: the fallback ----------------------------------------------

def test_the_fallback_is_one_rung_early_in_the_band(house) -> None:
    assert house.skill.FALLBACK_PRIORITY == 91
    assert house.skill.fallback_priority() == 91


def test_the_fallback_takes_a_line_of_the_skill_said_from_end_to_end(house) -> None:
    sentence = said("Play the station ICI Musique from Radio Communautaire Plus in the Cuisine")
    assert house.skill.can_answer(sentence) is True
    assert house.router.requests == []  # deciding sends nothing home
    assert house.skill.handle_fallback(sentence) is True
    assert house.router.last().data["args"] == {
        "target": {"name": "Cuisine"},
        "media": {"query": "ICI Musique", "type": "radio", "provider": "Radio Communautaire Plus"}}
    assert len(house.spoken()) == 1 and house.handed_back() == []


def test_the_fallback_takes_a_sentence_another_skill_publishes_and_gave_back(house) -> None:
    """ "pause the music" is the Music Assistant skill's line; here its link is not online."""
    sentence = said("pause the music")
    assert house.skill.can_answer(sentence) is True
    assert house.skill.handle_fallback(sentence) is True
    assert house.router.last().data["args"] == {"value": "pause"}


@pytest.mark.parametrize("sentence", [
    "what is the weather in the kitchen",
    "tell me a joke about speakers",
    "pause the music in the kitchen and then tell me the time",  # a line, and more: not ours
    "sonos",
    "",
])
def test_the_fallback_leaves_what_is_not_one_of_its_lines(house, sentence) -> None:
    heard = said(sentence)
    assert house.skill.can_answer(heard) is False
    assert house.skill.handle_fallback(heard) is False
    assert house.spoken() == [] and house.router.requests == []


@pytest.mark.parametrize("state", ["none", "unavailable", None, "ONLINE"])
def test_the_fallback_claims_nothing_in_a_household_without_a_sonos_link(house, state) -> None:
    sentence = said("pause the music in the kitchen", sonos=state)
    assert house.skill.can_answer(sentence) is False
    assert house.skill.handle_fallback(sentence) is False
    assert house.spoken() == [] and house.router.requests == []


def test_the_fallback_claims_nothing_on_a_hub_whose_router_says_nothing(house) -> None:
    assert house.skill.can_answer(said("pause the sonos", stamped=False)) is False


def test_the_fallback_leaves_music_assistant_its_sentences(house) -> None:
    assert house.skill.can_answer(said("pause the music", music="online")) is False
    assert house.skill.can_answer(said("next song in the kitchen", music="online")) is False
    assert house.skill.can_answer(said("pause the music in the kitchen", music="online")) is True
    assert house.skill.can_answer(said("pause the sonos", music="online")) is True


@pytest.mark.parametrize(("lang", "sentence"), [("en-US", "volume up"), ("en-US", "mute"),
                                                ("fr-FR", "monte le son")])
def test_the_fallback_leaves_the_device_s_own_volume(house, lang, sentence) -> None:
    heard = said(sentence, lang=lang)
    assert house.skill.can_answer(heard) is False
    assert house.skill.handle_fallback(heard) is False
    assert house.spoken() == [] and house.router.requests == []


def test_the_fallback_says_an_offline_home_is_not_reachable(house) -> None:
    sentence = said("mets la musique en pause dans la cuisine", lang="fr-FR", sonos="offline")
    assert house.skill.can_answer(sentence) is True
    assert house.skill.handle_fallback(sentence) is True
    assert house.router.requests == []
    assert house.spoken() == list(house.lines("link.offline", "fr-FR"))


def test_the_fallback_never_raises_on_a_broken_message(house) -> None:
    sentence = said("pause the sonos")
    sentence.data = None
    assert house.skill.can_answer(sentence) is False
    assert house.skill.handle_fallback(sentence) is False


def test_deciding_for_the_fallback_is_fast_once_the_lines_are_read(house) -> None:
    """The fallback stage asks every skill in turn and waits half a second for each."""
    import time

    house.skill.can_answer(said("pause the music in the kitchen"))
    started = time.perf_counter()
    for _ in range(20):
        house.skill.can_answer(said("play the album What's Going On by Marvin Gaye in the living room"))
        house.skill.can_answer(said("what is the weather in the kitchen"))
    assert (time.perf_counter() - started) / 40 < 0.05


# -- a sentence two readings fit ---------------------------------------------------------------

def test_an_unknown_room_is_worth_a_second_request_only_for_another_room() -> None:
    """A reading that takes the end of a title for a room is asked again without that room."""
    from house import answer

    from thalovant_skill_sonos import SonosSkill, verbs
    from thalovant_skill_sonos.connector import ANSWER, Outcome

    unknown = Outcome(ANSWER, "request", answer("music_player_unavailable", "error", "player_unavailable"))
    asked = verbs.play("Message", "track", "a Bottle")
    assert SonosSkill._ask_again(unknown, asked, verbs.play("Message in a Bottle", "track", None))
    assert not SonosSkill._ask_again(unknown, asked, verbs.play("Message in", "track", "a Bottle"))
    assert not SonosSkill._ask_again(unknown, asked, asked)


def test_an_unknown_room_is_not_asked_twice_when_the_plainer_reading_names_it_too(house) -> None:
    from house import answer

    house.router.default = answer("music_player_unavailable", "error", "player_unavailable",
                                  player="kitchen")
    house.hear("sonos.track.intent", said("play the song Stand by Me in the kitchen"))
    assert len(house.router.requests) == 1


def test_a_failure_that_is_not_about_a_name_is_not_asked_twice(house) -> None:
    from house import answer

    house.router.default = answer("music_failed", "error", "server")
    house.hear("sonos.track.intent", said("play the song Stand by Me in the kitchen"))
    assert len(house.router.requests) == 1


# -- what only a Sonos does, and the sentence as it was said ----------------------------------

@pytest.mark.parametrize(("intent", "lang", "sentence", "value"), [
    ("sonos.night.on.intent", "en-US", "turn on night mode in the living room", "night_on"),
    ("sonos.night.off.intent", "en-US", "disable night sound on the Kitchen", "night_off"),
    ("sonos.speech.on.intent", "en-US", "turn on speech enhancement in the living room", "speech_on"),
    ("sonos.tv.intent", "en-US", "change the Living Room to the television", "tv"),
    ("sonos.night.on.intent", "fr-FR", "active le mode nuit dans le séjour", "night_on"),
])
def test_what_only_a_sonos_does_is_kept_with_music_assistant_online(
        house, intent, lang, sentence, value) -> None:
    house.hear(intent, said(sentence, lang=lang, music="online"))
    assert house.handed_back() == []
    assert house.router.last().data["verb"] == "home_theater"
    assert house.router.last().data["args"]["value"] == value


def test_speaker_information_is_kept_with_music_assistant_online(house) -> None:
    house.hear("sonos.speaker.info.intent", said("give me information about the kitchen speaker",
                                                 music="online"))
    assert house.handed_back() == []
    assert house.router.last().data["verb"] == "speaker_info"


def test_what_only_a_sonos_does_is_still_not_claimed_without_a_sonos_link(house) -> None:
    house.hear("sonos.night.on.intent", said("turn on night mode", sonos="none", music="online"))
    assert_handed_back(house, "turn on night mode")


def test_a_sentence_is_handed_back_in_the_letters_it_was_said_in(house) -> None:
    """A stage gives the handler "play the album rumours…"; the next skill must get "Rumours"."""
    sentence = said("Play the album Rumours in the Kitchen", music="online")
    sentence.data["utterance"] = "play the album rumours in the kitchen"
    house.hear("sonos.album.intent", sentence)
    back = house.handed_back()
    assert len(back) == 1 and back[0].data["utterances"] == ["Play the album Rumours in the Kitchen"]
    assert SKILL_ID in blacklisted(back[0])


# -- the word lists that keep an intent away from a sentence ----------------------------------

@pytest.mark.parametrize(("intent", "lang", "sentence"), [
    ("sonos.group.intent", "en-US", "add Formidable to the queue"),
    ("sonos.group.intent", "en-US", "add 30 to my playlist"),
    ("sonos.group.intent", "fr-FR", "ajoute Formidable à la file d'attente"),
    ("sonos.group.intent", "en-US", "add Formidable to the music queue"),
    ("sonos.volume.up.intent", "fr-FR", "monte le son du film"),
    ("sonos.volume.down.intent", "fr-FR", "baisse le son du film"),
    ("sonos.tv.intent", "fr-FR", "mets un film au hasard sur la télé"),
])
def test_a_blacklisted_phrase_keeps_the_intent_away_even_from_one_of_its_lines(
        house, intent, lang, sentence) -> None:
    """ "add {room} to {room}" is a line of the skill, and no room is called "the queue"; "turn
    up the volume of {room}" is one too, and no room is called "the film"."""
    heard = said(sentence, lang=lang)
    assert house.skill.can_answer(heard) is False
    house.hear(intent, heard)
    assert_handed_back(house, sentence)


@pytest.mark.parametrize(("intent", "lang", "sentence"), [
    ("sonos.shuffle.off.intent", "en-US", "turn the lamps off"),
    ("sonos.what.is.playing.intent", "en-US", "what is on the calendar today"),
    ("sonos.volume.up.intent", "fr-FR", "allume la lampe du salon"),
])
def test_a_guess_of_a_stage_without_a_word_of_the_intent_is_handed_back(
        house, intent, lang, sentence) -> None:
    """A stage's nearest example can be far once other skills handed the sentence back."""
    house.hear(intent, said(sentence, lang=lang))
    assert_handed_back(house, sentence)


def test_a_paraphrase_that_holds_a_word_of_the_intent_is_taken(house) -> None:
    house.hear("sonos.next.music.intent", said("next on Office", speaker="office"))
    assert house.handed_back() == []
    assert house.router.last().data["args"] == {"value": "next", "target": {"name": "Office"}}


def test_a_language_without_word_lists_takes_what_the_stage_gives(house) -> None:
    house.hear("sonos.pause.music.intent", said("Musik bitte anhalten in der Küche", lang="de-DE",
                                                speaker="küche"))
    assert house.handed_back() == []
    assert house.router.last().data["args"] == {"value": "pause", "target": {"name": "Küche"}}


@pytest.mark.parametrize("lang", ["en-US", "fr-FR"])
def test_every_line_of_an_intent_holds_one_of_its_required_words(house, lang) -> None:
    """The stages drop an intent from a sentence that holds none: no line may lose its intent."""
    import re
    from pathlib import Path

    from ovos_spec_tools import expand

    import thalovant_skill_sonos

    intents = Path(thalovant_skill_sonos.__file__).parent / "locale" / lang / "intents"
    files = sorted(intents.glob("*.intent"))
    assert len(files) == 35
    for path in files:
        required = house.skill._phrases(path.name, "required", lang)
        assert required and not any(phrase.startswith(("one of", "a sentence")) for phrase in required)
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            for sentence in expand(line.strip()):
                bare = re.sub(r"\{\w+\}", "zzz", sentence)
                assert not house.skill._kept_away(path.name, [bare], lang, own_line=False), (path.name, sentence)


def test_saying_sonos_keeps_a_play_sentence_with_music_assistant_online(house) -> None:
    house.hear("sonos.album.intent", said("play the album Rumours on the Sonos", music="online"))
    assert house.handed_back() == []
    assert house.router.last().data["args"] == {"media": {"query": "Rumours", "type": "album"}}
