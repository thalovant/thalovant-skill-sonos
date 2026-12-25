"""Sentences with known answers, to measure how the skill reads what people say.

Two sets, in English and in French:

- `generated(lang)`: every sentence each published intent line stands for (every choice, every
  optional part), with a concrete room, title, artist, service and level in its slots. The values
  rotate through pools that hold accents, apostrophes, digits, capitals and several words.
- `HARD`: sentences written by hand for what a template cannot show: a title with "by", "de" or
  "on" in it, a level glued to its percent sign, a service after the word a room also follows.

Each case names the intent file and every slot value as the person said it. `Bench` sends a case
through a running OVOS core and returns what the pipeline matched and what the skill sent to the
home router; `score` compares the two. `python test/parsing.py` prints the table.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import thalovant_skill_sonos

LOCALE = Path(thalovant_skill_sonos.__file__).parent / "locale"
SKILL_ID = "thalovant-skill-sonos.thalovant"
LANGS = ("en-US", "fr-FR")

#: The stages a Thalovant hub runs between the utterance and a skill, in the hub's order. The
#: crisis-referral and persona stages of a hub are left out: they are not intent matchers of
#: skills, and they are not on PyPI.
HUB = ["ovos-stop-pipeline-plugin-high", "ovos-converse-pipeline-plugin",
       "ovos-padatious-pipeline-plugin-high", "ovos-adapt-pipeline-plugin-high",
       "ovos-m2v-prototype-pipeline-high", "ovos-m2v-prototype-pipeline-medium",
       "ovos-fallback-pipeline-plugin-low"]
PADATIOUS = ["ovos-padatious-pipeline-plugin-high"]
PROTOTYPE = ["ovos-m2v-prototype-pipeline-high", "ovos-m2v-prototype-pipeline-medium"]
STAGES = {"hub order": HUB, "Padatious alone": PADATIOUS, "prototype alone": PROTOTYPE}

#: The sentence encoder of the hubs' prototype stage: a public model, at the revision they run.
ENCODER = ("thalovant/thalovant-m2v-intents", "b556241a0f5bc574bbe852c6140d9dda1b0a4482", "encoder")
#: How a hub configures that stage.
PROTOTYPE_CONFIG = {"conf_medium": 0.8, "preload_model": True, "prototype_k": 128,
                    "prototype_strategy": "farthest_point"}

#: The slot of each play intent that holds what to play.
TITLE = {"sonos.album.intent": "album", "sonos.track.intent": "track",
         "sonos.playlist.intent": "playlist", "sonos.station.intent": "station",
         "sonos.podcast.intent": "podcast", "sonos.artist.intent": "artist"}

# A room is written the way the word before it asks: "in the Kitchen", "du Séjour". Each entry is
# (as said, the name the skill must send).
_EN_ROOMS = [("the Kitchen", "Kitchen"), ("the Living Room", "Living Room"),
             ("Zoé's Office", "Zoé's Office"), ("the Séjour", "Séjour"), ("Bedroom 2", "Bedroom 2"),
             ("my Den", "Den")]
_EN_BARE = [("Kitchen", "Kitchen"), ("Living Room", "Living Room"), ("Séjour", "Séjour"),
            ("Bedroom 2", "Bedroom 2")]
_FR_ROOMS = [("la Cuisine", "Cuisine"), ("le Séjour", "Séjour"),
             ("le Bureau de Zoé", "Bureau de Zoé"), ("l'Entrée", "Entrée"),
             ("la Chambre d'amis", "Chambre d'amis"), ("mon Salon", "Salon")]
_FR_MASCULINE = [("Séjour", "Séjour"), ("Bureau de Zoé", "Bureau de Zoé"), ("Salon", "Salon")]
_FR_FEMININE = [("la Cuisine", "Cuisine"), ("l'Entrée", "Entrée"),
                ("la Chambre d'amis", "Chambre d'amis")]

POOLS: dict[str, dict[str, list]] = {
    "en-US": {
        "service": ["Spotify", "TuneIn", "Music Library", "Apple Music", "Community Radio Plus"],
        "album": ["Rumours", "Été 67", "21", "What's Going On", "OK Computer", "Les Marquises"],
        "track": ["Formidable", "Don't Stop Me Now", "99 Luftballons", "L'Été indien", "Imagine",
                  "Hey Ya!"],
        "artist": ["Fleetwood Mac", "Beyoncé", "AC/DC", "Guns N' Roses", "Zoé Bérubé", "Blink-182"],
        "playlist": ["Discover Weekly", "Été 2024", "Chill Mix", "Zoé's Favourites"],
        "station": ["FIP", "BBC Radio 6 Music", "France Inter", "Radio Paradise", "KEXP 90.3"],
        "podcast": ["Hidden Brain", "99% Invisible", "Transfert", "Radiolab"],
        "volume": [("30", 30), ("thirty", 30), ("45", 45), ("seventy five", 75), ("100", 100),
                   ("twelve", 12), ("5", 5)],
        # A word the speaker information sentences leave open; the request does not hold it.
        "detailed": ["detailed", "more", "all the"],
        "query": ["Formidable", "Don't Stop Me Now", "99 Luftballons", "L'Été indien", "Papaoutai"],
        # Good for a sleep timer (1 to 1439 minutes) and for a jump in a track (an hour at most).
        "minutes": [("30", 30), ("thirty", 30), ("45", 45), ("twenty", 20), ("5", 5)],
        "hours": [("2", 2), ("two", 2), ("3", 3), ("one", 1)],
        "seconds": [("30", 30), ("forty five", 45), ("10", 10), ("15", 15)],
        # Good for a speech level (0 to 4) and for bass or treble (-10 to 10).
        "level": [("2", 2), ("three", 3), ("4", 4), ("1", 1)],
    },
    "fr-FR": {
        "service": ["Spotify", "TuneIn", "Deezer", "Apple Music", "Radio Communautaire Plus"],
        "album": ["Racine carrée", "Été 67", "21", "Les Marquises", "Mini World", "L'Été indien"],
        "track": ["Formidable", "La Bohème", "L'Été indien", "Ne me quitte pas", "99 Luftballons",
                  "Dernière danse"],
        "artist": ["Stromae", "Jacques Brel", "Zoé Bérubé", "Les Rita Mitsouko", "AC/DC",
                   "Françoise Hardy"],
        "playlist": ["Découvertes de la semaine", "Été 2024", "Soirée tranquille", "Les préférées de Zoé"],
        "station": ["FIP", "France Inter", "Radio Nova", "ICI Musique", "RFM 103.9"],
        "podcast": ["Transfert", "Affaires sensibles", "2 heures de perdues", "L'Heure du monde"],
        "volume": [("30", 30), ("trente", 30), ("45", 45), ("soixante-quinze", 75), ("100", 100),
                   ("douze", 12), ("5", 5)],
        "detailed": ["détaillées", "complètes"],
        "query": ["Formidable", "La Bohème", "99 Luftballons", "L'Été indien", "Papaoutai"],
        "minutes": [("30", 30), ("trente", 30), ("45", 45), ("vingt", 20), ("5", 5)],
        "hours": [("2", 2), ("deux", 2), ("3", 3), ("une", 1)],
        "seconds": [("30", 30), ("quarante-cinq", 45), ("10", 10), ("15", 15)],
        "level": [("2", 2), ("trois", 3), ("4", 4), ("1", 1)],
    },
}

_SLOT = re.compile(r"\{(\w+)\}")


@dataclass(frozen=True)
class Case:
    """One sentence and what it asks for: the intent file and each value as it was said."""

    lang: str
    intent: str
    said: str
    room: str | None = None
    other: str | None = None
    title: str | None = None
    artist: str | None = None
    service: str | None = None
    level: int | None = None
    #: Any other whole number of the request: the minutes of a sleep timer, the seconds of a
    #: jump, a bass or treble setting, a speech level.
    number: int | None = None
    #: Where the sentence comes from: "sonos.album.intent:3", or "hard".
    origin: str = "hard"
    #: For a sentence two ways of reading fit: what the first request holds instead of the values
    #: above, which are then the ones of the second request, sent when the home finds nothing.
    first: dict[str, Any] | None = None

    def wanted(self) -> dict[str, Any]:
        """The values the request must hold."""
        return {"room": self.room, "other": self.other, "title": self.title,
                "artist": self.artist, "service": self.service, "level": self.level,
                "number": self.number}


@dataclass
class Got:
    """What came of one sentence."""

    #: The stage that matched ("ovos-padatious-pipeline-plugin"), or None when none did.
    stage: str | None = None
    #: The intent file and the slots as the stage gave them to the skill.
    raw_intent: str | None = None
    raw_slots: dict[str, str] = field(default_factory=dict)
    #: The intent file the skill settled on.
    intent: str | None = None
    #: Every request the skill sent, as {"verb", "args"}.
    requests: list[dict] = field(default_factory=list)
    spoken: list[str] = field(default_factory=list)

    def values(self, index: int = 0) -> dict[str, Any] | None:
        """The room, title, artist, service, level and number of one request, or None without it."""
        if len(self.requests) <= index:
            return None
        request = self.requests[index]
        verb, args = request["verb"], request["args"]
        media = args.get("media") or {}
        absolute = args.get("mode") == "absolute"
        number = {"sleep_timer": args.get("minutes"), "seek": args.get("seconds"),
                  "tone": args.get("value") if absolute else None,
                  "home_theater": args.get("level")}.get(verb)
        return {"room": (args.get("target") or {}).get("name"),
                "other": (args.get("other") or args.get("from") or {}).get("name"),
                "title": media.get("query"), "artist": media.get("artist"),
                "service": media.get("provider"),
                "level": args.get("value") if verb == "volume" and absolute else None,
                "number": number}


def _lines(path: Path) -> Iterator[tuple[int, str]]:
    """The numbered lines of an intent file that say something."""
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if line and not line.startswith("#"):
            yield number, line


def _rooms(lang: str, before: str, after: str) -> list[tuple[str, str]]:
    """The ways to say a room between the word `before` and the word `after`."""
    if lang == "en-US":
        return _EN_BARE if before == "the" or after == "speaker" else _EN_ROOMS
    if before in ("du", "au", "l'enceinte"):
        return _FR_MASCULINE
    if before in ("de", "à"):
        return _FR_FEMININE
    return _FR_ROOMS


def generated(lang: str) -> list[Case]:
    """One case for every sentence the published intent lines of `lang` stand for."""
    return _filled(lang, [(path, path.name)
                          for path in sorted((LOCALE / lang / "intents").glob("*.intent"))])


def handed_back(lang: str) -> list[Case]:
    """One case for every sentence of `lang` the skill reads without publishing it.

    Another skill of a hub publishes these word for word. They reach this skill when that skill
    hands them back, and then no template of this skill says them.
    """
    return _filled(lang, [(path, f"{path.stem}.intent")
                          for path in sorted((LOCALE.parent / "handed_back" / lang).glob("*.lines"))])


#: A length a line says in words, with no slot: the minutes it stands for. The longer first.
WORDED: dict[str, tuple[tuple[str, int], ...]] = {
    "fr-FR": (("d'une demi-heure", 30), ("d'une heure", 60)),
}


def _number(intent: str, values: dict[str, Any], said: str = "", lang: str = "") -> int | None:
    """The whole number the request of a filled sentence must hold, besides a volume."""
    if intent == "sonos.sleep.cancel.intent":
        return 0  # cancelling is a timer of no minutes
    if intent.startswith("sonos.sleep."):
        if "minutes" not in values and "hours" not in values:
            return next((minutes for words, minutes in WORDED.get(lang, ()) if words in said), None)
        return values["minutes"] if "minutes" in values else values.get("hours", 0) * 60 or None
    if intent.startswith("sonos.seek."):
        return values["seconds"] if "seconds" in values else values.get("minutes", 0) * 60 or None
    return values.get("level")


def _title(intent: str, values: dict[str, Any]) -> str | None:
    """What a filled play or queue sentence asks for."""
    if intent.startswith("sonos.queue."):
        return next((values[slot] for slot in ("query", "track", "album", "playlist") if slot in values),
                    None)
    return values.get(TITLE[intent]) if intent in TITLE else None


def _filled(lang: str, files: list[tuple[Path, str]]) -> list[Case]:
    """One case for every sentence the lines of `files` stand for, slots filled from the pools."""
    from ovos_spec_tools import expand

    pools = POOLS[lang]
    turn: Counter[str] = Counter()
    cases: list[Case] = []
    for path, intent in files:
        for number, line in _lines(path):
            for sentence in expand(line):
                sentence = " ".join(sentence.split())
                values: dict[str, Any] = {}

                def fill(found: re.Match, sentence: str = sentence, values: dict = values) -> str:
                    """One slot of the sentence, with the next value of its pool."""
                    name = found.group(1)
                    if name in ("speaker", "group_speaker"):
                        before = (sentence[:found.start()].split() or [""])[-1]
                        after = (sentence[found.end():].split() or [""])[0]
                        pool = _rooms(lang, before, after)
                        key = f"room-{len(pool)}"
                    else:
                        pool, key = pools[name], name
                    choice = pool[turn[key] % len(pool)]
                    turn[key] += 1
                    said, meant = choice if isinstance(choice, tuple) else (choice, choice)
                    values[name] = meant
                    return said

                said = _SLOT.sub(fill, sentence)
                title = TITLE.get(intent)
                cases.append(Case(
                    lang, intent, said, room=values.get("speaker"),
                    other=values.get("group_speaker"),
                    title=_title(intent, values),
                    artist=values.get("artist") if title not in (None, "artist") else None,
                    service=values.get("service"), level=values.get("volume"),
                    number=_number(intent, values, said, lang), origin=f"{path.name}:{number}"))
    return cases


def _hard(lang: str, intent: str, said: str, **values: Any) -> Case:
    """One hand-written case."""
    return Case(lang, f"sonos.{intent}.intent", said, **values)


#: What a template cannot show. `first` marks a sentence the words do not settle: the first request
#: holds the reading with an artist or a room, the second, sent when the home finds nothing by
#: that name, holds the values of the case.
HARD: list[Case] = [
    # -- English: casing, apostrophes, digits, punctuation inside a name
    _hard("en-US", "track", "Play the song Don't Stop Me Now by Queen in Zoé's Office",
          title="Don't Stop Me Now", artist="Queen", room="Zoé's Office"),
    _hard("en-US", "track", "play the song 99 Luftballons by Nena from Apple Music in the kitchen",
          title="99 Luftballons", artist="Nena", service="Apple Music", room="kitchen"),
    _hard("en-US", "track", "PLAY THE SONG THUNDERSTRUCK BY AC/DC IN THE KITCHEN",
          title="THUNDERSTRUCK", artist="AC/DC", room="KITCHEN"),
    _hard("en-US", "album", "play the album What's Going On by Marvin Gaye in the living room",
          title="What's Going On", artist="Marvin Gaye", room="living room"),
    _hard("en-US", "album", "play the album 21 by Adele from Spotify on the Sonos",
          title="21", artist="Adele", service="Spotify"),
    _hard("en-US", "artist", "play music by Guns N' Roses in Bedroom 2", title="Guns N' Roses",
          room="Bedroom 2"),
    _hard("en-US", "station", "play the station BBC Radio 6 Music from TuneIn in the kitchen",
          title="BBC Radio 6 Music", service="TuneIn", room="kitchen"),
    _hard("en-US", "station", "play the radio KEXP 90.3 in the kitchen", title="KEXP 90.3",
          room="kitchen"),
    _hard("en-US", "track", "play the song Imagine from Community Radio Plus in the office",
          title="Imagine", service="Community Radio Plus", room="office"),
    _hard("en-US", "track", "play song imagine by john lennon from Spotify in office",
          title="imagine", artist="john lennon", service="Spotify", room="office"),
    # -- English: a title that holds the word before an artist or a room
    _hard("en-US", "track", "play the song Stand by Me by Ben E. King in the kitchen",
          title="Stand by Me", artist="Ben E. King", room="kitchen"),
    _hard("en-US", "track", "play the song Walking on Sunshine in the kitchen",
          title="Walking on Sunshine", room="kitchen"),
    _hard("en-US", "track", "play the song Smoke on the Water by Deep Purple on the Sonos",
          title="Smoke on the Water", artist="Deep Purple"),
    _hard("en-US", "track", "play the song Killing in the Name by Rage Against the Machine in the den",
          title="Killing in the Name", artist="Rage Against the Machine", room="den"),
    _hard("en-US", "album", "play the album Songs in the Key of Life in the kitchen",
          title="Songs in the Key of Life", room="kitchen"),
    _hard("en-US", "track", "play the song Stand by Me in the kitchen", title="Stand by Me",
          room="kitchen", first={"title": "Stand", "artist": "Me"}),
    _hard("en-US", "track", "play the song Message in a Bottle on the Sonos",
          title="Message in a Bottle"),
    # "the" before a title is the sentence's own article wherever a line allows one there.
    _hard("en-US", "podcast", "play The Daily podcast in the kitchen", title="Daily", room="kitchen"),
    # -- English: levels
    _hard("en-US", "volume.set", "set the volume to 30% in the kitchen", level=30, room="kitchen"),
    _hard("en-US", "volume.set", "set the volume to 30 percent in the kitchen", level=30,
          room="kitchen"),
    _hard("en-US", "volume.set", "set the volume to thirty in the kitchen", level=30, room="kitchen"),
    _hard("en-US", "volume.set", "set the volume to seventy five percent in Zoé's Office", level=75,
          room="Zoé's Office"),
    _hard("en-US", "volume.set", "change the volume in the kitchen to 15", level=15, room="kitchen"),
    _hard("en-US", "volume.set", "set the Sonos volume to 100", level=100),
    _hard("en-US", "volume.set", "set the volume to 0 on the Sonos", level=0),
    # -- English: rooms
    _hard("en-US", "group", "group the Kitchen with Zoé's Office", room="Kitchen",
          other="Zoé's Office"),
    _hard("en-US", "group", "add the Living Room to the Kitchen", room="Kitchen",
          other="Living Room"),
    _hard("en-US", "pause.music", "pause the music in the Séjour", room="Séjour"),
    _hard("en-US", "pause.music", "Pause the Sonos"),
    _hard("en-US", "what.is.playing", "What is playing in the Bureau de Zoé", room="Bureau de Zoé"),
    # -- French
    _hard("fr-FR", "track", "Joue la chanson Formidable de Stromae dans le Séjour",
          title="Formidable", artist="Stromae", room="Séjour"),
    _hard("fr-FR", "track", "joue la chanson L'Été indien de Joe Dassin dans le Bureau de Zoé",
          title="L'Été indien", artist="Joe Dassin", room="Bureau de Zoé"),
    _hard("fr-FR", "track", "joue la chanson Ne me quitte pas par Jacques Brel dans la cuisine",
          title="Ne me quitte pas", artist="Jacques Brel", room="cuisine"),
    _hard("fr-FR", "track", "METS LA CHANSON THUNDERSTRUCK DE AC/DC DANS LA CUISINE",
          title="THUNDERSTRUCK", artist="AC/DC", room="CUISINE"),
    _hard("fr-FR", "album", "Joue l'album Été 67 de Georges Brassens depuis Spotify dans le Bureau de Zoé",
          title="Été 67", artist="Georges Brassens", service="Spotify", room="Bureau de Zoé"),
    _hard("fr-FR", "album", "joue l'album Été 67 de Georges Brassens sur Spotify dans le Bureau de Zoé",
          title="Été 67", artist="Georges Brassens", service="Spotify", room="Bureau de Zoé"),
    _hard("fr-FR", "album", "mets l'album 21 d'Adele sur Deezer dans la cuisine", title="21",
          artist="Adele", service="Deezer", room="cuisine"),
    _hard("fr-FR", "album", "joue l'album Racine carrée sur Spotify", title="Racine carrée",
          service="Spotify"),
    _hard("fr-FR", "album", "joue l'album Racine carrée sur le Séjour", title="Racine carrée",
          room="Séjour"),
    _hard("fr-FR", "station", "mets la radio France Inter depuis TuneIn dans l'Entrée",
          title="France Inter", service="TuneIn", room="Entrée"),
    _hard("fr-FR", "station", "mets la radio RFM 103.9 dans la cuisine", title="RFM 103.9",
          room="cuisine"),
    _hard("fr-FR", "track", "joue la chanson Clair de Lune de Debussy dans le séjour",
          title="Clair de Lune", artist="Debussy", room="séjour"),
    _hard("fr-FR", "track", "joue la chanson Sous le ciel de Paris d'Édith Piaf dans la cuisine",
          title="Sous le ciel de Paris", artist="Édith Piaf", room="cuisine"),
    _hard("fr-FR", "track", "joue la chanson Clair de Lune dans le séjour", title="Clair de Lune",
          room="séjour", first={"title": "Clair", "artist": "Lune"}),
    _hard("fr-FR", "album", "lance l'album L'École du micro d'argent dans le salon",
          title="L'École du micro d'argent", room="salon",
          first={"title": "L'École du micro", "artist": "argent"}),
    _hard("fr-FR", "track", "joue la chanson Alors on danse de Stromae sur le Sonos",
          title="Alors on danse", artist="Stromae"),
    _hard("fr-FR", "podcast", "mets le podcast 2 heures de perdues dans la cuisine",
          title="2 heures de perdues", room="cuisine"),
    _hard("fr-FR", "volume.set", "mets le volume à 30% dans la cuisine", level=30, room="cuisine"),
    _hard("fr-FR", "volume.set", "mets le volume à 30 % dans la Cuisine", level=30, room="Cuisine"),
    _hard("fr-FR", "volume.set", "mets le volume à trente pour cent dans la cuisine", level=30,
          room="cuisine"),
    _hard("fr-FR", "volume.set", "règle le son du Bureau de Zoé à soixante-quinze", level=75,
          room="Bureau de Zoé"),
    _hard("fr-FR", "volume.set", "mets le volume des Sonos à 100", level=100),
    _hard("fr-FR", "group", "groupe la Cuisine avec le Bureau de Zoé", room="Cuisine",
          other="Bureau de Zoé"),
    _hard("fr-FR", "group", "ajoute la Chambre d'amis au Séjour", room="Séjour",
          other="Chambre d'amis"),
    _hard("fr-FR", "pause.music", "mets la musique en pause dans l'Entrée", room="Entrée"),
    _hard("fr-FR", "pause.music", "Mets le Sonos en pause"),
    _hard("fr-FR", "what.is.playing", "Qu'est-ce qui joue dans la Chambre d'amis",
          room="Chambre d'amis"),
    # -- English, second round: how long, how far, how much
    _hard("en-US", "sleep.set", "Set a sleep timer for 45 minutes in Zoé's Office", number=45,
          room="Zoé's Office"),
    _hard("en-US", "sleep.set", "set a sleep timer for half an hour", number=30),
    _hard("en-US", "sleep.set", "set a sleep timer for an hour in the kitchen", number=60,
          room="kitchen"),
    _hard("en-US", "sleep.set", "set the sleep timer for two hours on the Sonos", number=120),
    _hard("en-US", "sleep.after", "stop the music in twenty minutes", number=20),
    _hard("en-US", "sleep.after", "turn off the music in the Séjour in 90 minutes", number=90,
          room="Séjour"),
    _hard("en-US", "sleep.cancel", "cancel the sleep timer in the Bureau de Zoé", number=0,
          room="Bureau de Zoé"),
    _hard("en-US", "seek.forward", "skip forward 30 seconds in the kitchen", number=30,
          room="kitchen"),
    _hard("en-US", "seek.forward", "jump ahead two minutes in this song", number=120),
    _hard("en-US", "seek.back", "go back fifteen seconds on the Sonos", number=15),
    _hard("en-US", "seek.back", "rewind 1 minute in Bedroom 2", number=60, room="Bedroom 2"),
    _hard("en-US", "bass.set", "set the bass to minus 3 in the kitchen", number=-3, room="kitchen"),
    _hard("en-US", "bass.set", "set the bass to -5 in the living room", number=-5,
          room="living room"),
    _hard("en-US", "treble.set", "set the treble in Zoé's Office to 4", number=4,
          room="Zoé's Office"),
    _hard("en-US", "speech.level", "set the speech enhancement to level 3 in the living room",
          number=3, room="living room"),
    # -- English, second round: rooms and titles
    _hard("en-US", "transfer", "move the music from the Kitchen to Zoé's Office",
          room="Zoé's Office", other="Kitchen"),
    _hard("en-US", "transfer", "send the music to the Bureau de Zoé", room="Bureau de Zoé"),
    _hard("en-US", "line.in", "play the line in from the Living Room in the Kitchen", room="Kitchen",
          other="Living Room"),
    _hard("en-US", "line.in", "switch the Séjour to the line in", room="Séjour"),
    _hard("en-US", "queue.add", "add Don't Stop Me Now to the queue in the kitchen",
          title="Don't Stop Me Now", room="kitchen"),
    _hard("en-US", "queue.add", "add the album Songs in the Key of Life to the queue",
          title="Songs in the Key of Life"),
    _hard("en-US", "queue.next", "play Walking on Sunshine next in the kitchen",
          title="Walking on Sunshine", room="kitchen"),
    _hard("en-US", "battery", "how much battery is left in Zoé's Office", room="Zoé's Office"),
    _hard("en-US", "light.off", "turn off the status light on the Bureau de Zoé",
          room="Bureau de Zoé"),
    _hard("en-US", "queue.next.up", "What plays next in the Séjour", room="Séjour"),
    # -- French, second round
    _hard("fr-FR", "sleep.set", "Mets une minuterie de sommeil de 45 minutes dans le Bureau de Zoé",
          number=45, room="Bureau de Zoé"),
    _hard("fr-FR", "sleep.set", "mets une minuterie de sommeil d'une demi-heure", number=30),
    _hard("fr-FR", "sleep.set", "mets une minuterie de sommeil d'une heure dans la cuisine",
          number=60, room="cuisine"),
    # -- as they were asked of a real household
    _hard("fr-FR", "what.is.playing", "qu'est-ce qui joue dans le bureau", room="bureau"),
    _hard("en-US", "next.music", "skip the song in the office", room="office"),
    _hard("en-US", "discovery", "which sonos speakers do i have"),
    _hard("fr-FR", "sleep.set", "mets une minuterie de sommeil de deux heures sur le Sonos",
          number=120),
    _hard("fr-FR", "sleep.after", "arrête la musique dans vingt minutes", number=20),
    _hard("fr-FR", "sleep.after", "coupe la musique dans une heure dans la cuisine", number=60,
          room="cuisine"),
    _hard("fr-FR", "sleep.cancel", "annule la minuterie de sommeil dans l'Entrée", number=0,
          room="Entrée"),
    _hard("fr-FR", "seek.forward", "avance de 30 secondes dans la cuisine", number=30,
          room="cuisine"),
    _hard("fr-FR", "seek.forward", "avance de deux minutes dans la chanson", number=120),
    _hard("fr-FR", "seek.back", "recule de quinze secondes sur le Sonos", number=15),
    _hard("fr-FR", "bass.set", "mets les basses à moins 3 dans la cuisine", number=-3,
          room="cuisine"),
    _hard("fr-FR", "bass.set", "règle les basses à -5 dans le Séjour", number=-5, room="Séjour"),
    _hard("fr-FR", "treble.set", "mets les aigus à 4 dans le Bureau de Zoé", number=4,
          room="Bureau de Zoé"),
    _hard("fr-FR", "transfer", "déplace la musique de la Cuisine vers le Bureau de Zoé",
          room="Bureau de Zoé", other="Cuisine"),
    _hard("fr-FR", "transfer", "envoie la musique dans la Chambre d'amis", room="Chambre d'amis"),
    _hard("fr-FR", "queue.add", "ajoute L'Été indien à la file d'attente dans la cuisine",
          title="L'Été indien", room="cuisine"),
    _hard("fr-FR", "battery", "quel est le niveau de batterie de la Chambre d'amis",
          room="Chambre d'amis"),
    _hard("fr-FR", "light.off", "éteins le voyant du Bureau de Zoé", room="Bureau de Zoé"),
    _hard("fr-FR", "queue.next.up", "Quelle est la prochaine chanson dans le Séjour", room="Séjour"),
    # -- as a hub's speech recognition wrote three spoken questions: "Sonos speakers" in one word,
    # "skip" and "stop" in the past tense. The first three are its words, the fourth has the
    # article it dropped.
    _hard("en-US", "discovery", "which sonospeakers do i have"),
    _hard("en-US", "next.music", "skipped the song in the office", room="office"),
    _hard("en-US", "stop.music", "stopped music in the office", room="office"),
    _hard("en-US", "stop.music", "stopped the music in the office", room="office"),
    # A length after "stopped" is a sleep timer as it is after "stop", never a room to stop now.
    _hard("en-US", "sleep.after", "stopped the music in twenty minutes", number=20),
    _hard("en-US", "sleep.after", "stopped the music in Zoé's Office in 5 minutes", number=5,
          room="Zoé's Office"),
]


def cases(lang: str) -> list[Case]:
    """Every case of one language: the generated ones, then the hand-written ones."""
    return generated(lang) + [case for case in HARD if case.lang == lang]


def score(case: Case, got: Got) -> tuple[bool, bool]:
    """(the right intent, the right intent and every value right) for one sentence.

    A value is right when it is the value of the case letter for letter. For a case with `first`,
    the first request must hold that reading and the second the values of the case.
    """
    intent = got.intent == case.intent
    wanted = case.wanted()
    if case.first is None:
        return intent, intent and got.values(0) == wanted
    return intent, (intent and got.values(0) == {**wanted, **case.first}
                    and got.values(1) == wanted)


class Bench:
    """A running core with the skill, a fake home router, and a spy on what the skill reads."""

    def __init__(self, croft: Any, router: Any) -> None:
        """Watch `croft`; `router` is the test house's fake router on its bus."""
        self.croft = croft
        self.router = router
        self.reads: list[str] = []
        #: The live skill, once it has read a sentence.
        self.skill: Any = None
        #: The stages the core loaded; a setup is run with those of its stages that are among them.
        self.loaded: list[str] = list(HUB)
        self.number = 0

    @staticmethod
    def options(encoder: str | None) -> dict[str, Any]:
        """What `managed_minicroft` needs to load a hub's stages, with the encoder at `encoder`."""
        config: dict[str, Any] = {"ready_gate": {"skills_required": False}}
        pipeline = [stage for stage in HUB if encoder or "m2v" not in stage]
        if encoder:
            prototype = {"model": encoder, **PROTOTYPE_CONFIG}
            config["ovos-m2v-prototype-pipeline"] = prototype
            config["ovos_m2v_prototype_pipeline"] = prototype
        return {"default_pipeline": pipeline, "pipeline_config": config}

    def spy(self, skill_type: type) -> Any:
        """Record the intent `skill_type` settles on, until the returned function is called."""
        original = skill_type._read

        def read(skill: Any, name: str, message: Any, lang: str) -> Any:
            """`_read`, and a note of the intent it returned."""
            self.skill = skill
            result = original(skill, name, message, lang)
            self.reads.append(result[0])
            return result

        skill_type._read = read
        return lambda: setattr(skill_type, "_read", original)

    def run(self, case: Case, pipeline: list[str], *, timeout: float = 20) -> Got:
        """Send one sentence through `pipeline` as a household with Sonos online."""
        from house import answer, said
        from ovos_bus_client.message import Message
        from ovos_bus_client.session import Session
        from thalovant_skillkit.testing_ovos import capture_turn

        self.number += 1
        self.reads.clear()
        self.router.requests.clear()
        if case.first is not None:
            self.router.script = [answer("music_not_found", "error", "not_found")]
        session = Session(f"parsing-{self.number}")
        session.lang = case.lang
        session.pipeline = list(pipeline)
        source = said(case.said, lang=case.lang, device=str(self.number))
        context = {**source.context, "session": session.serialize(), "source": "parsing",
                   "destination": "skills"}
        turn = capture_turn(self.croft, Message(
            "recognizer_loop:utterance", {"utterances": [case.said], "lang": case.lang}, context),
            timeout=timeout)
        self.router.script = []
        got = Got(spoken=list(turn.spoken))
        for matched in turn.of_type("ovos.intent.matched"):
            if matched.data.get("skill_id") == SKILL_ID:
                name = str(matched.data.get("intent_name") or "").split(":")[-1]
                got.stage = matched.data.get("pipeline_id")
                got.raw_intent = name if name.endswith(".intent") else f"{name}.intent"
                got.raw_slots = {key: value for key, value in (matched.data.get("slots") or {}).items()
                                 if isinstance(value, str) and key not in ("utterance", "lang")
                                 and ":" not in key}
                break
        got.intent = self.reads[0] if self.reads else None
        got.requests = [{"verb": sent.data["verb"], "args": sent.data.get("args") or {}}
                        for sent in self.router.requests]
        return got


def raw_values(case: Case, got: Got, room: Any) -> dict[str, Any] | None:
    """What the stage's own slots say, shaped like `Got.values`, or None when it matched nothing.

    `room(said, lang)` is the skill's own reading of a room slot, so that "the Kitchen" and
    "Kitchen" compare equal; nothing else is changed.
    """
    if got.raw_intent is None:
        return None
    slots = got.raw_slots
    title = TITLE.get(got.raw_intent)
    return {"room": room(slots.get("speaker"), case.lang),
            "other": room(slots.get("group_speaker") or slots.get("groupspeaker"), case.lang),
            "title": slots.get(title) if title else None,
            "artist": slots.get("artist") if title not in (None, "artist") else None,
            "service": slots.get("service"),
            "level": slots.get("volume"), "number": None}


def tally(results: list[tuple[Case, Got]], room: Any) -> dict[str, Any]:
    """Counts for one language and one pipeline."""
    out: Counter[str] = Counter()
    by_stage: Counter[str] = Counter()
    for case, got in results:
        out["tried"] += 1
        intent, values = score(case, got)
        out["intent"] += intent
        out["values"] += values
        out["matched"] += got.stage is not None
        by_stage[got.stage or "none"] += 1
        out["raw_intent"] += got.raw_intent == case.intent
        raw = raw_values(case, got, room)
        wanted = {**case.wanted(), **(case.first or {})}
        if raw is not None and got.raw_intent == case.intent:
            level = raw.pop("level")
            wanted_level = wanted.pop("level")
            raw.pop("number"), wanted.pop("number")  # a stage gives words; the skill counts
            same_level = (level is None) == (wanted_level is None)
            out["raw_values"] += raw == wanted and same_level

            def lower(values: dict) -> dict:
                """The values in lower case."""
                return {key: value.lower() if isinstance(value, str) else value
                        for key, value in values.items()}
            out["raw_values_any_case"] += lower(raw) == lower(wanted) and same_level
    return {**{key: out[key] for key in ("tried", "matched", "raw_intent", "raw_values_any_case",
                                         "raw_values", "intent", "values")},
            "stages": dict(by_stage)}


def per_intent(results: list[tuple[Case, Got]]) -> dict[str, list[int]]:
    """For each intent: how many sentences were tried, matched by a stage, and ended right."""
    out: dict[str, list[int]] = {}
    for case, got in results:
        row = out.setdefault(case.intent.removeprefix("sonos.").removesuffix(".intent"), [0, 0, 0])
        row[0] += 1
        row[1] += got.stage is not None
        row[2] += score(case, got)[1]
    return dict(sorted(out.items()))


def encoder_path() -> str:
    """The hubs' sentence encoder on this machine, downloaded on first use."""
    from huggingface_hub import snapshot_download

    repository, revision, folder = ENCODER
    return str(Path(snapshot_download(repository, revision=revision,
                                      allow_patterns=[f"{folder}/*"])) / folder)


def main() -> int:
    """Run every case through every pipeline and print the table."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", help="write the counts, and every wrong sentence, to this file")
    parser.add_argument("--show", type=int, default=0, help="print this many wrong sentences")
    parser.add_argument("--per-intent", action="store_true",
                        help="print, for each intent, the sentences tried, matched and right")
    parser.add_argument("--langs", nargs="*", default=list(LANGS))
    parser.add_argument("--stages", nargs="*", default=list(STAGES))
    options = parser.parse_args()

    sys.path.insert(0, str(Path(__file__).parent))
    from thalovant_skillkit.testing_ovos import isolated_xdg

    encoder = encoder_path()
    with isolated_xdg():
        from house import home_router
        from thalovant_skillkit.testing_ovos import managed_minicroft

        from thalovant_skill_sonos import SonosSkill

        started = time.monotonic()
        with managed_minicroft([SKILL_ID], extra_skills={SKILL_ID: SonosSkill}, lang="en-US",
                               secondary_langs=["fr-FR"], max_wait=180,
                               **Bench.options(encoder)) as croft:
            print(f"core ready in {time.monotonic() - started:.0f} s", file=sys.stderr)
            router = home_router(croft.bus)
            bench = Bench(croft, router)
            undo = bench.spy(SonosSkill)

            def room(said: str | None, lang: str) -> str | None:
                """A room slot as the skill itself reads it."""
                return bench.skill.room(said, lang) if said and bench.skill else None

            report: dict[str, Any] = {"counts": {}, "per intent": {}, "wrong": []}
            try:
                for lang in options.langs:
                    for kind, todo in (("generated", generated(lang)),
                                       ("handed back", handed_back(lang)),
                                       ("hard", [c for c in HARD if c.lang == lang])):
                        for stage in options.stages:
                            started = time.monotonic()
                            results = [(case, bench.run(case, STAGES[stage])) for case in todo]
                            counts = tally(results, room)
                            counts["seconds"] = round(time.monotonic() - started, 1)
                            report["counts"][f"{lang} | {kind} | {stage}"] = counts
                            report["per intent"][f"{lang} | {kind} | {stage}"] = per_intent(results)
                            print(f"## {lang} {kind:11} {stage:16} {json.dumps(counts)}")
                            for name, row in per_intent(results).items() if options.per_intent else ():
                                print(f"##   {name:20} tried {row[0]:4} matched {row[1]:4} right {row[2]:4}")
                            wrong = [(case, got) for case, got in results if not score(case, got)[1]]
                            report["wrong"] += [{"stage": stage, "kind": kind, **asdict(case),
                                                 "got": asdict(got)} for case, got in wrong]
                            for case, got in wrong[:options.show]:
                                print(f"##   WRONG {case.origin} {case.said!r} | wanted {case.intent} "
                                      f"{case.wanted()} first={case.first} | got {got.intent} "
                                      f"{got.requests} stage={got.stage} raw={got.raw_intent} "
                                      f"{got.raw_slots}")
            finally:
                undo()
                router.close()
    if options.json:
        Path(options.json).write_text(json.dumps(report, ensure_ascii=False, indent=1),
                                      encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
