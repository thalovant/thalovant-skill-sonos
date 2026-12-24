"""What the words in a slot mean: the one place where a value a person said is changed.

A line of the skill reads a sentence into slots (`lines.OwnLines`), each exactly as it was said.
Everything that happens to a value between there and the request is here, and nowhere else:

- `name`: a title, an artist or a service. Kept as said, capitals, accents and punctuation
  included; only the spaces around it, quotes around it and a comma after it go.
- `room`: a room. The same, without the article before it ("the Kitchen" is "Kitchen", "l'Entrée"
  is "Entrée") and without the word "Sonos" ("the kitchen Sonos" is "kitchen"; "Sonos" alone is
  no room).
  The music itself, or whatever plays it, said where a room goes ("mute the music player") names
  no room either (`NOT_ROOMS`): the home chooses.
- `level`: a volume, as a whole number from 0 to 100, from figures or from words.
- `whole`: any other whole number ("minus three" for the bass, "2" for a speech level).
- `minutes` and `seconds`: how long, from the number said before "minutes", "hours" or "seconds"
  ("an hour", "half an hour", "une demi-heure", "90").
- `peel_service`: "on Spotify" at the end of a title, or where a room goes, is the service.

Nothing here lowers a letter or removes an accent from what is sent: the home bridge compares
names its own way, and what the skill says back is what the bridge answered.
"""
from __future__ import annotations

import unicodedata
from collections.abc import Collection
from typing import Any

from thalovant_skillkit.text import fold_words

from thalovant_skill_sonos.verbs import InvalidArgument

try:  # ovos-workshop brings it; a runtime without it still reads a level said in figures
    from ovos_number_parser import extract_number
except ImportError:  # pragma: no cover - depends on the installed stack
    extract_number = None

#: The words a person puts before a room name, by language. Only the languages maintained by hand
#: here; in the others a room is sent as it was said.
ARTICLES: dict[str, tuple[str, ...]] = {
    "en": ("the", "my", "our"),
    "fr": ("le", "la", "les", "l", "mon", "ma", "mes", "notre", "nos", "du", "de", "des", "d"),
}
#: The words that stand before a service and also before a room, by language: after one of them,
#: only a name on the language's list of services (`intents/service.entity`) is a service.
SERVICE_WORDS: dict[str, tuple[str, ...]] = {
    "en": ("on", "via", "using", "with"),
    "fr": ("sur", "via", "avec"),
}

#: What people say where a room goes without naming one: the music, or what plays it. Compared
#: with the whole of what was said, article aside, so "the Music Room" is a room and "the music"
#: is not. Only the languages maintained by hand here; a closed list, measured (see AUDIT.md).
NOT_ROOMS: dict[str, tuple[str, ...]] = {
    "en": ("music", "music player", "player", "speaker", "speakers", "music speaker",
           "music speakers"),
    "fr": ("musique", "lecteur de musique", "lecteur", "enceinte", "enceintes",
           "enceinte de musique", "enceintes de musique"),
}
#: The words for what a seek moves in ("skip forward 30 seconds in this song"), by language.
#: The words that stand between one of those and the room it is in: "the music player in the
#: kitchen", « la musique de la cuisine ».
ROOM_WORDS: dict[str, tuple[str, ...]] = {"en": ("in", "on", "of"),
                                          "fr": ("dans", "sur", "de", "du", "des")}
MUSIC_WORDS: dict[str, tuple[str, ...]] = {
    "en": ("music", "song", "track"),
    "fr": ("musique", "chanson", "morceau", "titre"),
}
#: The words that count one ("a minute", "une heure") and a half ("half an hour", "une demi
#: heure"), and the ones that put a number below or above zero.
ONE: dict[str, tuple[str, ...]] = {"en": ("a", "an", "one"), "fr": ("un", "une")}
HALF: dict[str, tuple[str, ...]] = {"en": ("half", "half a", "half an"),
                                    "fr": ("demi", "un demi", "une demi")}
MINUS: dict[str, tuple[str, ...]] = {"en": ("minus", "negative"), "fr": ("moins",)}
PLUS: dict[str, tuple[str, ...]] = {"en": ("plus", "positive"), "fr": ("plus",)}

#: A length a line holds word for word, with no number in a slot, and its minutes. French
#: shortens « de » before « une »: « d'une heure » and « d'une demi-heure » are written out in the
#: lines, because « de une heure » is never said. Folded words; the longer wording first.
WORDED_MINUTES: dict[str, tuple[tuple[str, int], ...]] = {
    "fr": (("d une demi heure", 30), ("d une heure", 60)),
}

#: A minus written onto a figure, as a keyboard and as a typesetter write it.
_SIGNS = "-\u2212"
_QUOTES = "\"'\u2018\u2019\u201c\u201d\u00ab\u00bb"
_TRAILING = ",;:"
#: Full-width figures, as some keyboards and recognisers write them.
_FIGURES = {0xFF10 + figure: str(figure) for figure in range(10)}


def language(lang: str | None) -> str:
    """The language of a tag: "fr" for "fr-CA"."""
    return (lang or "").replace("_", "-").split("-")[0].lower()


def name(said: Any) -> str:
    """A title, an artist or a service as it was said, or "" when nothing was.

    One space between words; a quote on both sides and a comma, semicolon or colon at the end are
    not part of a name. Nothing else changes: "AC/DC", "Beyoncé", "99% Invisible" stay.
    """
    if not isinstance(said, str):
        return ""
    text = " ".join(unicodedata.normalize("NFC", said).split())
    while text and text[-1] in _TRAILING:
        text = text[:-1].rstrip()
    while len(text) >= 2 and text[0] in _QUOTES and text[-1] in _QUOTES:
        text = text[1:-1].strip()
    return text


def as_said(value: str, phrasings: list[str]) -> str:
    """`value` in the letters it was said in, when one of `phrasings` holds it.

    Some stages hand a slot over in lower case ("rumours" for "Rumours"). The sentence as it was
    said is still in the message, and the same letters in it, whatever their case, are the value.
    """
    wanted = " ".join(value.split())
    for said in phrasings:
        text = " ".join(said.split())
        if len(text.casefold()) != len(text):
            continue  # a letter that changes length when folded: the places would not line up
        at = text.casefold().find(wanted.casefold())
        if at >= 0 and len(wanted.casefold()) == len(wanted):
            # A stage drops the sign written onto a figure: "-5" comes as "5".
            signed = (wanted[:1].isdecimal() and at > 0 and text[at - 1] in _SIGNS
                      and (at == 1 or text[at - 2] == " "))
            return text[at - 1 if signed else at:at + len(wanted)]
    return wanted


def _without_article(said: Any, lang: str | None, brand: Collection[str]) -> str:
    """What was said where a room goes, without the article before it and the word "Sonos"."""
    words = name(said).split()
    articles = ARTICLES.get(language(lang), ())
    kept = [word for word in words if fold_words(word) not in brand]
    while kept:
        parts = fold_words(kept[0]).split()
        if not parts or all(part in articles for part in parts):
            kept.pop(0)  # "the", "my"
            continue
        head = len(parts[0])
        if parts[0] in articles and len(kept[0]) > head + 1 and kept[0][head] in "'\u2019":
            kept[0] = kept[0][head + 1:]  # an elided article written onto the name: "l'entrée"
            continue
        break
    return " ".join(kept)


def room(said: Any, lang: str | None, brand: Collection[str] = ()) -> str | None:
    """The room a slot names, or None when it names none.

    `brand` holds the word "Sonos" as the language writes it, folded: "Sonos" alone ("pause the
    music on Sonos") names the system and no room, so the home chooses. So does the music itself,
    or what plays it (`NOT_ROOMS`); said before a room ("the music player in the kitchen"), it is
    left out and the room is kept.
    """
    tongue = language(lang)
    kept = _without_article(said, lang, brand)
    words = kept.split()
    for phrase in sorted(NOT_ROOMS.get(tongue, ()), key=len, reverse=True):
        size = len(phrase.split())
        if (len(words) > size + 1 and fold_words(" ".join(words[:size])) == phrase
                and fold_words(words[size]) in ROOM_WORDS.get(tongue, ())):
            # "the music player in the kitchen": the room is what follows
            kept = _without_article(" ".join(words[size + 1:]), lang, brand)
            break
    if fold_words(kept) in NOT_ROOMS.get(tongue, ()):
        return None  # "the music player": no room is named
    return kept or None


def names_the_music(said: Any, lang: str | None, brand: Collection[str] = ()) -> bool:
    """Whether what was said where a room goes is the music or what plays it (`NOT_ROOMS`).

    "Mute the music player" names no room, and it does not ask for the volume of the device
    that heard it either.
    """
    kept = _without_article(said, lang, brand)
    return bool(kept) and fold_words(kept) in NOT_ROOMS.get(language(lang), ())


def mentions_music(said: Any, lang: str | None) -> bool:
    """Whether a sentence holds a word for the music (`MUSIC_WORDS`)."""
    words = set(fold_words(said if isinstance(said, str) else "").split())
    return any(word in words for word in MUSIC_WORDS.get(language(lang), ()))


def _number(text: str, lang: str | None) -> int | float | None:
    """The number `text` says, in figures or in words, or None."""
    if text.isdecimal():
        return int(text)
    if extract_number is None:
        return None
    try:
        number = extract_number(text, lang=lang)
    except Exception:  # noqa: BLE001 - a language the parser does not know names no number
        return None
    if isinstance(number, bool) or not isinstance(number, (int, float)):
        return None
    return number


def _plain(said: Any) -> str:
    """What was said with its figures as ASCII and one space between words."""
    return " ".join((said if isinstance(said, str) else "").translate(_FIGURES).split())


def level(said: Any, lang: str | None) -> int:
    """The volume, 0 to 100, that `said` names, or raise `InvalidArgument`.

    Figures are read as written, with or without a percent sign. Words go through the language's
    number parser, and only a whole number counts: "a bit" or "half" is no level.
    """
    text = " ".join(_plain(said).replace("%", " ").split())
    if not text:
        raise InvalidArgument("no level")
    number = _number(text, lang)
    if number is None:
        raise InvalidArgument("not a number")
    if int(number) != number or not 0 <= int(number) <= 100:
        raise InvalidArgument("not a whole number from 0 to 100")
    return int(number)


def whole(said: Any, lang: str | None, low: int, high: int) -> int:
    """The whole number from `low` to `high` that `said` names, or raise `InvalidArgument`.

    A number below zero is said with a sign or a word: "-3", "minus three", "moins 3". "Plus 3"
    is 3.
    """
    text = _plain(said).replace("\u2212", "-")
    sign = 1
    if text and text[0] in "+-":
        sign, text = (-1 if text[0] == "-" else 1), text[1:].strip()
    else:
        first, _, rest = text.partition(" ")
        tongue = language(lang)
        if rest and fold_words(first) in MINUS.get(tongue, ()):
            sign, text = -1, rest
        elif rest and fold_words(first) in PLUS.get(tongue, ()):
            text = rest
    if not text:
        raise InvalidArgument("no number")
    number = _number(text, lang)
    if number is None or int(number) != number:
        raise InvalidArgument("not a whole number")
    value = sign * int(number)
    if not low <= value <= high:
        raise InvalidArgument(f"not a whole number from {low} to {high}")
    return value


def _count(said: Any, lang: str | None) -> float | None:
    """How many of a unit were said before it: "5", "five", "a", "half an"; None for nothing."""
    text = _plain(said)
    if not text:
        return None
    tongue, folded = language(lang), fold_words(text)
    if folded in HALF.get(tongue, ()):
        return 0.5
    if folded in ONE.get(tongue, ()):
        return 1
    number = _number(text, lang)
    if number is None or number < 0:
        raise InvalidArgument("not a number")
    return float(number)


def minutes(said: Any, hours: Any, lang: str | None) -> int:
    """How many whole minutes were asked for, from what was said before "minutes" (`said`) or
    before "hours" (`hours`), or raise `InvalidArgument`. "An hour" is 60, "half an hour" 30."""
    total = _count(said, lang)
    if total is None:
        in_hours = _count(hours, lang)
        total = None if in_hours is None else in_hours * 60
    if total is None or int(total) != total:
        raise InvalidArgument("not a whole number of minutes")
    return int(total)


def worded_minutes(sentence: Any, lang: str | None) -> int | None:
    """The minutes of a length `sentence` says in whole words (`WORDED_MINUTES`), or None."""
    folded = f" {fold_words(sentence)} " if isinstance(sentence, str) else ""
    return next((length for words, length in WORDED_MINUTES.get(language(lang), ())
                 if f" {words} " in folded), None)


def seconds(said: Any, in_minutes: Any, lang: str | None) -> int | None:
    """How many whole seconds were asked for, from what was said before "seconds" (`said`) or
    before "minutes" (`in_minutes`); None when the sentence gave no length."""
    amount = _count(said, lang)
    if amount is None:
        amount = _count(in_minutes, lang)
        amount = None if amount is None else amount * 60
    if amount is None:
        return None
    if int(amount) != amount:
        raise InvalidArgument("not a whole number of seconds")
    return int(amount)


def peel_service(slots: dict[str, str], lang: str | None, services: Collection[str],
                 holders: tuple[str, ...]) -> dict[str, str]:
    """`slots` with a service said after "on" or "sur" read as the service.

    "Joue l'album Été 67 de Georges Brassens sur Spotify dans le séjour" is read by the lines as
    the artist "Georges Brassens sur Spotify", and "play the album Rumours on Spotify" as the room
    "Spotify": the word before a service is also the word before a room. `services` is the
    language's list of services, folded; only a name on it is taken for one. `holders` are the
    slots whose value may end with the service, last said first.
    """
    if slots.get("service") or not services:
        return slots
    out = dict(slots)
    speaker = out.get("speaker")
    if speaker and fold_words(room(speaker, lang) or "") in services:
        out["service"] = room(speaker, lang) or ""
        del out["speaker"]
        return out
    words = SERVICE_WORDS.get(language(lang), ())
    for holder in holders:
        said = out.get(holder, "").split()
        for cut in range(1, len(said) - 1):
            if (fold_words(said[cut]) in words
                    and fold_words(" ".join(said[cut + 1:])) in services):
                out[holder] = " ".join(said[:cut])
                out["service"] = " ".join(said[cut + 1:])
                return out
        if said:
            break  # only the slot said last can hold the service
    return out


__all__ = ["ARTICLES", "HALF", "MINUS", "MUSIC_WORDS", "NOT_ROOMS", "ONE", "PLUS", "ROOM_WORDS",
           "SERVICE_WORDS", "WORDED_MINUTES", "as_said", "language", "level", "mentions_music",
           "minutes", "name", "names_the_music", "peel_service", "room", "seconds", "whole",
           "worded_minutes"]
