"""Whose sentence it is: the gate on the router's stamp, in each link state, and the hand-back that
leaves exactly one skill answering on a hub that also runs the music, media, home, volume, timer
and alarm skills."""
from __future__ import annotations

import pytest
from house import OTHER_SKILL, SKILL_ID, said

import thalovant_skill_sonos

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
    """The hub's stages say another skill would take the sentence: it is handed back."""
    house.hear(intent, said(sentence, lang=lang, music="online"))
    assert_handed_back(house, sentence)
    assert [asked.data["utterance"] for asked in house.pipeline.asked] == [sentence]


@pytest.mark.parametrize(("intent", "lang", "sentence", "verb"), [
    ("sonos.next.music.intent", "en-US", "next song in the kitchen", "playback"),
    ("sonos.what.is.playing.intent", "en-US", "what is currently playing", "now_playing"),
    ("sonos.repeat.on.intent", "en-US", "enable repeat mode", "repeat"),
    ("sonos.service.intent", "en-US", "list my music services", "sources"),
    ("sonos.track.intent", "fr-FR", "joue la chanson Formidable dans la cuisine", "play_media"),
    ("sonos.next.music.intent", "fr-FR", "passe à la chanson suivante dans la cuisine", "playback"),
])
def test_music_assistant_online_and_no_other_skill_would_take_the_sentence(
        house, intent, lang, sentence, verb) -> None:
    """Handed back, such a sentence reached nobody (measured, see AUDIT.md): it is answered here."""
    house.pipeline.taker = None
    house.hear(intent, said(sentence, lang=lang, music="online"))
    assert house.handed_back() == []
    assert house.router.last().data["verb"] == verb
    assert len(house.spoken()) == 1 and len(house.pipeline.asked) == 1


def test_the_question_leaves_this_skill_out_and_keeps_the_stages_that_match_an_intent(house) -> None:
    heard = said("pause the music", music="online", session="zoé")
    house.hear(PAUSE, heard)
    asked = house.pipeline.asked[0]
    assert asked.msg_type == "intent.service.intent.get"
    assert asked.data == {"utterance": "pause the music", "lang": "en-US"}
    session = asked.context["session"]
    assert session["blacklisted_skills"] == [SKILL_ID]
    assert session["pipeline"] == [
        "ovos-padatious-pipeline-plugin-high", "ovos-adapt-pipeline-plugin-high",
        "ovos-m2v-prototype-pipeline-high", "ovos-m2v-prototype-pipeline-medium"]
    assert session["session_id"] == "zoé:sonos_probe"  # the person's own session is not rewritten
    assert asked.context["thalovant_connector"] == heard.context["thalovant_connector"]
    assert heard.context["session"]["session_id"] == "zoé"
    assert "blacklisted_skills" not in heard.context["session"]
    assert len(heard.context["session"]["pipeline"]) == 9


def test_each_wording_of_the_sentence_is_asked_until_a_skill_takes_one(house) -> None:
    house.pipeline.taker = lambda sentence: OTHER_SKILL if "what is" in sentence else None
    house.hear("sonos.what.is.playing.intent",
               said("what is currently playing", music="online",
                    utterances=["what's currently playing", "what is currently playing"]))
    assert [asked.data["utterance"] for asked in house.pipeline.asked] == [
        "what's currently playing", "what is currently playing"]
    assert_handed_back(house, "what is currently playing")


def test_a_match_that_names_this_skill_again_is_nobody_else(house) -> None:
    house.pipeline.taker = SKILL_ID  # a stage that does not read the session's list
    house.hear(PAUSE, said("pause the music", music="online"))
    assert house.handed_back() == [] and house.router.last().data["verb"] == "playback"


def test_a_core_that_does_not_answer_the_question_gets_the_sentence_back(house, monkeypatch) -> None:
    """What the skill did before it could ask, and the question is not asked again for a while."""
    monkeypatch.setattr(thalovant_skill_sonos, "PROBE_SECONDS", 0.05)
    house.pipeline.mode = "silent"
    house.hear(PAUSE, said("pause the music", music="online"))
    assert_handed_back(house, "pause the music")
    assert len(house.pipeline.asked) == 1
    house.hear("sonos.repeat.on.intent", said("enable repeat mode", music="online", device="8"))
    assert len(house.handed_back()) == 2 and len(house.pipeline.asked) == 1


def test_a_session_with_no_stage_to_ask_gets_the_sentence_back(house) -> None:
    heard = said("pause the music", music="online")
    heard.context["session"]["pipeline"] = ["ovos-converse-pipeline-plugin",
                                            "ovos-persona-pipeline-plugin-low"]
    house.hear(PAUSE, heard)
    assert_handed_back(house, "pause the music")
    assert house.pipeline.asked == []


def test_a_reply_to_another_question_is_not_taken_for_the_answer(house, monkeypatch) -> None:
    from ovos_bus_client.message import Message

    monkeypatch.setattr(thalovant_skill_sonos, "PROBE_SECONDS", 0.05)
    house.pipeline.mode = "silent"

    def forged(question: Message) -> None:
        """Somebody answers "nobody" without the question's own key."""
        house.bus.emit(Message("intent.service.intent.reply", {"intent": None},
                               {"sonos_probe": "not-the-one"}))

    house.bus.on("intent.service.intent.get", forged)
    try:
        house.hear(PAUSE, said("pause the music", music="online"))
    finally:
        house.bus.remove("intent.service.intent.get", forged)
    assert_handed_back(house, "pause the music")


@pytest.mark.parametrize(("intent", "sentence", "links"), [
    (PAUSE, "pause the music", {}),  # no Music Assistant link: nothing to ask
    (PAUSE, "pause the sonos", {"music": "online"}),  # says Sonos
    (PAUSE, "pause the music in the kitchen", {"music": "online"}),  # a room, and not its own
    ("sonos.night.on.intent", "turn on night mode in the kitchen", {"music": "online"}),
    ("sonos.sleep.set.intent", "set a sleep timer for 30 minutes", {"music": "online"}),
    (PAUSE, "pause the music", {"music": "online", "sonos": "none"}),  # no Sonos link: never ours
    ("sonos.volume.up.intent", "volume up", {"music": "online"}),  # the Volume skill's
])
def test_nothing_is_asked_when_the_stamp_and_the_sentence_settle_it(house, intent, sentence, links) -> None:
    house.hear(intent, said(sentence, **links))
    assert house.pipeline.asked == []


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


def test_the_fallback_takes_what_no_stage_matched_with_music_assistant_online_too(house) -> None:
    """A sentence reaches the fallback when no intent of any skill matched it, or when the skill
    that matched gave it back: nobody else would take it, and nothing needs to be asked."""
    for sentence in ("pause the music", "next song in the kitchen", "pause the music in the kitchen",
                     "pause the sonos"):
        assert house.skill.can_answer(said(sentence, music="online")) is True
    assert house.pipeline.asked == []
    assert house.skill.handle_fallback(said("next song in the kitchen", music="online")) is True
    assert house.router.last().data["args"] == {"target": {"name": "kitchen"}, "value": "next"}
    assert house.pipeline.asked == []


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
    from thalovant_skillkit.connector import ANSWER, Outcome

    from thalovant_skill_sonos import SonosSkill, verbs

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
    ("sonos.group.intent", "en-US", "add 30 to my playlist"),
    ("sonos.group.intent", "en-US", "add the queue to my favorites"),
    ("sonos.group.intent", "fr-FR", "ajoute ça à ma playlist"),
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
    assert len(files) == 69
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


# -- round 2: beside the Timer, Home, Media, Volume and battery skills -------------------------

def test_a_timer_is_never_a_sleep_timer(house) -> None:
    """ "Set a timer for 30 minutes" is the Timer skill's: the word "sleep" is not in it."""
    house.hear("sonos.sleep.set.intent", said("set a timer for 30 minutes", minutes="30"))
    assert_handed_back(house, "set a timer for 30 minutes")


@pytest.mark.parametrize("state", ["none", "unavailable", None])
def test_a_sleep_timer_in_a_home_without_sonos_is_handed_back(house, state) -> None:
    """There the Timer skill takes it, as a timer called "sleep"."""
    house.hear("sonos.sleep.set.intent", said("set a sleep timer for 30 minutes", sonos=state))
    assert_handed_back(house, "set a sleep timer for 30 minutes")


@pytest.mark.parametrize("music", [None, "online"])
def test_a_sleep_timer_in_a_home_with_sonos_is_sent_without_a_room(house, music) -> None:
    house.hear("sonos.sleep.set.intent", said("set a sleep timer for 30 minutes", music=music))
    assert house.handed_back() == [] and house.pipeline.asked == []
    assert house.router.last().data["args"] == {"minutes": 30}


def test_stopping_the_music_now_and_stopping_it_later_are_two_requests(house) -> None:
    house.hear("sonos.stop.music.intent", said("stop the music in the kitchen"))
    assert house.router.last().data["verb"] == "playback"
    house.hear("sonos.stop.music.intent", said("stop the music in 5 minutes"))
    assert (house.router.last().data["verb"], house.router.last().data["args"]) == (
        "sleep_timer", {"minutes": 5})
    house.hear("sonos.stop.music.intent", said("arrête la musique dans la cuisine dans dix minutes",
                                               lang="fr-FR"))
    assert house.router.last().data["args"] == {"target": {"name": "cuisine"}, "minutes": 10}


NAMELESS = [
    # intent, language, the sentence with neither a room nor Sonos, slots a stage might extract
    ("sonos.light.off.intent", "en-US", "turn off the light", {}),
    ("sonos.light.off.intent", "en-US", "turn off the status light", {}),
    ("sonos.light.off.intent", "en-US", "turn off the light in the kitchen", {"speaker": "the kitchen"}),
    ("sonos.light.on.intent", "fr-FR", "allume la lumière", {}),
    ("sonos.light.off.intent", "fr-FR", "éteins le voyant", {}),
    ("sonos.buttons.lock.intent", "en-US", "lock the buttons", {}),
    ("sonos.buttons.lock.intent", "en-US", "lock the front door", {"speaker": "front door"}),
    ("sonos.battery.intent", "en-US", "what is the battery level", {}),
    ("sonos.battery.intent", "en-US", "how much battery is left", {}),
    ("sonos.battery.intent", "fr-FR", "quel est le niveau de batterie", {}),
    ("sonos.bass.up.intent", "en-US", "turn up the bass", {}),
    ("sonos.bass.set.intent", "en-US", "set the bass to 5", {"level": "5"}),
    ("sonos.treble.down.intent", "en-US", "less treble", {}),
    ("sonos.bass.up.intent", "fr-FR", "monte les basses", {}),
    ("sonos.volume.up.intent", "en-US", "turn up the bass", {}),  # and it is no volume either
    ("sonos.volume.up.intent", "fr-FR", "monte les aigus", {}),
    ("sonos.loudness.on.intent", "en-US", "turn on loudness", {}),
    ("sonos.subwoofer.off.intent", "en-US", "turn off the subwoofer", {}),
    ("sonos.surround.on.intent", "en-US", "turn on surround sound", {}),
    ("sonos.line.in.intent", "en-US", "switch to line in", {}),
    ("sonos.seek.forward.intent", "en-US", "skip forward 30 seconds", {"seconds": "30"}),
    ("sonos.seek.back.intent", "en-US", "go back 10 seconds", {"seconds": "10"}),
    ("sonos.seek.forward.intent", "fr-FR", "avance de 30 secondes", {"seconds": "30"}),
    ("sonos.seek.back.intent", "fr-FR", "recule d'une minute", {"minutes": "une"}),
]


@pytest.mark.parametrize(("intent", "lang", "sentence", "slots"), NAMELESS,
                         ids=[f"{row[1]}:{row[2]}" for row in NAMELESS])
@pytest.mark.parametrize("music", [None, "online"])
def test_what_another_skill_plausibly_owns_needs_a_room_or_the_word_sonos(
        house, intent, lang, sentence, slots, music) -> None:
    """A light, buttons, a battery, bass, a subwoofer, a line-in, a jump in what plays: without a
    room and without "Sonos" the sentence goes back, whatever the hub's stages would say."""
    house.pipeline.taker = None
    house.hear(intent, said(sentence, lang=lang, music=music, **slots))
    assert_handed_back(house, sentence)
    assert house.pipeline.asked == []
    assert house.skill.can_answer(said(sentence, lang=lang, music=music, **slots)) is False


NAMED = [
    ("sonos.light.off.intent", "en-US", "turn off the status light in the kitchen", "device_option",
     {"target": {"name": "kitchen"}, "setting": "status_light", "value": "off"}),
    ("sonos.light.off.intent", "en-US", "turn off the sonos light", "device_option",
     {"setting": "status_light", "value": "off"}),
    ("sonos.light.on.intent", "fr-FR", "allume le voyant du sonos", "device_option",
     {"setting": "status_light", "value": "on"}),
    ("sonos.buttons.lock.intent", "en-US", "lock the sonos buttons", "device_option",
     {"setting": "buttons", "value": "off"}),
    ("sonos.battery.intent", "en-US", "what is the sonos battery level", "battery", {}),
    ("sonos.battery.intent", "fr-FR", "quel est le niveau de batterie du sonos", "battery", {}),
    ("sonos.bass.up.intent", "en-US", "turn up the sonos bass", "tone",
     {"setting": "bass", "value": 2, "mode": "relative"}),
    ("sonos.volume.up.intent", "en-US", "turn up the bass in the kitchen", "tone",
     {"target": {"name": "kitchen"}, "setting": "bass", "value": 2, "mode": "relative"}),
    ("sonos.seek.forward.intent", "en-US", "skip forward 30 seconds in this song", "seek",
     {"value": "forward", "seconds": 30}),
    ("sonos.seek.forward.intent", "en-US", "skip forward 30 seconds on the sonos", "seek",
     {"value": "forward", "seconds": 30}),
    ("sonos.seek.back.intent", "fr-FR", "recule de 10 secondes dans cette chanson", "seek",
     {"value": "back", "seconds": 10}),
    ("sonos.crossfade.on.intent", "en-US", "turn on crossfade", "sound_option",
     {"setting": "crossfade", "value": "on"}),  # only a music system has it
    ("sonos.line.in.intent", "en-US", "switch the sonos to line in", "line_in", {}),
]


@pytest.mark.parametrize(("intent", "lang", "sentence", "verb", "args"), NAMED,
                         ids=[f"{row[1]}:{row[2]}" for row in NAMED])
@pytest.mark.parametrize("music", [None, "online"])
def test_the_same_request_with_a_room_the_word_sonos_or_the_music_is_sent(
        house, intent, lang, sentence, verb, args, music) -> None:
    house.pipeline.taker = None
    house.hear(intent, said(sentence, lang=lang, music=music))
    assert house.handed_back() == []
    request = house.router.last().data
    assert (request["verb"], request["args"]) == (verb, args)


def test_a_jump_that_names_the_music_stays_here_with_music_assistant_online(house) -> None:
    """No other music skill of a hub has a sentence for it. Asked, the stages named the Media
    skill, whose line takes "this song" for a screen (measured: « avance de 30 secondes dans la
    chanson » was handed to it). So nothing is asked."""
    house.hear("sonos.seek.forward.intent", said("skip forward 30 seconds in this song", music="online"))
    assert house.handed_back() == []
    assert house.pipeline.asked == []
    request = house.router.last().data
    assert (request["verb"], request["args"]) == ("seek", {"value": "forward", "seconds": 30})


@pytest.mark.parametrize(("lang", "sentence"), [
    ("en-US", "add milk to the shopping list"),
    ("en-US", "add the dentist to my calendar"),
    ("fr-FR", "ajoute du lait à la liste de courses"),
    ("fr-FR", "ajoute le dentiste au calendrier"),
])
def test_a_thing_added_to_a_list_is_not_a_room_that_joins_another(house, lang, sentence) -> None:
    """The template engine read "add milk to the shopping list" as "add {room} to {room}" in a
    home with Sonos (measured beside six other skills of a hub)."""
    house.hear("sonos.group.intent", said(sentence, lang=lang, group_speaker="milk",
                                          speaker="the shopping list"))
    assert house.router.requests == []
    assert_handed_back(house, sentence)


@pytest.mark.parametrize(("intent", "lang", "sentence", "line"), [
    ("sonos.bass.set.intent", "en-US", "set the bass to 15 in the kitchen",
     "Bass and treble go from minus ten to ten. Say a whole number."),
    ("sonos.treble.set.intent", "fr-FR", "règle les aigus à moins 12 dans la cuisine",
     "Les basses et les aigus vont de moins dix à dix. Dis un nombre entier."),
    ("sonos.sleep.set.intent", "en-US", "set a sleep timer for 0 minutes",
     "A sleep timer goes from one minute to twenty-three hours and fifty-nine minutes. "
     "Say a whole number of minutes or hours."),
    ("sonos.sleep.set.intent", "en-US", "set a sleep timer for 30 hours",
     "A sleep timer goes from one minute to twenty-three hours and fifty-nine minutes. "
     "Say a whole number of minutes or hours."),
    ("sonos.sleep.after.intent", "fr-FR", "arrête la musique dans beaucoup de minutes",
     "Une minuterie de veille va d'une minute à vingt-trois heures cinquante-neuf. "
     "Dis un nombre entier de minutes ou d'heures."),
    ("sonos.seek.forward.intent", "en-US", "skip forward 90 minutes in the kitchen",
     "I can move from one second to one hour inside a song. Say a whole number of seconds or minutes."),
    ("sonos.speech.level.intent", "en-US", "set speech enhancement to 7 in the living room",
     "The speech level goes from zero to four. Say a whole number."),
])
def test_a_number_the_home_cannot_take_is_explained_and_not_sent(house, intent, lang, sentence, line) -> None:
    house.hear(intent, said(sentence, lang=lang))
    assert house.router.requests == [] and house.handed_back() == []
    assert house.spoken() == [line]


# -- words that are said where a room goes and name none --------------------------------------

@pytest.mark.parametrize(("intent", "lang", "sentence", "slot", "verb", "args"), [
    ("sonos.mute.intent", "en-US", "mute the music player", "the music player", "mute", {}),
    ("sonos.ungroup.intent", "en-US", "ungroup the speakers", "the speakers", "unjoin", {}),
    ("sonos.pause.music.intent", "en-US", "pause the music on the speakers", "the speakers", "playback",
     {"value": "pause"}),
    ("sonos.volume.down.intent", "fr-FR", "baisse le son de la musique", "la musique", "volume",
     {"value": -10, "mode": "relative"}),
    ("sonos.volume.down.intent", "fr-FR", "baisse le son du lecteur de musique", "lecteur de musique",
     "volume", {"value": -10, "mode": "relative"}),
])
def test_the_music_said_where_a_room_goes_is_sent_without_a_room(
        house, intent, lang, sentence, slot, verb, args) -> None:
    """Sent as a room called "the music player", the home answered that it has no such room."""
    house.hear(intent, said(sentence, lang=lang, speaker=slot))
    assert house.handed_back() == []
    request = house.router.last().data
    assert (request["verb"], request["args"]) == (verb, args)


def test_the_music_said_where_a_room_goes_is_music_assistant_s_when_its_link_is_online(house) -> None:
    house.hear("sonos.mute.intent", said("mute the music player", music="online", speaker="the music player"))
    assert_handed_back(house, "mute the music player")


def test_a_room_whose_name_holds_the_word_music_is_still_a_room(house) -> None:
    house.hear("sonos.mute.intent", said("mute the speaker in the music room"))
    assert house.router.last().data["args"] == {"target": {"name": "music room"}}


def test_the_tv_is_still_a_room(house) -> None:
    house.hear("sonos.volume.up.intent", said("raise the volume on the tv"))
    assert house.router.last().data["args"]["target"] == {"name": "tv"}


def test_a_volume_sentence_that_names_nothing_is_still_the_device_s_own(house) -> None:
    house.hear("sonos.volume.down.intent", said("turn it down a little", speaker="it"))
    assert house.router.last().data["args"]["target"] == {"name": "it"}  # a word no list holds
    house.reset()
    house.hear("sonos.volume.down.intent", said("turn down the volume"))
    assert_handed_back(house, "turn down the volume")


# -- as a hub's speech recognition writes them: "sonospeakers", "skipped", "stopped" -----------

OFFICE = {"name": "office"}
HEARD = [
    # The first three are the words a hub wrote for three spoken questions (AUDIT.md).
    ("sonos.discovery.intent", "which sonospeakers do i have", "targets", {}),
    ("sonos.next.music.intent", "skipped the song in the office", "playback",
     {"target": OFFICE, "value": "next"}),
    ("sonos.stop.music.intent", "stopped music in the office", "playback",
     {"target": OFFICE, "value": "stop"}),
    ("sonos.stop.music.intent", "stopped the music in the office", "playback",
     {"target": OFFICE, "value": "stop"}),
    ("sonos.discovery.intent", "list my sonospeakers", "targets", {}),
    ("sonos.next.music.intent", "Skipped this track on the Séjour", "playback",
     {"target": {"name": "Séjour"}, "value": "next"}),
    ("sonos.stop.music.intent", "stopped the music on the sonos", "playback", {"value": "stop"}),
    # Without a room: read from the lines the skill does not publish.
    ("sonos.next.music.intent", "skipped the song", "playback", {"value": "next"}),
    ("sonos.stop.music.intent", "stopped the music", "playback", {"value": "stop"}),
    ("sonos.stop.music.intent", "stopped music", "playback", {"value": "stop"}),
]


@pytest.mark.parametrize(("intent", "sentence", "verb", "args"), HEARD, ids=[row[1] for row in HEARD])
def test_a_sentence_as_the_recognizer_wrote_it_is_the_request_that_was_said(
        house, intent, sentence, verb, args) -> None:
    """ "Skip the song in the office" was written "skipped the song in the office", "stop the
    music in the office" "stopped music in the office" and "which Sonos speakers do I have"
    "which sonospeakers do i have": no request was sent. Whichever intent a stage names, and when
    none does, the sentence is read from the skill's lines."""
    for named in (intent, "sonos.what.is.playing.intent"):
        house.reset()
        house.hear(named, said(sentence))
        assert house.handed_back() == []
        request = house.router.last().data
        assert (request["verb"], request["args"]) == (verb, args)
    assert house.skill.can_answer(said(sentence)) is True


@pytest.mark.parametrize(("intent", "sentence", "verb", "args"), HEARD, ids=[row[1] for row in HEARD])
@pytest.mark.parametrize("state", ["none", "unavailable", None])
def test_what_the_recognizer_wrote_is_never_claimed_without_a_sonos_link(
        house, intent, sentence, verb, args, state) -> None:
    house.hear(intent, said(sentence, sonos=state, music="online"))
    assert_handed_back(house, sentence)
    assert house.skill.can_answer(said(sentence, sonos=state, music="online")) is False


@pytest.mark.parametrize("verb", ["stop", "stopped"])
def test_stopping_now_and_stopping_later_stay_two_requests_in_the_tense_a_recognizer_writes(
        house, verb) -> None:
    """ "Stopped the music in twenty minutes" is no room called "twenty minutes" to stop now."""
    def heard(sentence: str) -> tuple[str, dict]:
        """The request of one sentence a stage named a plain stop."""
        house.reset()
        house.hear("sonos.stop.music.intent", said(sentence))
        assert house.handed_back() == []
        return house.router.last().data["verb"], house.router.last().data["args"]

    kitchen = {"name": "kitchen"}
    assert heard(f"{verb} the music in the kitchen") == ("playback", {"target": kitchen, "value": "stop"})
    assert heard(f"{verb} the music in 5 minutes") == ("sleep_timer", {"minutes": 5})
    assert heard(f"{verb} the music in twenty minutes") == ("sleep_timer", {"minutes": 20})
    assert heard(f"{verb} the music in two hours") == ("sleep_timer", {"minutes": 120})
    assert heard(f"{verb} the music in the kitchen in 5 minutes") == (
        "sleep_timer", {"target": kitchen, "minutes": 5})
    assert heard(f"{verb} the music in 5 minutes in the kitchen") == (
        "sleep_timer", {"target": kitchen, "minutes": 5})


NOT_A_STOP = [
    # the sentence, and the slot a stage might extract
    ("{verb} the movie", {}),
    ("{verb} the movie in the kitchen", {"speaker": "the kitchen"}),
    ("{verb} film in the living room", {"speaker": "the living room"}),
    ("{verb} the video", {}),
    ("{verb} the episode in the kitchen", {"speaker": "the kitchen"}),
    ("{verb} the show", {}),
    # One of the skill's own lines, with words where the room goes that no room holds.
    ("{verb} the music in the kitchen 5 minutes ago", {}),
    ("{verb} the music in the kitchen an hour ago", {}),
    ("{verb} the music in the kitchen with the sleep timer", {}),
    ("{verb} the music in the kitchen a moment ago", {}),  # it says when: a statement, not a request
]


@pytest.mark.parametrize(("sentence", "slots"), NOT_A_STOP, ids=[row[0] for row in NOT_A_STOP])
@pytest.mark.parametrize("verb", ["stop", "stopped"])
def test_the_stop_blacklist_holds_for_the_tense_a_recognizer_writes(house, verb, sentence, slots) -> None:
    """A film, a length and a sleep timer keep a plain stop away after "stopped" as after "stop"."""
    sentence = sentence.format(verb=verb)
    house.hear("sonos.stop.music.intent", said(sentence, **slots))
    assert_handed_back(house, sentence)
    assert house.skill.can_answer(said(sentence)) is False


@pytest.mark.parametrize("sentence", [
    "{verb} the song in 30 seconds",  # a line of the skill, and no room is called "30 seconds"
    "{verb} the track in two minutes",
    "{verb} the song in the queue",
    "{verb} this track on the next page",
    "{verb} the song in the office a moment ago",
])
@pytest.mark.parametrize("verb", ["skip", "skipped"])
def test_the_next_blacklist_holds_for_the_tense_a_recognizer_writes(house, verb, sentence) -> None:
    sentence = sentence.format(verb=verb)
    house.hear("sonos.next.music.intent", said(sentence))
    assert_handed_back(house, sentence)
    assert house.skill.can_answer(said(sentence)) is False


@pytest.mark.parametrize(("sentence", "slots"), [
    ("skipped forward 30 seconds in the kitchen", {"speaker": "the kitchen"}),
    ("skipped ahead two minutes", {}),
    ("skipped to the next episode", {}),
    ("skipped it to the queue", {}),
])
def test_skipped_with_a_word_of_another_request_is_not_the_next_song(house, sentence, slots) -> None:
    """A stage's guess: none is "skipped the song", and each holds a word that belongs elsewhere."""
    house.hear("sonos.next.music.intent", said(sentence, **slots))
    assert_handed_back(house, sentence)


@pytest.mark.parametrize(("sentence", "slots"), [
    ("I stopped the music in the office 5 minutes ago", {}),
    ("stopped the music in the office 5 minutes ago", {"speaker": "the office", "minutes": "5"}),
    ("we turned off the music two hours ago", {"hours": "two"}),
])
def test_what_happened_some_time_ago_is_no_sleep_timer(house, sentence, slots) -> None:
    """Beside six other skills, the prototype stage gave "I stopped the music in the office 5
    minutes ago" to the sleep timer once its lines held "stopped", and the skill said the range
    a sleep timer takes. "Ago" says when something happened: nothing is asked for."""
    house.hear("sonos.sleep.after.intent", said(sentence, **slots))
    assert_handed_back(house, sentence)
    assert house.skill.can_answer(said(sentence)) is False


STATEMENTS = [
    # the intent a stage named, the sentence, the slot it might extract
    ("sonos.stop.music.intent", "the music stopped", {}),
    ("sonos.stop.music.intent", "the music stopped in the office", {"speaker": "the office"}),
    ("sonos.stop.music.intent", "why has the music stopped", {}),
    ("sonos.stop.music.intent", "I stopped the music", {}),
    ("sonos.stop.music.intent", "I stopped the music in the office", {"speaker": "the office"}),
    ("sonos.stop.music.intent", "who stopped the music", {}),
    ("sonos.stop.music.intent", "they stopped music in the office", {"speaker": "the office"}),
    ("sonos.next.music.intent", "I skipped the song", {}),
    ("sonos.next.music.intent", "I skipped the song in the office", {"speaker": "the office"}),
    ("sonos.next.music.intent", "we skipped this track", {}),
    ("sonos.next.music.intent", "the song skipped", {}),
    ("sonos.sleep.after.intent", "I stopped the music for 5 minutes", {"minutes": "5"}),
]


@pytest.mark.parametrize(("intent", "sentence", "slots"), STATEMENTS, ids=[row[1] for row in STATEMENTS])
def test_somebody_who_stopped_or_skipped_is_not_asking_for_it(house, intent, sentence, slots) -> None:
    """Beside six other skills, with the bare words "stopped" and "skipped" in the `.required`
    lists, the prototype stage gave these to the skill and the music was stopped or skipped
    (AUDIT.md). The lists hold the forms of the lines ("stopped the music"), and a subject
    before the verb keeps the intent away."""
    house.hear(intent, said(sentence, **slots))
    assert_handed_back(house, sentence)
    assert house.skill.can_answer(said(sentence)) is False


@pytest.mark.parametrize(("intent", "sentence", "args"), [
    ("sonos.next.music.intent", "skip the song in the Ago room", {"target": {"name": "Ago room"}, "value": "next"}),
    ("sonos.next.music.intent", "skipped the track on Ago", {"target": {"name": "Ago"}, "value": "next"}),
    ("sonos.stop.music.intent", "stop the music in the Ago room", {"target": {"name": "Ago room"}, "value": "stop"}),
    ("sonos.stop.music.intent", "stopped the music in Ago", {"target": {"name": "Ago"}, "value": "stop"}),
])
def test_a_room_called_ago_is_skipped_and_stopped_by_its_name(house, intent, sentence, args) -> None:
    """Found by CodeRabbit on pull request 5: "ago" is in the `.blacklist` lists of next, stop and
    the timed stop to keep "a moment ago" away, and it kept a room of that name away too. A time
    word that directly follows the room's preposition is the room's name (`TIME_WORDS`)."""
    house.hear(intent, said(sentence))
    assert house.handed_back() == []
    assert house.router.last().data["args"] == args
    assert house.skill.can_answer(said(sentence)) is True


@pytest.mark.parametrize(("intent", "sentence"), [
    ("sonos.next.music.intent", "skipped the song in the Ago room a moment ago"),
    ("sonos.next.music.intent", "he skipped the song in the kitchen two days ago"),
    ("sonos.next.music.intent", "skipped the song in the kitchen ages ago"),
    ("sonos.next.music.intent", "skipped the song in the office three songs ago"),
    ("sonos.stop.music.intent", "stopped the music in Ago long ago"),
    ("sonos.stop.music.intent", "we stopped the music on the Ago speaker an hour ago"),
])
def test_a_time_still_keeps_the_sentence_away_also_beside_a_room_called_ago(house, intent, sentence) -> None:
    """The word after a room's preposition is the room; the same word after anything else says
    when, and a sentence that says when is a statement, not a request."""
    house.hear(intent, said(sentence))
    assert_handed_back(house, sentence)
    assert house.skill.can_answer(said(sentence)) is False


@pytest.mark.parametrize(("intent", "written", "said_as", "value"), [
    ("sonos.next.music.intent", "skipped the song on the music player",
     "skip the song on the music player", "next"),
    ("sonos.stop.music.intent", "stopped the music on the music player",
     "stop the music on the music player", "stop"),
])
def test_the_music_player_after_skipped_or_stopped_is_the_request_it_is_after_skip_or_stop(
        house, intent, written, said_as, value) -> None:
    """Known issue 19 (AUDIT.md). A published line with a room also reads "the music player",
    which names no room. It is the request the same words make in the tense that was said, and
    with Music Assistant online the other skills are asked first, as for those."""
    for sentence in (said_as, written):
        house.reset()
        house.hear(intent, said(sentence))
        assert house.handed_back() == []
        assert house.router.last().data["args"] == {"value": value}
        house.reset()
        house.hear(intent, said(sentence, music="online"))
        assert_handed_back(house, sentence)
        assert [asked.data["utterance"] for asked in house.pipeline.asked] == [sentence]


def test_sonospeakers_says_sonos_so_the_question_stays_here_with_music_assistant_online(house) -> None:
    """ "Which Sonos speakers do I have" says Sonos, and nothing is asked of the other skills. The
    same question with the two words written as one must not go to the skill the stages name."""
    assert house.skill.names_sonos("which sonospeakers do i have", "en-US") is True
    for sentence in ("which sonos speakers do i have", "which sonospeakers do i have"):
        house.reset()
        house.hear("sonos.discovery.intent", said(sentence, music="online"))
        assert house.handed_back() == [] and house.pipeline.asked == []
        assert house.router.last().data["verb"] == "targets"


@pytest.mark.parametrize(("intent", "sentence"), [
    ("sonos.next.music.intent", "skipped the song in the office"),  # skipping a track
    ("sonos.next.music.intent", "skipped the song"),
    ("sonos.stop.music.intent", "stopped the music"),  # no room: the home's music
])
def test_music_assistant_online_takes_what_the_recognizer_wrote_as_it_takes_what_was_said(
        house, intent, sentence) -> None:
    """The rule of "skip the song in the office" and "stop the music": another skill would take it."""
    house.hear(intent, said(sentence, music="online"))
    assert_handed_back(house, sentence)
    assert [asked.data["utterance"] for asked in house.pipeline.asked] == [sentence]


def test_music_assistant_online_leaves_stopped_in_a_room_here_as_it_leaves_stop(house) -> None:
    for sentence in ("stop the music in the office", "stopped the music in the office",
                     "stopped music in the office"):
        house.reset()
        house.hear("sonos.stop.music.intent", said(sentence, music="online"))
        assert house.handed_back() == [] and house.pipeline.asked == []
        assert house.router.last().data["args"] == {"target": OFFICE, "value": "stop"}
