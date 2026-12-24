"""Read a sentence back against this skill's own intent lines, to get its slots as they were said.

Two things on a hub make an intent's own `message.data` not enough. A classifier pipeline names
the intent and extracts nothing, so "play the album Rumours in the kitchen" arrives without its
album and without its room. And a classifier can pick a neighbouring intent (the album one for a
playlist sentence). The lines the skill publishes settle both: a sentence that is one of them from
end to end names its intent and its slots for certain.

The words are compared folded (case, accents and punctuation aside), and each slot's value is read
back from what was said, so "Beyoncé", "AC/DC" and "Guns N' Roses" keep their letters. Matching is
a table over (part of the line, word of the sentence), so a long sentence costs no more than a
short one squared; a sentence of more than `MAX_WORDS` words is not read at all.

Some sentences are published word for word by another skill of the same hub ("next song"), and
one sentence has one owner there, so this skill does not publish them. When that owner hands such
a sentence back and the pipeline gives it to this skill, it still has to be read: those lines are
kept beside the locale tree, in `handed_back/<locale>/<intent name>.lines`, and are read here
like the published ones. They are never registered as intents.

Of several lines that fit, the one that spells out most of the sentence wins: "play song {track} by
{artist} on {speaker}" over "play song {track} on {speaker}". A slot before another takes as many
words as it can, and of two lines that spell out as much the one with the shortest last slot wins,
so the room is what follows the LAST "in" or "on", and the artist what follows the last "by".

Some sentences the words do not settle. "Play the song Stand by Me in the kitchen" is the song
"Stand" by "Me" for the line with an artist, and the song "Stand by Me" for the line without one.
The first is returned, with the second as `plainer`: the skill asks the home for the first and,
when the home has nothing by that name, for the second.
"""
from __future__ import annotations

import unicodedata
from pathlib import Path
from typing import NamedTuple

from ovos_spec_tools import expand
from thalovant_skillkit.text import fold_words

#: A sentence longer than this is no line of ours.
MAX_WORDS = 60
#: How many languages' lines are kept compiled at most (the tag comes from the client).
_MOST_LANGS = 64

#: Categories that belong to the word they are written in: marks and joiners.
_INSIDE_WORD = frozenset({"Mn", "Mc", "Me", "Cf"})
#: A word of a line and the letters it shrinks to before a vowel: "de Stromae", "d'Adele".
_ELIDED = {"de": "d", "le": "l", "la": "l", "que": "qu"}
#: Signs written onto the first or the last word of a name, which belong to it: "#1 Crush",
#: "Hey Ya!", "99%". Quotes and apostrophes are not among them: they stand around a name.
_BEFORE = frozenset("#$@(+-\u2212\u00bf\u00a1")
_AFTER = frozenset("!?%$)+*#.")
#: The signs that end a sentence, not a name, when nothing is said after them.
_FINAL = frozenset(".?!")


class Read(NamedTuple):
    """A sentence read as one of the skill's lines.

    `plainer` is the same sentence read by a line of the same intent with fewer slots, when one
    fits: "play the song Stand by Me in the kitchen" is the song "Stand" by "Me", and also, more
    plainly, the song "Stand by Me". Which one was meant is not in the words.
    """

    intent: str
    slots: dict[str, str]
    plainer: dict[str, str] | None = None


class _Word(NamedTuple):
    """One folded word of a sentence, and where its letters stand in what was said."""

    folded: str
    start: int
    end: int


def _words(said: str) -> tuple[str, list[_Word]]:
    """`said` composed (NFC), and its words: each folded, with its place in that text."""
    text = unicodedata.normalize("NFC", said)
    words: list[_Word] = []
    start: int | None = None
    for index, char in enumerate(text + " "):
        inside = char.isalnum() or (start is not None
                                    and unicodedata.category(char) in _INSIDE_WORD)
        if inside:
            start = index if start is None else start
            continue
        if start is not None:
            # One written word can fold to several ("l'album" is cut at its apostrophe before
            # this point; a joiner inside a word may still split it): each keeps the whole span.
            words.extend(_Word(part, start, index) for part in fold_words(text[start:index]).split())
            start = None
    return text, words


def _parts(sentence: str) -> list[tuple[str, str]] | None:
    """One expanded line as ("word", folded word) and ("slot", name) parts, or None when the line
    is nothing but slots (it would read any sentence at all)."""
    parts: list[tuple[str, str]] = []
    rest = sentence
    while rest:
        opening = rest.find("{")
        closing = rest.find("}", opening + 1) if opening >= 0 else -1
        literal = rest if closing < 0 else rest[:opening]
        parts.extend(("word", word) for word in fold_words(literal).split())
        if closing < 0:
            break
        parts.append(("slot", rest[opening + 1:closing].strip()))
        rest = rest[closing + 1:]
    return parts if any(kind == "word" for kind, _ in parts) else None


def _fit(parts: list[tuple[str, str]], words: list[_Word]) -> dict[str, tuple[int, int]] | None:
    """Which words each slot of `parts` takes when the line says exactly `words`, or None.

    A slot takes at least one word and as many as it can. States that cannot be completed are
    remembered, so the work is bounded by parts x words x words.
    """
    dead: set[tuple[int, int]] = set()
    spans: dict[str, tuple[int, int]] = {}

    def fits(part: int, word: int) -> bool:
        """Whether parts[part:] say exactly words[word:]; fills `spans` on the way."""
        if part == len(parts):
            return word == len(words)
        if (part, word) in dead or word >= len(words):
            return False
        kind, value = parts[part]
        if kind == "word":
            said = words[word].folded
            if (said == value or said == _ELIDED.get(value)) and fits(part + 1, word + 1):
                return True
        else:
            for end in range(len(words), word, -1):
                if fits(part + 1, end):
                    spans[value] = (word, end)
                    return True
        dead.add((part, word))
        return False

    return spans if fits(0, 0) else None


def _rank(spelled: int, spans: dict[str, tuple[int, int]]) -> tuple[int, int]:
    """How well a line reads a sentence, greater being better.

    The line that spells out most of the sentence comes first. Of two that spell out as much
    ("... {track} on {speaker}" and "... {track} in {speaker}" for "Walking on Sunshine in the
    kitchen"), the one whose last slot is shortest: a room is what follows the LAST "in" or "on".
    """
    last = max(spans.values(), key=lambda span: span[1], default=(0, 0))
    return spelled, -(last[1] - last[0])


def _as_said(text: str, words: list[_Word], first: int, last: int) -> str:
    """What was said from word `first` up to word `last`, with the signs written onto its ends."""
    start, end = words[first].start, words[last - 1].end
    floor = words[first - 1].end if first else 0
    while start > floor and text[start - 1] in _BEFORE:
        start -= 1
    final = last == len(words)
    ceiling = len(text) if final else words[last].start
    while end < ceiling and text[end] in _AFTER and not (final and text[end] in _FINAL):
        end += 1
    return text[start:end]


class OwnLines:
    """The intent lines under one skill's `locale/` tree, compiled per language on first use.

    `also` is a second tree of the same shape, `<locale>/<intent name>.lines`, for sentences the
    skill reads but does not publish as intents (see `handed_back/README.md`).
    """

    def __init__(self, locale_dir: Path | str, also: Path | str | None = None) -> None:
        """Remember where the lines are; nothing is read before the first sentence."""
        self.root = Path(locale_dir)
        self.also = Path(also) if also is not None else None
        self._compiled: dict[str, list[tuple[str, int, list[tuple[str, str]]]]] = {}

    def _lines(self, locale: str) -> list[tuple[str, int, list[tuple[str, str]]]]:
        """(intent file, how many words the line spells out, its parts) for every usable line of
        `locale`, a directory name under the tree."""
        cached = self._compiled.get(locale)
        if cached is not None:
            return cached
        compiled: list[tuple[str, int, list[tuple[str, str]]]] = []
        files = [(path, path.name) for path in sorted((self.root / locale).rglob("*.intent"))]
        if self.also is not None:
            files += [(path, f"{path.stem}.intent")
                      for path in sorted((self.also / locale).glob("*.lines"))]
        for path, intent in files:
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                try:
                    sentences = expand(line)
                except Exception:  # noqa: BLE001 - a line OVOS would skip is skipped here too
                    continue
                for sentence in sentences:
                    parts = _parts(sentence)
                    if parts is not None:
                        spelled = sum(len(value) for kind, value in parts if kind == "word")
                        compiled.append((intent, spelled, parts))
        if len(self._compiled) >= _MOST_LANGS:
            self._compiled.clear()
        self._compiled[locale] = compiled
        return compiled

    def read(self, said: str, locales: tuple[str, ...] | list[str]) -> Read | None:
        """`said` as one of the lines of `locales` (directory names, best first), or None.

        Only the first locale that has lines at all is read: a French sentence is never read
        against English lines.
        """
        if not isinstance(said, str) or not said.strip():
            return None
        text, words = _words(said)
        if not words or len(words) > MAX_WORDS:
            return None
        for locale in locales:
            lines = self._lines(locale)
            if not lines:
                continue
            best: tuple[tuple[int, int], str, dict[str, tuple[int, int]]] | None = None
            for intent, spelled, parts in lines:
                if best is not None and spelled < best[0][0]:
                    continue
                spans = _fit(parts, words)
                if spans is not None and (best is None or _rank(spelled, spans) > best[0]):
                    best = (_rank(spelled, spans), intent, spans)
            if best is None:
                return None
            _, intent, spans = best

            def values(found: dict[str, tuple[int, int]]) -> dict[str, str]:
                """Each slot as it was said."""
                return {name: _as_said(text, words, first, last)
                        for name, (first, last) in found.items()}

            plainer: tuple[tuple[int, int], dict[str, tuple[int, int]]] | None = None
            for other, spelled, parts in lines:
                names = {value for kind, value in parts if kind == "slot"}
                if other != intent or not names < spans.keys():
                    continue
                if plainer is not None and spelled < plainer[0][0]:
                    continue
                fewer = _fit(parts, words)
                if fewer is not None and (plainer is None or _rank(spelled, fewer) > plainer[0]):
                    plainer = (_rank(spelled, fewer), fewer)
            return Read(intent, values(spans), values(plainer[1]) if plainer else None)
        return None


__all__ = ["MAX_WORDS", "OwnLines", "Read"]
