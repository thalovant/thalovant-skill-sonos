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
    # A stage hands "-5" over as "5": the sign written onto the figure comes back with it.
    ("5", ["set the bass to -5 please in the kitchen"], "-5"),
    ("5", ["mets les basses à \u22125 s'il te plaît"], "\u22125"),
    ("5", ["set the bass to 5 in the kitchen"], "5"),
    ("5", ["play track 4-5 in the kitchen"], "5"),
    ("rumours", ["play -Rumours in the kitchen"], "Rumours"),
])
def test_a_value_handed_over_in_lower_case_gets_its_letters_back(
        value: str, phrasings: list[str], said: str) -> None:
    assert slots.as_said(value, phrasings) == said


def test_the_language_of_a_tag() -> None:
    assert [slots.language(tag) for tag in ("fr-CA", "en_US", "de", "", None)] == [
        "fr", "en", "de", "", ""]


# -- round 2: whole numbers, lengths of time, and what is no room -----------------------------

@pytest.mark.parametrize(("said", "lang", "number"), [
    ("5", "en-US", 5), ("minus three", "en-US", -3), ("negative 10", "en-US", -10), ("-3", "en-US", -3),
    ("−4", "en-US", -4), ("plus 4", "en-US", 4), ("+2", "en-US", 2), ("zero", "en-US", 0),
    ("moins trois", "fr-FR", -3), ("moins 10", "fr-FR", -10), ("plus 6", "fr-FR", 6),
    ("dix", "fr-FR", 10), ("３", "fr-FR", 3),
])
def test_a_whole_number_is_read_with_its_sign(said: str, lang: str, number: int) -> None:
    assert slots.whole(said, lang, -10, 10) == number


@pytest.mark.parametrize("said", ["", "eleven", "-11", "minus", "a bit", "2.5", "one and a half",
                                  "loud", None, "moins"])
def test_what_is_no_whole_number_in_range_is_refused(said: str | None) -> None:
    with pytest.raises(InvalidArgument):
        slots.whole(said, "en-US" if said != "moins" else "fr-FR", -10, 10)


@pytest.mark.parametrize(("minutes", "hours", "lang", "total"), [
    ("30", None, "en-US", 30), ("thirty", None, "en-US", 30), ("a", None, "en-US", 1),
    (None, "an", "en-US", 60), (None, "two", "en-US", 120), (None, "half an", "en-US", 30),
    (None, "1.5", "en-US", 90), (None, "one and a half", "en-US", 90),
    (None, "a quarter of an", "en-US", 15),
    ("quatre-vingt-dix", None, "fr-FR", 90), ("une", None, "fr-FR", 1), (None, "une", "fr-FR", 60),
    (None, "une demi", "fr-FR", 30), (None, "deux", "fr-FR", 120),
])
def test_minutes_are_read_from_minutes_or_from_hours(minutes, hours, lang: str, total: int) -> None:
    assert slots.minutes(minutes, hours, lang) == total


@pytest.mark.parametrize(("sentence", "lang", "total"), [
    ("mets une minuterie de sommeil d'une demi-heure", "fr-FR", 30),
    ("Mets une minuterie de sommeil d’une heure dans la cuisine", "fr-CA", 60),
    ("règle la minuterie de veille D'UNE DEMI-HEURE sur sonos", "fr-FR", 30),
    ("mets une minuterie de sommeil de deux heures", "fr-FR", None),  # a number: read from its slot
    ("mets une minuterie d'une heureuse soirée", "fr-FR", None),
    ("set a sleep timer for an hour", "en-US", None),  # English says its lengths in a slot
    ("", "fr-FR", None), (None, "fr-FR", None), (30, "fr-FR", None),
])
def test_a_length_a_line_holds_in_words_is_read_from_the_sentence(sentence, lang, total) -> None:
    assert slots.worded_minutes(sentence, lang) == total


@pytest.mark.parametrize(("minutes", "hours"), [(None, None), ("", ""), ("a while", None),
                                                ("2.5", None), (None, "some")])
def test_what_is_no_whole_number_of_minutes_is_refused(minutes, hours) -> None:
    with pytest.raises(InvalidArgument):
        slots.minutes(minutes, hours, "en-US")


@pytest.mark.parametrize(("seconds", "minutes", "lang", "total"), [
    ("30", None, "en-US", 30), ("forty five", None, "en-US", 45), (None, "a", "en-US", 60),
    (None, "two", "en-US", 120), (None, "half a", "en-US", 30), (None, None, "en-US", None),
    ("trente", None, "fr-FR", 30), (None, "une", "fr-FR", 60), ("une", None, "fr-FR", 1),
])
def test_seconds_are_read_from_seconds_or_from_minutes(seconds, minutes, lang: str, total) -> None:
    assert slots.seconds(seconds, minutes, lang) == total


def test_a_length_that_is_no_whole_number_of_seconds_is_refused() -> None:
    for seconds, minutes in (("2.5", None), ("a few", None), (None, "some")):
        with pytest.raises(InvalidArgument):
            slots.seconds(seconds, minutes, "en-US")


@pytest.mark.parametrize(("said", "lang"), [
    ("the music player", "en-US"), ("music", "en-US"), ("the Music", "en-US"), ("the speakers", "en-US"),
    ("my speaker", "en-US"), ("the music speakers", "en-US"), ("the player", "en-US"),
    ("la musique", "fr-FR"), ("le lecteur de musique", "fr-FR"), ("les enceintes", "fr-FR"),
    ("l'enceinte", "fr-FR"), ("du lecteur", "fr-FR"), ("les enceintes de musique", "fr-FR"),
])
def test_the_music_or_what_plays_it_is_no_room(said: str, lang: str) -> None:
    assert slots.room(said, lang, BRAND) is None
    assert slots.names_the_music(said, lang) is True


@pytest.mark.parametrize(("said", "lang", "room"), [
    ("the Music Room", "en-US", "Music Room"), ("the tv", "en-US", "tv"), ("TV", "en-US", "TV"),
    ("the speaker room", "en-US", "speaker room"), ("Player One", "en-US", "Player One"),
    ("la salle de musique", "fr-FR", "salle de musique"), ("la télé", "fr-FR", "télé"),
    ("toutes les pièces", "fr-FR", "toutes les pièces"),  # no word of the list: sent as it was said
    ("Musik", "de-DE", "Musik"),  # a language with no list
])
def test_a_room_whose_name_only_holds_such_a_word_stays_a_room(said: str, lang: str, room: str) -> None:
    assert slots.room(said, lang, BRAND) == room
    assert slots.names_the_music(said, lang) is False


def test_nothing_said_where_a_room_goes_does_not_name_the_music() -> None:
    for said in (None, "", "the", "sonos", 7):
        assert slots.names_the_music(said, "en-US") is False


@pytest.mark.parametrize(("sentence", "lang", "holds"), [
    ("skip forward 30 seconds in this song", "en-US", True),
    ("fast forward the Track", "en-US", True),
    ("skip forward 30 seconds", "en-US", False),
    ("skip forward 30 seconds on the musical", "en-US", False),
    ("avance de 30 secondes dans cette chanson", "fr-FR", True),
    ("avance la musique d'une minute", "fr-FR", True),
    ("avance de 30 secondes", "fr-FR", False),
    (None, "en-US", False),
])
def test_a_sentence_holds_a_word_for_the_music_or_not(sentence, lang: str, holds: bool) -> None:
    assert slots.mentions_music(sentence, lang) is holds


@pytest.mark.parametrize(("said", "lang", "room"), [
    ("the music player in the kitchen", "en-US", "kitchen"),
    ("music in the Kitchen", "en-US", "Kitchen"),
    ("the speakers of Zoé's Office", "en-US", "Zoé's Office"),
    ("la musique de la Cuisine", "fr-FR", "Cuisine"),
    ("le lecteur de musique dans l'Entrée", "fr-FR", "Entrée"),
    ("l'enceinte du Bureau de Zoé", "fr-FR", "Bureau de Zoé"),
    ("la musique dans le lecteur de musique", "fr-FR", None),
    # A room that only starts like one of those words is a room.
    ("Music Room", "en-US", "Music Room"),
    ("the player lounge", "en-US", "player lounge"),
    ("Musique et Jeux", "fr-FR", "Musique et Jeux"),
    ("the speaker in", "en-US", "speaker in"),
])
def test_the_music_or_its_player_said_before_a_room_leaves_the_room(
        said: str, lang: str, room: str | None) -> None:
    assert slots.room(said, lang) == room
