"""What the words in a slot mean: the one place where a value a person said is changed.

A line of the skill reads a sentence into slots (`lines.OwnLines`), each exactly as it was said.
Everything that happens to a value between there and the request is here, and nowhere else:

- `name`: a title, an artist or a service. Kept as said, capitals, accents and punctuation
  included; only the spaces around it, quotes around it and a comma after it go.
- `room`: a room. The same, without the article before it ("the Kitchen" is "Kitchen", "l'Entrée"
  is "Entrée") and without the word "Sonos" ("the kitchen Sonos" is "kitchen"; "Sonos" alone is
  no room).
- `level`: a volume, as a whole number from 0 to 100, from figures or from words.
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
            return text[at:at + len(wanted)]
    return wanted


def room(said: Any, lang: str | None, brand: Collection[str] = ()) -> str | None:
    """The room a slot names, or None when it names none.

    `brand` holds the word "Sonos" as the language writes it, folded: "Sonos" alone ("pause the
    music on Sonos") names the system and no room, so the home chooses.
    """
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
    return " ".join(kept) or None


def level(said: Any, lang: str | None) -> int:
    """The volume, 0 to 100, that `said` names, or raise `InvalidArgument`.

    Figures are read as written, with or without a percent sign. Words go through the language's
    number parser, and only a whole number counts: "a bit" or "half" is no level.
    """
    text = " ".join((said if isinstance(said, str) else "").translate(_FIGURES)
                    .replace("%", " ").split())
    if not text:
        raise InvalidArgument("no level")
    number: Any = None
    if text.isdecimal():
        number = int(text)
    elif extract_number is not None:
        try:
            number = extract_number(text, lang=lang)
        except Exception:  # noqa: BLE001 - a language the parser does not know names no level
            number = None
    if number is None or isinstance(number, bool) or not isinstance(number, (int, float)):
        raise InvalidArgument("not a number")
    if int(number) != number or not 0 <= int(number) <= 100:
        raise InvalidArgument("not a whole number from 0 to 100")
    return int(number)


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


__all__ = ["ARTICLES", "SERVICE_WORDS", "as_said", "language", "level", "name", "peel_service",
           "room"]
