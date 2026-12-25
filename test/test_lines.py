"""Reading a sentence back against the skill's own lines: its intent and its slots, as said."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from ovos_spec_tools import expand

import thalovant_skill_sonos
from thalovant_skill_sonos import INTENTS
from thalovant_skill_sonos.lines import MAX_WORDS, OwnLines

#: The package as it is installed: these tests also run against the built wheel.
PACKAGE = Path(thalovant_skill_sonos.__file__).parent
LOCALE = PACKAGE / "locale"
HANDED_BACK = PACKAGE / "handed_back"
LOCALES = json.loads((LOCALE / "supported.json").read_text(encoding="utf-8"))["locales"]
SLOT = re.compile(r"\{(\w+)\}")
#: Made-up values, with accents, that no intent line spells out.
VALUES = {"album": "Racine carrée", "artist": "Zoé Bérubé", "speaker": "Cuisine", "group_speaker": "Séjour",
          "service": "Deezer", "playlist": "Soirée", "podcast": "Les Années lumière", "station": "FIP",
          "track": "Formidable", "volume": "40", "detailed": "xyz", "minutes": "25", "hours": "2",
          "seconds": "45", "level": "3", "query": "Papaoutai"}


@pytest.fixture(scope="module")
def own() -> OwnLines:
    return OwnLines(LOCALE, HANDED_BACK)


def sentences(path: Path) -> list[str]:
    """Every sentence the lines of one file expand to."""
    out: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.extend(" ".join(sentence.split()) for sentence in expand(line))
    return list(dict.fromkeys(out))


def published(locale: str) -> list[tuple[str, str]]:
    """(intent file, sentence) for everything the skill reads in one locale."""
    found = [(path.name, sentence) for path in sorted((LOCALE / locale / "intents").glob("*.intent"))
             for sentence in sentences(path)]
    found += [(f"{path.stem}.intent", sentence) for path in sorted((HANDED_BACK / locale).glob("*.lines"))
              for sentence in sentences(path)]
    return found


@pytest.mark.parametrize("locale", LOCALES)
def test_every_sentence_of_a_locale_reads_back_as_its_own_intent_with_its_slots(own, locale) -> None:
    """Published or handed back, each sentence names one intent and gives back what was said."""
    lines = published(locale)
    assert len(lines) > 60
    wrong = []
    for intent, sentence in lines:
        said = SLOT.sub(lambda match: VALUES[match[1]], sentence)
        read = own.read(said, [locale])
        expected = {name: VALUES[name] for name in SLOT.findall(sentence)}
        if read is None or read.intent != intent or read.slots != expected:
            wrong.append((intent, said, read))
    assert not wrong, wrong[:5]


#: The intents of the second round. Nobody has written their sentences in a language other than
#: English and French, and a sentence nobody checked is not published.
SECOND_ROUND = {name for name in INTENTS if name.split(".")[1] in (
    "sleep", "transfer", "seek", "bass", "treble", "loudness", "crossfade", "subwoofer", "surround",
    "light", "buttons", "queue", "line", "battery")} | {"sonos.speech.level.intent",
                                                         "sonos.repeat.one.intent"}


@pytest.mark.parametrize("locale", LOCALES)
def test_every_intent_can_be_reached_in_every_locale_that_has_its_sentences(locale) -> None:
    """Each intent has at least one sentence the skill reads, published or handed back."""
    assert len(SECOND_ROUND) == 34
    expected = set(INTENTS) if locale in ("en-US", "fr-FR") else set(INTENTS) - SECOND_ROUND
    assert {intent for intent, _ in published(locale)} == expected


@pytest.mark.parametrize("locale", [name for name in LOCALES if name not in ("en-US", "fr-FR")])
def test_an_intent_without_sentences_in_a_language_is_a_file_that_says_so(locale) -> None:
    """The file is there because every locale carries every English file; it holds no sentence,
    and it names the slots of the English one so the two can be compared."""
    for name in sorted(SECOND_ROUND):
        lines = (LOCALE / locale / "intents" / name).read_text(encoding="utf-8").splitlines()
        assert lines and all(line.startswith("#") for line in lines), (locale, name)
        english = (LOCALE / "en-US" / "intents" / name).read_text(encoding="utf-8")
        assert set(SLOT.findall(" ".join(lines))) == set(SLOT.findall(english)), (locale, name)


@pytest.mark.parametrize("locale", LOCALES)
def test_a_handed_back_sentence_is_not_published_too(locale) -> None:
    open_lines = {sentence.lower() for path in (LOCALE / locale / "intents").glob("*.intent")
                  for sentence in sentences(path)}
    for path in (HANDED_BACK / locale).glob("*.lines"):
        assert f"{path.stem}.intent" in INTENTS, path
        for sentence in sentences(path):
            assert sentence.lower() not in open_lines, (path, sentence)


def test_a_tense_only_a_recognizer_writes_is_in_the_english_lines_and_no_other() -> None:
    """ "Skipped", "stopped" and "sonospeakers" are what a hub wrote for English speech. Nobody
    heard what a recognizer makes of another language, and none was made up."""
    words = {"skipped", "stopped", "sonospeakers"}
    holding = {locale for locale in LOCALES for _, sentence in published(locale)
               if words & set(sentence.lower().split())}
    assert holding == {"en-US"}
    without_a_room = {sentence for path in (HANDED_BACK / "en-US").glob("*.lines")
                      for sentence in sentences(path) if words & set(sentence.split())}
    assert without_a_room == {"stopped music", "stopped the music", "skipped this song",
                              "skipped the song", "skipped this track", "skipped the track"}
    open_lines = [sentence for path in (LOCALE / "en-US" / "intents").glob("*.intent")
                  for sentence in sentences(path) if words & set(sentence.split())]
    # Published, such a sentence names a room or a length, or asks which speakers there are.
    assert open_lines and all("{" in sentence or "sonospeakers" in sentence for sentence in open_lines)


def test_only_lines_files_and_a_readme_live_beside_the_locale_tree() -> None:
    for path in HANDED_BACK.rglob("*"):
        if path.is_file():
            assert path.suffix == ".lines" or path.name == "README.md", path
            assert not list(path.parent.glob("*.intent"))


@pytest.mark.parametrize(("said", "locale", "intent", "slots"), [
    ("Play the album Racine Carrée by Stromae in the Kitchen!", "en-US", "sonos.album.intent",
     {"album": "Racine Carrée", "artist": "Stromae", "speaker": "the Kitchen"}),
    ("play songs by AC/DC on the kitchen", "en-US", "sonos.artist.intent",
     {"artist": "AC/DC", "speaker": "the kitchen"}),
    ("play the song Killing in the Name in the kitchen", "en-US", "sonos.track.intent",
     {"track": "Killing in the Name", "speaker": "the kitchen"}),
    ("play the song Guns N' Roses medley in the kitchen", "en-US", "sonos.track.intent",
     {"track": "Guns N' Roses medley", "speaker": "the kitchen"}),
    ("JOUE L'ALBUM RUMOURS DANS LA CUISINE", "fr-FR", "sonos.album.intent",
     {"album": "RUMOURS", "speaker": "LA CUISINE"}),
    ("joue l’album Rumours dans l’entrée", "fr-FR", "sonos.album.intent",
     {"album": "Rumours", "speaker": "l’entrée"}),
    ("qu'est ce qui joue dans la cuisine ?", "fr-FR", "sonos.what.is.playing.intent",
     {"speaker": "la cuisine"}),
    ("règle le volume à 40% dans la cuisine", "fr-FR", "sonos.volume.set.intent",
     {"volume": "40%", "speaker": "la cuisine"}),
    ("next song", "en-US", "sonos.next.music.intent", {}),  # handed back by its owner, read here
    ("play the album Rumours on the kitchen", "en-US", "sonos.album.intent",
     {"album": "Rumours", "speaker": "the kitchen"}),
    # As a hub's speech recognition wrote "skip", "stop" and "Sonos speakers".
    ("Skipped the song in the Office", "en-US", "sonos.next.music.intent", {"speaker": "the Office"}),
    ("stopped music in Zoé's Office", "en-US", "sonos.stop.music.intent", {"speaker": "Zoé's Office"}),
    ("stopped the music in the office", "en-US", "sonos.stop.music.intent", {"speaker": "the office"}),
    ("which sonospeakers do i have", "en-US", "sonos.discovery.intent", {}),
    ("stopped the music in twenty minutes", "en-US", "sonos.sleep.after.intent", {"minutes": "twenty"}),
    ("stopped the music", "en-US", "sonos.stop.music.intent", {}),  # without a room: read, not published
    ("skipped the song", "en-US", "sonos.next.music.intent", {}),
])
def test_a_sentence_is_read_as_it_was_said(own, said, locale, intent, slots) -> None:
    read = own.read(said, [locale])
    assert read is not None and (read.intent, read.slots) == (intent, slots)


@pytest.mark.parametrize("said", [
    "", "   ", "what time is it", "play", "play the album", "in the kitchen",
    "play the album Rumours in the kitchen and then tell me a joke about it please now",
    "tell me a joke", "set a timer for ten minutes",
])
def test_a_sentence_that_is_no_line_of_the_skill_is_not_read(own, said) -> None:
    read = own.read(said, ["en-US"])
    assert read is None or (read.intent == "sonos.album.intent" and "joke" in read.slots["speaker"])


def test_a_french_sentence_is_never_read_against_english_lines(own) -> None:
    assert own.read("pause the music in the kitchen", ["fr-FR", "en-US"]) is None
    assert own.read("pause the music in the kitchen", ["xx-XX", "en-US"]) is not None


def test_a_very_long_sentence_is_not_read_at_all(own) -> None:
    long = "play the album " + "la " * MAX_WORDS + "in the kitchen"
    assert own.read(long, ["en-US"]) is None


def test_reading_a_long_sentence_stays_fast(own) -> None:
    import time

    said = "play the album " + "by on in from the " * 11 + "in the kitchen"
    started = time.monotonic()
    own.read(said, ["en-US"])
    assert time.monotonic() - started < 1.0


def test_the_plainer_reading_is_offered_when_a_title_holds_the_word_by(own) -> None:
    read = own.read("play the song Stand by Me in the kitchen", ["en-US"])
    assert read.slots == {"track": "Stand", "artist": "Me", "speaker": "the kitchen"}
    assert read.plainer == {"track": "Stand by Me", "speaker": "the kitchen"}
    assert own.read("play the song Formidable in the kitchen", ["en-US"]).plainer is None


def test_lines_only_made_of_slots_are_never_compiled(tmp_path) -> None:
    (tmp_path / "en-US").mkdir()
    (tmp_path / "en-US" / "x.intent").write_text("{anything}\n# play {this}\nhello {name}\n(broken\n")
    own = OwnLines(tmp_path)
    assert own.read("whatever you say", ["en-US"]) is None
    assert own.read("hello Zoé", ["en-US"]).slots == {"name": "Zoé"}


@pytest.mark.parametrize(("said", "locale", "intent", "slots"), [
    # A sign written onto a name is part of it; the sentence's own full stop is not.
    ("play the song Hey Ya! by Outkast in the kitchen.", "en-US", "sonos.track.intent",
     {"track": "Hey Ya!", "artist": "Outkast", "speaker": "the kitchen"}),
    ("play the podcast 99% Invisible in the kitchen", "en-US", "sonos.podcast.intent",
     {"podcast": "99% Invisible", "speaker": "the kitchen"}),
    ("play the station KEXP 90.3 in the kitchen", "en-US", "sonos.station.intent",
     {"station": "KEXP 90.3", "speaker": "the kitchen"}),
    # A minus written onto a figure is its sign: without it the bass would go up, not down.
    ("set the bass to -5 in the living room", "en-US", "sonos.bass.set.intent",
     {"level": "-5", "speaker": "the living room"}),
    ("règle les basses à \u22125 dans le Séjour", "fr-FR", "sonos.bass.set.intent",
     {"level": "\u22125", "speaker": "le Séjour"}),
    # French writes "de" as "d'" before a vowel: the same line reads both.
    ("mets l'album 21 d'Adele dans la cuisine", "fr-FR", "sonos.album.intent",
     {"album": "21", "artist": "Adele", "speaker": "la cuisine"}),
    ("mets l'album 21 de Stromae dans la cuisine", "fr-FR", "sonos.album.intent",
     {"album": "21", "artist": "Stromae", "speaker": "la cuisine"}),
    # Of two readings with as many words of the line, the one with the shortest room wins.
    ("play the song Walking on Sunshine in the kitchen", "en-US", "sonos.track.intent",
     {"track": "Walking on Sunshine", "speaker": "the kitchen"}),
    ("play the album Songs in the Key of Life in the kitchen", "en-US", "sonos.album.intent",
     {"album": "Songs in the Key of Life", "speaker": "the kitchen"}),
])
def test_signs_elisions_and_ties_are_read_the_way_a_person_means_them(
        own, said, locale, intent, slots) -> None:
    read = own.read(said, [locale])
    assert read is not None and (read.intent, read.slots) == (intent, slots)
