"""Every intent of the skill becomes one verb of the `sonos` connector, in English and in French.

Each row is a sentence as a person says it, the intent file a pipeline names for it, and the
request the hub's router must receive. The message carries the sentence only, as it does from a
classifier pipeline: the slots are read back from the skill's own lines.
"""
from __future__ import annotations

import pytest
from house import answer, said

from thalovant_skill_sonos import INTENTS, verbs
from thalovant_skill_sonos.verbs import InvalidArgument

KITCHEN, CUISINE, SEJOUR = {"name": "kitchen"}, {"name": "cuisine"}, {"name": "séjour"}


def play(room: dict, query: str, kind: str, **more: str) -> dict:
    """The arguments of a `play_media` request."""
    return {"target": room, "media": {"query": query, "type": kind, **more}}


#: intent file, language, sentence, verb, args
ROWS = [
    # -- play ----------------------------------------------------------------------------------
    ("sonos.album", "en-US", "play the album Rumours in the kitchen", "play_media",
     play(KITCHEN, "Rumours", "album")),
    ("sonos.album", "en-US", "play the album Rumours by Fleetwood Mac from Spotify in the kitchen",
     "play_media", play(KITCHEN, "Rumours", "album", artist="Fleetwood Mac", provider="Spotify")),
    ("sonos.album", "en-US", "play Abbey Road album by The Beatles on the kitchen", "play_media",
     play(KITCHEN, "Abbey Road", "album", artist="The Beatles")),
    ("sonos.album", "fr-FR", "joue l'album Racine carrée de Stromae dans la cuisine", "play_media",
     play(CUISINE, "Racine carrée", "album", artist="Stromae")),
    ("sonos.album", "fr-FR", "mets l'album Rumours depuis Deezer sur le séjour", "play_media",
     play(SEJOUR, "Rumours", "album", provider="Deezer")),
    ("sonos.artist", "en-US", "play music by Beyoncé in the kitchen", "play_media",
     play(KITCHEN, "Beyoncé", "artist")),
    ("sonos.artist", "en-US", "play songs by AC/DC from Apple Music on the kitchen", "play_media",
     play(KITCHEN, "AC/DC", "artist", provider="Apple Music")),
    ("sonos.artist", "fr-FR", "joue de la musique de Zoé Bérubé dans la cuisine", "play_media",
     play(CUISINE, "Zoé Bérubé", "artist")),
    ("sonos.playlist", "en-US", "play the playlist Discover Weekly in the kitchen", "play_media",
     play(KITCHEN, "Discover Weekly", "playlist")),
    ("sonos.playlist", "en-US", "play my Road Trip playlist from Spotify in the kitchen", "play_media",
     play(KITCHEN, "Road Trip", "playlist", provider="Spotify")),
    ("sonos.playlist", "fr-FR", "lance une playlist Soirée d'été dans la cuisine", "play_media",
     play(CUISINE, "Soirée d'été", "playlist")),
    ("sonos.podcast", "en-US", "play the podcast Hidden Brain in the kitchen", "play_media",
     play(KITCHEN, "Hidden Brain", "podcast")),
    ("sonos.podcast", "fr-FR", "mets le balado Les Années lumière dans la cuisine", "play_media",
     play(CUISINE, "Les Années lumière", "podcast")),
    ("sonos.station", "en-US", "play the station FIP in the kitchen", "play_media",
     play(KITCHEN, "FIP", "radio")),
    ("sonos.station", "en-US", "play radio station KEXP from TuneIn in the kitchen", "play_media",
     play(KITCHEN, "KEXP", "radio", provider="TuneIn")),
    ("sonos.station", "fr-FR", "mets la radio France Inter depuis TuneIn dans la cuisine", "play_media",
     play(CUISINE, "France Inter", "radio", provider="TuneIn")),
    ("sonos.track", "en-US", "play the song Bohemian Rhapsody by Queen in the kitchen", "play_media",
     play(KITCHEN, "Bohemian Rhapsody", "track", artist="Queen")),
    ("sonos.track", "en-US", "play track Clair de lune in the kitchen", "play_media",
     play(KITCHEN, "Clair de lune", "track")),
    ("sonos.track", "fr-FR", "joue la chanson Formidable de Stromae dans la cuisine", "play_media",
     play(CUISINE, "Formidable", "track", artist="Stromae")),
    ("sonos.track", "fr-FR", "mets le morceau La Bohème sur le séjour", "play_media",
     play(SEJOUR, "La Bohème", "track")),
    # -- transport -----------------------------------------------------------------------------
    ("sonos.pause.music", "en-US", "pause the music in the kitchen", "playback",
     {"target": KITCHEN, "value": "pause"}),
    ("sonos.pause.music", "en-US", "pause the music", "playback", {"value": "pause"}),
    ("sonos.pause.music", "fr-FR", "mets la musique en pause dans la cuisine", "playback",
     {"target": CUISINE, "value": "pause"}),
    ("sonos.stop.music", "en-US", "stop the music on the kitchen", "playback",
     {"target": KITCHEN, "value": "stop"}),
    ("sonos.stop.music", "fr-FR", "arrête la musique dans la cuisine", "playback",
     {"target": CUISINE, "value": "stop"}),
    ("sonos.resume.music", "en-US", "resume the music in the kitchen", "playback",
     {"target": KITCHEN, "value": "play"}),
    ("sonos.resume.music", "fr-FR", "reprends la musique dans la cuisine", "playback",
     {"target": CUISINE, "value": "play"}),
    ("sonos.next.music", "en-US", "next song in the kitchen", "playback",
     {"target": KITCHEN, "value": "next"}),
    ("sonos.next.music", "en-US", "skip this song", "playback", {"value": "next"}),
    ("sonos.next.music", "fr-FR", "passe à la chanson suivante dans la cuisine", "playback",
     {"target": CUISINE, "value": "next"}),
    ("sonos.previous.music", "en-US", "play the previous track in the kitchen", "playback",
     {"target": KITCHEN, "value": "previous"}),
    ("sonos.previous.music", "fr-FR", "chanson précédente", "playback", {"value": "previous"}),
    ("sonos.shuffle.on", "en-US", "turn on shuffle in the kitchen", "shuffle",
     {"target": KITCHEN, "value": "on"}),
    ("sonos.shuffle.on", "fr-FR", "active la lecture aléatoire dans la cuisine", "shuffle",
     {"target": CUISINE, "value": "on"}),
    ("sonos.shuffle.off", "en-US", "disable shuffle mode", "shuffle", {"value": "off"}),
    ("sonos.shuffle.off", "fr-FR", "désactive le mode aléatoire dans la cuisine", "shuffle",
     {"target": CUISINE, "value": "off"}),
    ("sonos.repeat.on", "en-US", "turn on repeat mode in the kitchen", "repeat",
     {"target": KITCHEN, "value": "all"}),
    ("sonos.repeat.on", "fr-FR", "active la répétition", "repeat", {"value": "all"}),
    ("sonos.repeat.off", "en-US", "turn off repeat in the kitchen", "repeat",
     {"target": KITCHEN, "value": "off"}),
    ("sonos.repeat.off", "fr-FR", "arrête la répétition dans la cuisine", "repeat",
     {"target": CUISINE, "value": "off"}),
    # -- volume --------------------------------------------------------------------------------
    ("sonos.volume.up", "en-US", "turn up the volume in the kitchen", "volume",
     {"target": KITCHEN, "value": 10, "mode": "relative"}),
    ("sonos.volume.up", "fr-FR", "monte le son de la cuisine", "volume",
     {"target": CUISINE, "value": 10, "mode": "relative"}),
    ("sonos.volume.down", "en-US", "lower the volume in the kitchen", "volume",
     {"target": KITCHEN, "value": -10, "mode": "relative"}),
    ("sonos.volume.down", "fr-FR", "baisse le volume dans la cuisine", "volume",
     {"target": CUISINE, "value": -10, "mode": "relative"}),
    ("sonos.volume.louder", "en-US", "much louder in the kitchen", "volume",
     {"target": KITCHEN, "value": 30, "mode": "relative"}),
    ("sonos.volume.louder", "fr-FR", "monte beaucoup le son dans la cuisine", "volume",
     {"target": CUISINE, "value": 30, "mode": "relative"}),
    ("sonos.volume.quieter", "en-US", "make it a lot quieter in the kitchen", "volume",
     {"target": KITCHEN, "value": -30, "mode": "relative"}),
    ("sonos.volume.quieter", "fr-FR", "baisse beaucoup le volume du séjour", "volume",
     {"target": SEJOUR, "value": -30, "mode": "relative"}),
    ("sonos.volume.set", "en-US", "set the volume to 40 percent in the kitchen", "volume",
     {"target": KITCHEN, "value": 40, "mode": "absolute"}),
    ("sonos.volume.set", "en-US", "change the volume of the kitchen to twenty five", "volume",
     {"target": KITCHEN, "value": 25, "mode": "absolute"}),
    ("sonos.volume.set", "fr-FR", "règle le volume à quarante cinq pour cent dans la cuisine", "volume",
     {"target": CUISINE, "value": 45, "mode": "absolute"}),
    ("sonos.volume.set", "fr-FR", "mets le son du séjour à 30", "volume",
     {"target": SEJOUR, "value": 30, "mode": "absolute"}),
    ("sonos.mute", "en-US", "mute the kitchen speaker", "mute", {"target": KITCHEN}),
    ("sonos.mute", "fr-FR", "mets la cuisine en sourdine", "mute", {"target": CUISINE}),
    ("sonos.unmute", "en-US", "unmute the music in the kitchen", "unmute", {"target": KITCHEN}),
    ("sonos.unmute", "fr-FR", "remets le son dans la cuisine", "unmute", {"target": CUISINE}),
    # -- groups --------------------------------------------------------------------------------
    ("sonos.group", "en-US", "group the kitchen with the bedroom", "join",
     {"target": KITCHEN, "other": {"name": "bedroom"}}),
    ("sonos.group", "en-US", "add the bedroom to the kitchen", "join",
     {"target": KITCHEN, "other": {"name": "bedroom"}}),
    ("sonos.group", "fr-FR", "groupe la cuisine avec le séjour", "join",
     {"target": CUISINE, "other": SEJOUR}),
    ("sonos.group", "fr-FR", "ajoute l'entrée à la cuisine", "join",
     {"target": CUISINE, "other": {"name": "entrée"}}),
    ("sonos.group.all", "en-US", "play everywhere from the kitchen", "join_all", {"target": KITCHEN}),
    ("sonos.group.all", "en-US", "group all my sonos speakers", "join_all", {}),
    ("sonos.group.all", "fr-FR", "joue partout depuis la cuisine", "join_all", {"target": CUISINE}),
    ("sonos.ungroup", "en-US", "remove the kitchen from the group", "unjoin", {"target": KITCHEN}),
    ("sonos.ungroup", "fr-FR", "retire la cuisine du groupe", "unjoin", {"target": CUISINE}),
    # -- home theater --------------------------------------------------------------------------
    ("sonos.tv", "en-US", "switch the living room to tv", "home_theater",
     {"target": {"name": "living room"}, "value": "tv"}),
    ("sonos.tv", "fr-FR", "passe le séjour en mode télé", "home_theater",
     {"target": SEJOUR, "value": "tv"}),
    ("sonos.night.on", "en-US", "turn on night mode in the living room", "home_theater",
     {"target": {"name": "living room"}, "value": "night_on"}),
    ("sonos.night.on", "fr-FR", "active le mode nuit dans le séjour", "home_theater",
     {"target": SEJOUR, "value": "night_on"}),
    ("sonos.night.off", "en-US", "disable night sound on the living room", "home_theater",
     {"target": {"name": "living room"}, "value": "night_off"}),
    ("sonos.night.off", "fr-FR", "désactive le mode nuit dans le séjour", "home_theater",
     {"target": SEJOUR, "value": "night_off"}),
    ("sonos.speech.on", "en-US", "turn on speech enhancement in the living room", "home_theater",
     {"target": {"name": "living room"}, "value": "speech_on"}),
    ("sonos.speech.on", "fr-FR", "active l'amélioration des dialogues dans le séjour", "home_theater",
     {"target": SEJOUR, "value": "speech_on"}),
    ("sonos.speech.off", "en-US", "turn off dialog mode in the living room", "home_theater",
     {"target": {"name": "living room"}, "value": "speech_off"}),
    ("sonos.speech.off", "fr-FR", "désactive l'amélioration vocale dans le séjour", "home_theater",
     {"target": SEJOUR, "value": "speech_off"}),
    # -- questions -----------------------------------------------------------------------------
    ("sonos.what.is.playing", "en-US", "what is playing in the kitchen", "now_playing",
     {"target": KITCHEN}),
    ("sonos.what.is.playing", "en-US", "what is currently playing", "now_playing", {}),
    ("sonos.what.is.playing", "fr-FR", "qu'est-ce qui joue dans la cuisine", "now_playing",
     {"target": CUISINE}),
    ("sonos.which.artist", "en-US", "which artist is playing in the kitchen", "now_playing",
     {"target": KITCHEN}),
    ("sonos.which.artist", "fr-FR", "qui chante dans la cuisine", "now_playing", {"target": CUISINE}),
    ("sonos.speaker.info", "en-US", "give me information about the kitchen speaker", "speaker_info",
     {"target": KITCHEN}),
    ("sonos.speaker.info", "fr-FR", "donne-moi des informations sur l'enceinte cuisine", "speaker_info",
     {"target": CUISINE}),
    ("sonos.discovery", "en-US", "list my sonos speakers", "targets", {}),
    ("sonos.discovery", "fr-FR", "liste mes enceintes sonos", "targets", {}),
    ("sonos.service", "en-US", "list my music services", "sources", {}),
    ("sonos.service", "fr-FR", "quels sont mes services de musique", "sources", {}),
]


@pytest.mark.parametrize(("intent", "lang", "sentence", "verb", "args"), ROWS,
                         ids=[f"{row[1]}:{row[2]}" for row in ROWS])
def test_a_sentence_becomes_its_verb(house, intent, lang, sentence, verb, args) -> None:
    house.hear(f"{intent}.intent", said(sentence, lang=lang))
    assert house.handed_back() == [], "the sentence was not read as one of the skill's own"
    request = house.router.last().data
    assert (request["connector"], request["verb"], request["args"]) == ("sonos", verb, args)
    assert request["lang"] == lang
    assert len(house.router.requests) == 1 and len(house.spoken()) == 1


@pytest.mark.parametrize("lang", ["en-US", "fr-FR"])
def test_every_intent_has_a_row_in_both_languages(lang) -> None:
    covered = {f"{row[0]}.intent" for row in ROWS if row[1] == lang}
    assert covered == set(INTENTS)


def test_the_mapping_covers_every_verb_of_the_contract_and_no_other(house) -> None:
    assert {row[3] for row in ROWS} == set(verbs.VERBS)


@pytest.mark.parametrize(("intent", "lang", "sentence", "verb", "args"),
                         [row for row in ROWS if row[0] != "sonos.album"][:12],
                         ids=lambda value: value if isinstance(value, str) else None)
def test_the_skill_s_own_line_wins_over_the_intent_the_pipeline_named(
        house, intent, lang, sentence, verb, args) -> None:
    """A classifier can name a neighbouring intent; the sentence itself settles it."""
    house.hear("sonos.album.intent", said(sentence, lang=lang))
    request = house.router.last().data
    assert (request["verb"], request["args"]) == (verb, args)


def test_slots_from_the_pipeline_are_used_when_the_sentence_is_a_paraphrase(house) -> None:
    sentence = said("could you put on some songs by Zoé Bérubé in the cuisine for me",
                    artist="Zoé Bérubé", speaker="the cuisine")
    house.hear("sonos.artist.intent", sentence)
    assert house.router.last().data["args"] == play(CUISINE, "Zoé Bérubé", "artist")


@pytest.mark.parametrize(("lang", "sentence", "first", "second"), [
    ("en-US", "play the song Stand by Me in the kitchen",
     play(KITCHEN, "Stand", "track", artist="Me"), play(KITCHEN, "Stand by Me", "track")),
    ("fr-FR", "joue le morceau Clair de lune dans la cuisine",
     play(CUISINE, "Clair", "track", artist="lune"), play(CUISINE, "Clair de lune", "track")),
    ("fr-FR", "joue l'album Histoire de Melody Nelson depuis Deezer dans la cuisine",
     play(CUISINE, "Histoire", "album", artist="Melody Nelson", provider="Deezer"),
     play(CUISINE, "Histoire de Melody Nelson", "album", provider="Deezer")),
])
def test_a_title_that_holds_the_word_by_is_asked_for_whole_when_the_split_finds_nothing(
        house, lang, sentence, first, second) -> None:
    house.router.script = [
        answer("music_not_found", "error", "not_found", query=first["media"]["query"]),
        answer("music_playing", title=second["media"]["query"], player="Cuisine")]
    house.hear("sonos.track.intent", said(sentence, lang=lang))
    asked = house.router.requests
    assert [request.data["args"] for request in asked] == [first, second]
    assert len(house.spoken()) == 1 and second["media"]["query"] in house.spoken()[0]


def test_the_split_reading_is_kept_when_it_is_found(house) -> None:
    house.router.default = answer("music_playing_by", title="Formidable", artist="Stromae")
    house.hear("sonos.track.intent", said("joue la chanson Formidable de Stromae dans la cuisine",
                                          lang="fr-FR"))
    assert len(house.router.requests) == 1


def test_a_whole_title_that_is_not_found_either_is_said_once(house) -> None:
    house.router.default = answer("music_not_found", "error", "not_found")
    house.hear("sonos.track.intent", said("play the song Stand by Me in the kitchen"))
    assert [request.data["args"]["media"].get("artist") for request in house.router.requests] == ["Me", None]
    assert house.spoken() == ["I couldn't find the song Stand by Me."]


# -- the request builders themselves ---------------------------------------------------------

def test_names_are_cleaned_and_bounded() -> None:
    assert verbs.text("  Séjour \n d'en haut ", verbs.MAX_NAME) == "Séjour d'en haut"
    for bad in ("", "   ", "x" * (verbs.MAX_NAME + 1), "<speak>cuisine</speak>", None, 7):
        with pytest.raises(InvalidArgument):
            verbs.text(bad, verbs.MAX_NAME)


def test_a_query_or_a_service_too_long_for_the_contract_is_refused() -> None:
    with pytest.raises(InvalidArgument):
        verbs.play("x" * (verbs.MAX_QUERY + 1), "track")
    with pytest.raises(InvalidArgument):
        verbs.play("Formidable", "track", provider="s" * (verbs.MAX_PROVIDER + 1))
    with pytest.raises(InvalidArgument):
        verbs.play("Formidable", "symphony")


def test_volume_stays_inside_the_contract() -> None:
    assert verbs.volume(100, None).args == {"value": 100, "mode": "absolute"}
    assert verbs.volume(-100, None, relative=True).args == {"value": -100, "mode": "relative"}
    for bad in (101, -1, 40.5, True, "40"):
        with pytest.raises(InvalidArgument):
            verbs.volume(bad, None)
    with pytest.raises(InvalidArgument):
        verbs.volume(-101, None, relative=True)


def test_a_speech_level_goes_only_with_speech_on() -> None:
    assert verbs.home_theater("speech_on", "séjour", 3).args == {
        "target": SEJOUR, "value": "speech_on", "level": 3}
    for value, level in (("speech_off", 1), ("tv", 0), ("speech_on", 5), ("speech_on", -1)):
        with pytest.raises(InvalidArgument):
            verbs.home_theater(value, "séjour", level)


def test_which_verbs_change_something() -> None:
    assert {verb for verb, mutating in verbs.VERBS.items() if not mutating} == {
        "now_playing", "speaker_info", "targets", "sources"}
