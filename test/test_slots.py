"""The one place where a value a person said is changed (`thalovant_skill_sonos.slots`).

A name keeps its capitals, its accents and its punctuation. A room loses its article and the word
"Sonos". A level is a whole number. Nothing else in the skill touches a value: `test_parsing.py`
checks that through a real core.
"""
from __future__ import annotations

import pytest
from thalovant_skillkit.text import fold_words

from thalovant_skill_sonos import slots
from thalovant_skill_sonos.verbs import InvalidArgument

SERVICES = {fold_words(name) for name in ("Spotify", "Apple Music", "TuneIn", "Music Library")}
BRAND = {"sonos"}


@pytest.mark.parametrize(("said", "kept"), [
    ("Rumours", "Rumours"),
    ("  Don't   Stop Me Now ", "Don't Stop Me Now"),
    ("AC/DC", "AC/DC"),
    ("Beyoncé", "Beyoncé"),
    ("99% Invisible", "99% Invisible"),
    ("Hey Ya!", "Hey Ya!"),
    ("THUNDERSTRUCK", "THUNDERSTRUCK"),
    ("L'Été indien", "L'Été indien"),
    ("Imagine,", "Imagine"),
    ("\u00ab La Bohème \u00bb", "La Bohème"),
    ('"Heroes"', "Heroes"),
    ("Guns N' Roses", "Guns N' Roses"),
    ("", ""),
])
def test_a_name_is_kept_as_it_was_said(said: str, kept: str) -> None:
    assert slots.name(said) == kept


def test_a_name_that_is_no_text_is_nothing() -> None:
    assert slots.name(None) == "" and slots.name(40) == ""


def test_a_decomposed_accent_is_the_same_name() -> None:
    assert slots.name("Se\u0301jour") == "Séjour"


@pytest.mark.parametrize(("said", "lang", "room"), [
    ("the Kitchen", "en-US", "Kitchen"),
    ("my Den", "en-US", "Den"),
    ("Zoé's Office", "en-US", "Zoé's Office"),
    ("Bedroom 2", "en-US", "Bedroom 2"),
    ("the kitchen Sonos", "en-US", "kitchen"),
    ("the Sonos", "en-US", None),
    ("Sonos", "en-US", None),
    ("la Cuisine", "fr-FR", "Cuisine"),
    ("le Bureau de Zoé", "fr-FR", "Bureau de Zoé"),
    ("l'Entrée", "fr-FR", "Entrée"),
    ("l\u2019Entrée", "fr-FR", "Entrée"),
    ("la Chambre d'amis", "fr-FR", "Chambre d'amis"),
    ("du Séjour", "fr-FR", "Séjour"),
    ("le Sonos", "fr-FR", None),
    ("THE KITCHEN", "en-US", "KITCHEN"),
    ("die Küche", "de-DE", "die Küche"),  # no article list for German: sent as said
    ("", "en-US", None),
    (None, "en-US", None),
])
def test_a_room_loses_its_article_and_nothing_else(said: str | None, lang: str,
                                                   room: str | None) -> None:
    assert slots.room(said, lang, BRAND) == room


@pytest.mark.parametrize(("said", "lang", "level"), [
    ("30", "en-US", 30), ("30%", "en-US", 30), ("30 %", "fr-FR", 30), ("0", "en-US", 0),
    ("100", "en-US", 100), ("\uff13\uff10", "en-US", 30),
    ("thirty", "en-US", 30), ("seventy five", "en-US", 75), ("twelve", "en-US", 12),
    ("trente", "fr-FR", 30), ("soixante-quinze", "fr-FR", 75), ("douze", "fr-FR", 12),
])
def test_a_level_is_read_from_figures_and_from_words(said: str, lang: str, level: int) -> None:
    assert slots.level(said, lang) == level


@pytest.mark.parametrize("said", ["", "101", "150", "-5", "a bit", "half", "12.5", "loud", None])
def test_what_is_no_level_is_refused(said: str | None) -> None:
    with pytest.raises(InvalidArgument):
        slots.level(said, "en-US")


@pytest.mark.parametrize(("before", "lang", "holders", "after"), [
    # the artist read "... sur Spotify" because "sur" also stands before a room
    ({"album": "Été 67", "artist": "Georges Brassens sur Spotify", "speaker": "le Bureau de Zoé"},
     "fr-FR", ("artist", "album"),
     {"album": "Été 67", "artist": "Georges Brassens", "service": "Spotify",
      "speaker": "le Bureau de Zoé"}),
    ({"album": "Rumours on Apple Music", "speaker": "the kitchen"}, "en-US", ("artist", "album"),
     {"album": "Rumours", "service": "Apple Music", "speaker": "the kitchen"}),
    # where a room goes: a service on the list is the service, and no room was said
    ({"album": "Racine carrée", "speaker": "Spotify"}, "fr-FR", ("artist", "album"),
     {"album": "Racine carrée", "service": "Spotify"}),
    ({"station": "FIP", "speaker": "the TuneIn"}, "en-US", ("station",),
     {"station": "FIP", "service": "TuneIn"}),
    # a room is a room
    ({"album": "Racine carrée", "speaker": "le Séjour"}, "fr-FR", ("artist", "album"),
     {"album": "Racine carrée", "speaker": "le Séjour"}),
    # a name that is not on the list stays in the title: "on" is a word of many titles
    ({"track": "Walking on Sunshine", "speaker": "the kitchen"}, "en-US", ("artist", "track"),
     {"track": "Walking on Sunshine", "speaker": "the kitchen"}),
    # a service already said is left alone
    ({"track": "Live on Spotify", "service": "TuneIn"}, "en-US", ("artist", "track"),
     {"track": "Live on Spotify", "service": "TuneIn"}),
    # only the slot said last can hold it
    ({"track": "Live on Spotify", "artist": "Zoé Bérubé"}, "en-US", ("artist", "track"),
     {"track": "Live on Spotify", "artist": "Zoé Bérubé"}),
    # the title is never emptied
    ({"track": "on Spotify"}, "en-US", ("artist", "track"), {"track": "on Spotify"}),
])
def test_a_service_said_after_the_word_for_a_room_is_the_service(
        before: dict, lang: str, holders: tuple[str, ...], after: dict) -> None:
    assert slots.peel_service(before, lang, SERVICES, holders) == after


def test_the_service_keeps_the_letters_it_was_said_in() -> None:
    read = slots.peel_service({"album": "Rumours on SPOTIFY"}, "en-US", SERVICES, ("album",))
    assert read == {"album": "Rumours", "service": "SPOTIFY"}


def test_without_a_list_of_services_nothing_is_taken_for_one() -> None:
    before = {"album": "Rumours on Spotify"}
    assert slots.peel_service(before, "en-US", set(), ("album",)) == before


@pytest.mark.parametrize(("value", "phrasings", "said"), [
    ("rumours", ["Play the album Rumours in the Kitchen"], "Rumours"),
    ("zoé's office", ["pause the music in Zoé's Office"], "Zoé's Office"),
    ("community radio plus", ["play FIP from Community Radio Plus"], "Community Radio Plus"),
    ("rumours", ["play something else"], "rumours"),
    ("rumours", [], "rumours"),
])
def test_a_value_handed_over_in_lower_case_gets_its_letters_back(
        value: str, phrasings: list[str], said: str) -> None:
    assert slots.as_said(value, phrasings) == said


def test_the_language_of_a_tag() -> None:
    assert [slots.language(tag) for tag in ("fr-CA", "en_US", "de", "", None)] == [
        "fr", "en", "de", "", ""]
