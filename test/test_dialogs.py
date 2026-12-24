"""What the skill says: a dialog for every answer key, error code and hub state, in every locale.

The bridge answers with a key and placeholders; the hub says them in the person's language. No
answer may be spoken as a dialog's name or with a hole in it, in any of the 16 locales.
"""
from __future__ import annotations

import json
import string
from pathlib import Path

import pytest
from house import answer, hub_error, said

from thalovant_skill_sonos import ANSWERS, ERROR_CODES, HUB_DIALOGS, NOT_FOUND, verbs
from thalovant_skill_sonos.connector import ANSWER, TIMEOUT, UNROUTED, Outcome

LOCALE = Path(__file__).resolve().parents[1] / "thalovant_skill_sonos" / "locale"
LOCALES = json.loads((LOCALE / "supported.json").read_text(encoding="utf-8"))["locales"]
OTHERS = [locale for locale in LOCALES if locale not in ("en-US", "fr-FR")]
MARKER = "# English: no translation yet"
GENERIC = "# General failure line: no specific translation yet"

#: Everything a bridge may put in an answer, with made-up names.
FULL = {"title": "Racine carrée", "artist": "Zoé Bérubé", "player": "Séjour", "other": "Cuisine",
        "query": "Racine carrée", "level": 40, "count": 3, "provider": "Deezer",
        "model": "Beam", "version": "85.0-64200"}
#: Dialogs the code names outside the tables.
ELSEWHERE = {"done", "error.volume", "hub.unreachable", "link.lost", "link.timeout", "link.offline",
             "music.artist.room", "music.artist", "music.artist.unknown", "music.failed",
             "music.targets", "music.targets.none", "music.sources", "music.sources.none"}
PAUSE = verbs.playback("pause", None)


def placeholders(line: str) -> set[str]:
    """The `{names}` of one dialog line."""
    return {name for _, name, _, _ in string.Formatter().parse(line) if name}


def full_for(key: str) -> dict:
    """`FULL`, with the level a speech-enhancement answer may carry."""
    return {**FULL, "level": 2} if key == "sonos_speech_level" else dict(FULL)


def kind_of(key: str) -> str:
    """Whether the contract sends `key` as a success or as an error."""
    errors = {"music_not_found", "music_failed", "music_no_favorites", "music_nothing_playing",
              "music_player_unavailable", "music_provider_not_configured", "music_provider_unknown",
              "sonos_no_home_theater", "sonos_which_room", "sonos_queue_end", "sonos_provider_sign_in"}
    return "error" if key in errors else "action_done"


def rendered(house, dialog: str, lang: str, data: dict) -> set[str]:
    """Every sentence `dialog` can become in `lang` with `data`."""
    return {line.format(**data) for line in house.lines(dialog, lang)}


def assert_a_real_sentence(spoken: list[str]) -> str:
    """Exactly one sentence, with no hole and no dialog name in it."""
    assert len(spoken) == 1, spoken
    line = spoken[0]
    assert line.strip() and "{" not in line and "}" not in line, line
    assert not line.startswith(("music.", "sonos.", "link.", "error.", "hub.", "bridge.")), line
    assert "#" not in line
    return line


# -- the tables and the files agree ----------------------------------------------------------

def named_dialogs() -> set[str]:
    """Every dialog the code can say."""
    names = set(ELSEWHERE) | set(HUB_DIALOGS.values()) | set(NOT_FOUND.values())
    for row in (*ANSWERS.values(), *ERROR_CODES.values()):
        names.update(row)
    return names


def test_every_dialog_the_code_names_exists_and_no_file_is_left_over() -> None:
    files = {path.name.removesuffix(".dialog") for path in (LOCALE / "en-US" / "dialog").iterdir()}
    assert files == named_dialogs()


def test_every_key_of_the_contract_has_a_row() -> None:
    shared = """music_playing music_playing_by music_queued_next music_queued_add music_favorites
        music_no_favorites music_not_found music_failed music_nothing_playing music_now_playing
        music_now_playing_by music_now_paused music_now_paused_by music_shuffle_on music_shuffle_off
        music_repeat_off music_repeat_one music_repeat_all music_unjoined music_muted music_unmuted
        music_paused music_resumed music_stopped music_next music_previous music_joined
        music_volume_set music_volume_up music_volume_down music_targets music_player_unavailable
        music_sources music_provider_not_configured music_provider_unknown""".split()
    own = """sonos_joined_all sonos_night_on sonos_night_off sonos_speech_on sonos_speech_off
        sonos_speech_level sonos_tv sonos_no_home_theater sonos_speaker_info sonos_which_room
        sonos_queue_end sonos_provider_sign_in""".split()
    assert set(ANSWERS) == set(shared) | set(own)
    assert set(ERROR_CODES) == {"not_found", "player_unavailable", "permission", "auth", "unreachable",
                                "timeout", "server", "invalid_request", "unsupported", "busy",
                                "provider_not_configured", "provider_unknown"}
    assert set(HUB_DIALOGS) == {"not_linked", "agent_unavailable", "busy", "not_available",
                                "invalid_request", "unsupported", "timeout"}


@pytest.mark.parametrize("key", sorted(ANSWERS))
def test_every_row_ends_with_a_line_that_needs_nothing(house, key) -> None:
    last = ANSWERS[key][-1]
    assert all(not placeholders(line) for line in house.lines(last, "en-US")), last


# -- every key, every locale -----------------------------------------------------------------

@pytest.mark.parametrize("lang", LOCALES)
@pytest.mark.parametrize("key", sorted(set(ANSWERS) - {"music_targets", "music_sources"}))
def test_a_key_with_all_its_placeholders_says_its_richest_line(house, key, lang) -> None:
    data = full_for(key)
    house.skill.speak_answer(said("…", lang=lang), PAUSE, answer(key, kind_of(key), **data), lang)
    line = assert_a_real_sentence(house.spoken())
    assert line in rendered(house, ANSWERS[key][0], lang, data)


@pytest.mark.parametrize("lang", LOCALES)
@pytest.mark.parametrize("key", sorted(set(ANSWERS) - {"music_targets", "music_sources"}))
def test_a_key_with_no_placeholder_still_says_a_whole_sentence(house, key, lang) -> None:
    house.skill.speak_answer(said("…", lang=lang), PAUSE, answer(key, kind_of(key)), lang)
    line = assert_a_real_sentence(house.spoken())
    assert any(line in house.lines(dialog, lang) for dialog in ANSWERS[key])


@pytest.mark.parametrize("lang", LOCALES)
@pytest.mark.parametrize("code", sorted(ERROR_CODES))
def test_a_bridge_error_without_a_key_is_said_by_its_code(house, code, lang) -> None:
    body = {"origin": "connector", "response_type": "error", "error_code": code}
    assert house.skill.speak_answer(said("…", lang=lang), PAUSE, body, lang) is False
    line = assert_a_real_sentence(house.spoken())
    assert any(line in house.lines(dialog, lang) for dialog in ERROR_CODES[code])
    assert "thalovant_claimed" not in (house.speech()[0].data.get("meta") or {})


@pytest.mark.parametrize("lang", LOCALES)
@pytest.mark.parametrize("code", sorted(HUB_DIALOGS))
def test_a_hub_error_is_said_as_the_state_of_the_link(house, code, lang) -> None:
    outcome = Outcome(ANSWER, "r1", hub_error(code))
    assert house.skill.speak_outcome(said("…", lang=lang), PAUSE, outcome, lang) is False
    line = assert_a_real_sentence(house.spoken())
    assert line in house.lines(HUB_DIALOGS[code], lang)


@pytest.mark.parametrize("lang", LOCALES)
@pytest.mark.parametrize(("kind", "dialog"), [(UNROUTED, "hub.unreachable"), (TIMEOUT, "link.timeout")])
def test_no_answer_at_all_is_said_too(house, kind, dialog, lang) -> None:
    house.skill.speak_outcome(said("…", lang=lang), PAUSE, Outcome(kind, "r1", None), lang)
    assert assert_a_real_sentence(house.spoken()) in house.lines(dialog, lang)


@pytest.mark.parametrize("lang", LOCALES)
@pytest.mark.parametrize(("media", "dialog"), [
    (("Racine carrée", "album"), "music.not_found.album"),
    (("Zoé Bérubé", "artist"), "music.not_found.artist"),
    (("Soirée", "playlist"), "music.not_found.playlist"),
    (("Les Années lumière", "podcast"), "music.not_found.podcast"),
    (("FIP", "radio"), "music.not_found.radio"),
    (("Formidable", "track"), "music.not_found.track"),
])
def test_nothing_found_names_the_kind_of_thing_asked_for(house, media, dialog, lang) -> None:
    act = verbs.play(media[0], media[1], "Cuisine")
    house.skill.speak_answer(said("…", lang=lang), act, answer("music_not_found", "error", "not_found"), lang)
    line = assert_a_real_sentence(house.spoken())
    assert line in rendered(house, dialog, lang, {"query": media[0]})
    assert media[0] in line


@pytest.mark.parametrize("lang", LOCALES)
@pytest.mark.parametrize(("kind", "dialog"), [("album", "music.not_found.album.artist"),
                                              ("track", "music.not_found.track.artist")])
def test_nothing_found_names_the_artist_asked_for(house, kind, dialog, lang) -> None:
    act = verbs.play("Racine carrée", kind, None, artist="Zoé Bérubé")
    house.skill.speak_answer(said("…", lang=lang), act, answer("music_not_found", "error", "not_found"), lang)
    line = assert_a_real_sentence(house.spoken())
    assert line in rendered(house, dialog, lang, {"query": "Racine carrée", "artist": "Zoé Bérubé"})


# -- English and French, word for word --------------------------------------------------------

EXACT = [
    ("en-US", "music_playing_by", FULL, {"Playing Racine carrée by Zoé Bérubé on Séjour.",
                                         "Okay, Racine carrée by Zoé Bérubé on Séjour."}),
    ("fr-FR", "music_playing_by", FULL, {"Je joue Racine carrée de Zoé Bérubé sur Séjour.",
                                         "D'accord, Racine carrée de Zoé Bérubé sur Séjour."}),
    ("en-US", "music_volume_up", {"level": 40}, {"Volume up to 40 percent."}),
    ("fr-FR", "music_volume_down", {"level": 20}, {"Volume baissé à 20 pour cent."}),
    ("en-US", "music_joined", {"player": "Séjour", "other": "Cuisine"},
     {"Séjour and Cuisine now play together."}),
    ("fr-FR", "music_joined", {"player": "Séjour", "other": "Cuisine"},
     {"Séjour et Cuisine jouent maintenant ensemble."}),
    ("en-US", "sonos_speech_level", {"player": "Séjour", "level": 3},
     {"Speech enhancement is at level 3 for Séjour."}),
    ("fr-FR", "sonos_night_on", {"player": "Séjour"}, {"Le mode nuit est activé sur Séjour."}),
    ("en-US", "sonos_speaker_info", {"player": "Séjour", "model": "Beam", "version": "85.0-64200"},
     {"Séjour: model Beam, software version 85.0-64200."}),
    ("fr-FR", "sonos_speaker_info", {"player": "Séjour", "model": "Beam"}, {"Séjour : modèle Beam."}),
    ("en-US", "sonos_which_room", {"count": 6},
     {"I don't know which room to use: your Sonos has 6. Say the room, for example, in the kitchen."}),
    ("fr-FR", "sonos_provider_sign_in", {"provider": "Deezer"},
     {"Il faut d'abord se connecter à Deezer sur ta passerelle Thalovant pour que je puisse l'utiliser."}),
    ("en-US", "sonos_queue_end", {"player": "Séjour"}, {"There is nothing else in the queue."}),
    ("de-DE", "music_now_playing_by", FULL, {"Racine carrée von Zoé Bérubé auf Séjour"}),
    ("es-ES", "music_player_unavailable", {"player": "Séjour"},
     {"No he encontrado el altavoz Séjour", "No se ha encontrado el altavoz Séjour"}),
    ("pl-PL", "music_volume_set", {"level": 40}, {"40 %"}),
    ("it-IT", "music_paused", {}, {"Paused."}),
]


@pytest.mark.parametrize(("lang", "key", "data", "expected"), EXACT,
                         ids=[f"{row[0]}:{row[1]}" for row in EXACT])
def test_the_sentence_itself(house, lang, key, data, expected) -> None:
    house.skill.speak_answer(said("…", lang=lang), PAUSE, answer(key, kind_of(key), **data), lang)
    assert house.spoken()[0] in expected


# -- what the request knows and the answer left out -------------------------------------------

def test_the_room_that_was_asked_for_is_named_when_the_answer_leaves_it_out(house) -> None:
    act = verbs.home_theater("night_on", "Séjour")
    house.skill.speak_answer(said("…"), act, answer("sonos_night_on"), "en-US")
    assert house.spoken() == ["Night sound is on for Séjour."]


def test_a_room_that_is_not_there_is_never_named_from_the_request(house) -> None:
    act = verbs.playback("pause", "Grenier")
    house.skill.speak_answer(said("…"), act, answer("music_player_unavailable", "error"), "en-US")
    assert house.spoken() == ["I can't reach that Sonos speaker."]


def test_the_title_asked_for_is_said_when_the_answer_names_none(house) -> None:
    act = verbs.play("Formidable", "track", None, provider="Deezer")
    house.skill.speak_answer(said("…", lang="fr-FR"), act,
                             answer("music_provider_not_configured", "error"), "fr-FR")
    assert house.spoken() == ["Deezer n'est pas configuré sur ton Sonos."]


@pytest.mark.parametrize(("data", "expected"), [
    ({"level": 400}, "The volume is set."),
    ({"level": -3}, "The volume is set."),
    ({"level": "40"}, "The volume is set."),
    ({"level": True}, "The volume is set."),
    ({"level": 40.5}, "The volume is set."),
    ({"level": 100}, "Volume 100 percent."),
])
def test_a_number_out_of_its_range_is_not_said(house, data, expected) -> None:
    house.skill.speak_answer(said("…"), PAUSE, answer("music_volume_set", **data), "en-US")
    assert house.spoken() == [expected]


def test_a_speech_level_above_four_is_not_said(house) -> None:
    house.skill.speak_answer(said("…"), PAUSE, answer("sonos_speech_level", level=9, player="Séjour"), "en-US")
    assert house.spoken() == ["Speech enhancement is on for Séjour."]


def test_a_success_this_version_has_no_line_for_is_still_a_success(house) -> None:
    assert house.skill.speak_answer(said("…", lang="fr-FR"), PAUSE, answer("sonos_something_new"), "fr-FR")
    assert house.spoken() == ["C'est fait."]
    assert house.speech()[0].data["meta"]["thalovant_claimed"] is True


def test_an_error_this_version_has_no_line_for_is_a_plain_failure(house) -> None:
    body = answer("sonos_something_new", "error", "something_new")
    assert house.skill.speak_answer(said("…"), PAUSE, body, "en-US") is False
    assert house.spoken() == ["Sonos could not do that. Please try again."]


def test_an_answer_with_nothing_usable_in_it_is_a_plain_failure(house) -> None:
    for body in ({}, {"response_type": 7, "speech_key": ["x"], "placeholders": "no"}):
        house.reset()
        assert house.skill.speak_answer(said("…"), PAUSE, body, "en-US") is False
        assert house.spoken() == ["Sonos could not do that. Please try again."]


def test_a_hub_error_this_version_does_not_know_is_a_plain_failure(house) -> None:
    outcome = Outcome(ANSWER, "r1", {"origin": "hub", "response_type": "error", "error_code": "new_one"})
    house.skill.speak_outcome(said("…"), PAUSE, outcome, "en-US")
    assert house.spoken() == ["Sonos could not do that. Please try again."]


# -- a link that dropped ----------------------------------------------------------------------

def test_a_request_that_left_before_the_link_dropped_may_have_worked(house) -> None:
    outcome = Outcome(ANSWER, "r1", hub_error("agent_unavailable", delivered=True))
    house.skill.speak_outcome(said("…"), PAUSE, outcome, "en-US")
    assert house.spoken() == ["I lost contact with your home bridge, so I can't tell if that worked."]


def test_a_question_that_left_before_the_link_dropped_is_just_unanswered(house) -> None:
    outcome = Outcome(ANSWER, "r1", hub_error("agent_unavailable", delivered=True))
    house.skill.speak_outcome(said("…"), verbs.now_playing(None), outcome, "en-US")
    assert house.spoken() == list(house.lines("link.offline", "en-US"))


def test_a_request_that_never_left_is_the_home_out_of_reach(house) -> None:
    outcome = Outcome(ANSWER, "r1", hub_error("agent_unavailable", delivered=False))
    house.skill.speak_outcome(said("…", lang="fr-FR"), PAUSE, outcome, "fr-FR")
    assert house.spoken() == list(house.lines("link.offline", "fr-FR"))


# -- lists ------------------------------------------------------------------------------------

ROOMS = [{"name": "Cuisine", "kind": "player", "available": True, "here": True},
         {"name": "Séjour", "kind": "player", "available": True, "here": False},
         {"name": "Grenier", "kind": "player", "available": False, "here": False},
         {"name": "Cuisine + Séjour", "kind": "group", "available": True, "here": False}]
SERVICES = [{"name": "Deezer", "domain": "deezer", "available": True},
            {"name": "TuneIn", "domain": "tunein", "available": True},
            {"name": "Qobuz", "domain": "qobuz", "available": False}]


@pytest.mark.parametrize(("lang", "expected"), [
    ("en-US", "Your Sonos rooms, 2 in all: Cuisine and Séjour."),
    ("fr-FR", "Tes pièces Sonos, 2 en tout : Cuisine et Séjour."),
])
def test_the_rooms_are_said_by_name(house, lang, expected) -> None:
    body = answer("music_targets", "query_answer", items=ROOMS, count=4)
    assert house.skill.speak_answer(said("…", lang=lang), verbs.targets(), body, lang)
    assert house.spoken() == [expected]  # only what can play now, rooms before groups


@pytest.mark.parametrize(("lang", "expected"), [
    ("en-US", "Your music services, 2 in all: Deezer and TuneIn."),
    ("fr-FR", "Tes services de musique, 2 en tout : Deezer et TuneIn."),
])
def test_the_services_are_said_by_name(house, lang, expected) -> None:
    body = answer("music_sources", "query_answer", items=SERVICES, count=3)
    house.skill.speak_answer(said("…", lang=lang), verbs.sources(), body, lang)
    assert house.spoken() == [expected]


@pytest.mark.parametrize("lang", LOCALES)
@pytest.mark.parametrize(("act", "key", "items"), [(verbs.targets(), "music_targets", ROOMS),
                                                   (verbs.sources(), "music_sources", SERVICES)])
def test_a_list_is_a_whole_sentence_in_every_locale(house, act, key, items, lang) -> None:
    house.skill.speak_answer(said("…", lang=lang), act, answer(key, "query_answer", items=items), lang)
    line = assert_a_real_sentence(house.spoken())
    assert items[0]["name"] in line and items[1]["name"] in line and "2" in line
    assert items[2]["name"] not in line


@pytest.mark.parametrize("lang", LOCALES)
@pytest.mark.parametrize(("act", "key", "none"), [(verbs.targets(), "music_targets", "music.targets.none"),
                                                  (verbs.sources(), "music_sources", "music.sources.none")])
def test_an_empty_list_says_so(house, act, key, none, lang) -> None:
    for items in ([], None, "rooms", [{"name": "Grenier", "kind": "player", "available": False}]):
        house.reset()
        house.skill.speak_answer(said("…", lang=lang), act, answer(key, "query_answer", items=items), lang)
        assert assert_a_real_sentence(house.spoken()) in house.lines(none, lang)


def test_a_list_is_never_longer_than_the_contract_allows(house) -> None:
    items = [{"name": f"Pièce {n}", "kind": "player", "available": True} for n in range(60)]
    house.skill.speak_answer(said("…"), verbs.targets(), answer("music_targets", "query_answer", items=items),
                             "en-US")
    assert "32 in all" in house.spoken()[0] and "Pièce 32" not in house.spoken()[0]


# -- which artist -----------------------------------------------------------------------------

@pytest.mark.parametrize(("lang", "data", "expected"), [
    ("en-US", {"title": "Formidable", "artist": "Zoé Bérubé", "player": "Séjour"}, "Zoé Bérubé, on Séjour."),
    ("fr-FR", {"title": "Formidable", "artist": "Zoé Bérubé"}, "C'est Zoé Bérubé."),
    ("en-US", {"title": "Formidable"}, "I don't know who the artist is."),
    ("de-DE", {"title": "Formidable", "artist": "Zoé Bérubé", "player": "Séjour"}, "Zoé Bérubé auf Séjour"),
])
def test_which_artist_names_the_artist_only(house, lang, data, expected) -> None:
    key = "music_now_playing_by" if "artist" in data else "music_now_playing"
    house.skill.speak_answer(said("…", lang=lang), verbs.now_playing(None), answer(key, "query_answer", **data),
                             lang, artist_only=True)
    assert house.spoken() == [expected]


def test_which_artist_with_nothing_playing_says_nothing_is_playing(house) -> None:
    house.skill.speak_answer(said("…"), verbs.now_playing(None), answer("music_nothing_playing", "error"),
                             "en-US", artist_only=True)
    assert house.spoken() == ["Nothing is playing right now."]


# -- words that are not ours ------------------------------------------------------------------

@pytest.mark.parametrize(("title", "said_as"), [
    ("<speak>Racine <break time='9s'/>carrée</speak>", "Racine carrée"),
    ("Racine\n\x07carrée\x00", "Racine carrée"),
    ("{player} {0} {title!r}", "player 0 title!r"),
    ("AC/DC", "AC/DC"),
    ("Guns N' Roses", "Guns N' Roses"),
])
def test_a_title_from_outside_is_cleaned_before_it_is_said(house, title, said_as) -> None:
    house.skill.speak_answer(said("…"), PAUSE, answer("music_playing", title=title), "en-US")
    assert house.spoken()[0] in {f"Playing {said_as}.", f"Okay, {said_as}."}


def test_a_title_that_is_nothing_but_markup_falls_back_to_the_plain_line(house) -> None:
    house.skill.speak_answer(said("…"), PAUSE, answer("music_playing", title="<p></p>", player=" \n "), "en-US")
    assert house.spoken() == ["Okay."]


def test_a_very_long_title_is_cut(house) -> None:
    house.skill.speak_answer(said("…"), PAUSE, answer("music_playing", title="la " * 400), "en-US")
    assert len(house.spoken()[0]) < 200


def test_room_and_service_names_in_a_list_are_cleaned_too(house) -> None:
    items = [{"name": "<b>Cuisine</b>", "kind": "player", "available": True},
             {"name": "{count}", "kind": "player", "available": True},
             {"name": "\x00", "kind": "player", "available": True}]
    house.skill.speak_answer(said("…"), verbs.targets(), answer("music_targets", "query_answer", items=items),
                             "en-US")
    assert house.spoken() == ["Your Sonos rooms, 2 in all: Cuisine and count."]


def test_a_placeholder_the_bridge_invented_is_ignored(house) -> None:
    house.skill.speak_answer(said("…"), PAUSE,
                             answer("music_paused", player={"name": "x"}, extra=["y"], title=None), "en-US")
    assert house.spoken() == ["Paused."]


# -- the 14 locales that are not maintained by hand -------------------------------------------

@pytest.mark.parametrize("lang", OTHERS)
def test_an_untranslated_line_is_the_current_english_one(lang) -> None:
    """A file under the marker is a copy of the English file; a stale copy would say old words."""
    marked = 0
    for path in sorted((LOCALE / lang / "dialog").glob("*.dialog")):
        lines = path.read_text(encoding="utf-8").splitlines()
        if lines[0] == MARKER:
            marked += 1
            english = (LOCALE / "en-US" / "dialog" / path.name).read_text(encoding="utf-8").splitlines()
            assert lines[1:] == english, path
        elif lines[0] == GENERIC:
            failed = (LOCALE / lang / "dialog" / "music.failed.dialog").read_text(encoding="utf-8")
            assert lines[1:] == failed.splitlines(), path
            assert lines[1:] != (LOCALE / "en-US" / "dialog" / "music.failed.dialog").read_text(
                encoding="utf-8").splitlines()
        else:
            assert not any(line.startswith("#") for line in lines), path
    assert marked == 46


def test_english_and_french_have_no_borrowed_line() -> None:
    for lang in ("en-US", "fr-FR"):
        for path in (LOCALE / lang / "dialog").glob("*.dialog"):
            assert "#" not in path.read_text(encoding="utf-8"), path
