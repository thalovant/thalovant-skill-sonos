"""Control a household's Sonos speakers by voice from any Thalovant device, on a shared hub.

Someone says "play the album Rumours in the kitchen" to a Thalovant device. This skill turns the
sentence into one verb of the hub's ``sonos`` connector and hands it to the hub's home router,
which sends it to the home bridge of the household whose device spoke. The bridge talks to the
speakers on its own network and answers with a key; this skill says that key in the person's
language. There is no Sonos code here and nothing reaches a home network from the hub.

A hub serves many households at once, so the skill holds nothing about any of them: no speaker
list, no room name, no default service, no volume limit, no token. Those live on each household's
bridge. The only state is the table of requests in flight (`connector.ConnectorLink`), keyed by
request id.

Who answers a sentence (`SonosSkill._ours`), read from the router's stamp and from nothing else:

- the household has no Sonos link, or the router says nothing about this device: the sentence is
  handed back to the other skills, silently (`pass_on`);
- the household's Music Assistant link is online and the sentence does not say "Sonos": a
  sentence that starts music or skips a track, and any sentence that names no room, is handed
  back, so the Music Assistant skill answers "pause the music" and "play the album Rumours in the
  kitchen" there. What names a room and is not Music Assistant's to answer (its volume, mute,
  pause, grouping, what plays there) is kept, and so is what only a Sonos does (night sound,
  speech enhancement, the TV input, "what is this speaker"). Measured on a hub with both skills:
  handed back, those sentences were answered by no skill or by the wrong one;
- a volume or mute sentence that names neither a room nor Sonos: handed back, because the volume
  of the device that heard it is the Volume skill's;
- the Sonos link is offline: the skill says the home's Sonos is not reachable;
- otherwise the request is sent, and the answer is spoken.

People who want direct control of speakers on the same network as a plain OVOS device should use
the original skill, https://github.com/smartgic/skill-sonos-controller.
"""
from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from string import Formatter
from typing import Any

from thalovant_skillkit.device import LINKED, link_state
from thalovant_skillkit.safety import speakable
from thalovant_skillkit.skill import ThalovantFallbackSkill
from thalovant_skillkit.text import fold, fold_words

from thalovant_skill_sonos import slots as values
from thalovant_skill_sonos import verbs
from thalovant_skill_sonos.connector import ANSWER, CONNECTOR, UNROUTED, ConnectorLink, Outcome
from thalovant_skill_sonos.lines import OwnLines, Read
from thalovant_skill_sonos.verbs import Action, InvalidArgument
from thalovant_skill_sonos.version import __version__

LOG = logging.getLogger(__name__)

#: The connector whose online link takes the sentences that do not say "Sonos".
MUSIC_ASSISTANT = "music_assistant"
#: The folder, beside `locale/`, of the sentences this skill reads without publishing them.
HANDED_BACK = "handed_back"
#: The vocabulary that holds the word "Sonos" as each language writes it.
SONOS_WORD = "SonosKeyword"
#: Set on a reply that is a real, successful answer from the home: a client listening without a
#: wake word tells it from a line that only says why nothing happened.
CLAIMED_META_KEY = "thalovant_claimed"

#: Volume steps, as the original skill had them: "volume up" and "louder".
VOLUME_STEP, LARGE_VOLUME_STEP = 10, 30

#: A sentence may hold at most this many list entries in a reply (the connector's own limit).
MAX_ITEMS = 32
#: The fallback claims no sentence whose room would be longer than this many words: "pause the
#: music in the kitchen and then tell me the time" is a line of the skill and something more.
MAX_ROOM_WORDS = 5


class _NotOurs(Exception):
    """The sentence matched an intent of this skill but is another skill's to answer."""


@dataclass(frozen=True)
class Said:
    """What a sentence asked for: its slots as they were said, and the rooms it named."""

    slots: dict[str, str]
    room: str | None
    other: str | None
    lang: str
    #: The same sentence read with fewer slots ("Stand by Me" as one title), when it can be.
    plainer: Said | None = None

    def slot(self, name: str) -> str:
        """One slot as it was said, or ""."""
        return self.slots.get(name, "")

    def needed(self, name: str) -> str:
        """One slot that the request cannot do without; a sentence that lacks it is not ours."""
        value = self.slot(name)
        if not value:
            raise _NotOurs(name)
        return value


@dataclass(frozen=True)
class Intent:
    """One intent file, and the request a sentence of it becomes."""

    build: Callable[[Said], Action]
    #: A volume or mute sentence: without a room and without the word Sonos it is the Volume skill's.
    device_volume: bool = False
    #: "Which artist is playing": the answer names the artist only.
    artist_only: bool = False
    #: A play sentence: the slots that hold a name, the one said last first. A service said after
    #: "on" is read out of the end of the first one that was said (`slots.peel_service`).
    names: tuple[str, ...] = ()
    #: Something only a Sonos does (night sound, speech enhancement, the TV input, what a speaker
    #: is): no music skill has a sentence for it, so it is kept when Music Assistant is online too.
    sonos_only: bool = False
    #: Starting music and skipping a track: with Music Assistant online these are its sentences,
    #: with a room or without one, unless "Sonos" is said.
    music_assistant_too: bool = False


def _play(kind: str, slot: str, *, by: bool = False) -> Intent:
    """A play intent for one media type, reading what to play from `slot`."""
    def build(said: Said) -> Action:
        """`play_media` for what the sentence named."""
        return verbs.play(said.needed(slot), kind, said.room,
                          artist=said.slot("artist") if by else None,
                          provider=said.slot("service") or None)
    return Intent(build, names=("artist", slot) if by else (slot,), music_assistant_too=True)


def _group(said: Said) -> Action:
    """"Group A with B": B joins A, and A's music is what both play."""
    if not said.room or not said.other:
        raise _NotOurs("two rooms")
    return verbs.join(said.room, said.other)


#: Every intent file of this skill and the verb its sentences become. `test/test_verbs.py` holds
#: one sentence per row, in English and in French.
INTENTS: dict[str, Intent] = {
    "sonos.album.intent": _play("album", "album", by=True),
    "sonos.artist.intent": _play("artist", "artist"),
    "sonos.playlist.intent": _play("playlist", "playlist"),
    "sonos.podcast.intent": _play("podcast", "podcast"),
    "sonos.station.intent": _play("radio", "station"),
    "sonos.track.intent": _play("track", "track", by=True),
    "sonos.pause.music.intent": Intent(lambda said: verbs.playback("pause", said.room)),
    "sonos.stop.music.intent": Intent(lambda said: verbs.playback("stop", said.room)),
    "sonos.resume.music.intent": Intent(lambda said: verbs.playback("play", said.room)),
    "sonos.next.music.intent": Intent(lambda said: verbs.playback("next", said.room),
                                      music_assistant_too=True),
    "sonos.previous.music.intent": Intent(lambda said: verbs.playback("previous", said.room),
                                          music_assistant_too=True),
    "sonos.shuffle.on.intent": Intent(lambda said: verbs.shuffle(True, said.room)),
    "sonos.shuffle.off.intent": Intent(lambda said: verbs.shuffle(False, said.room)),
    "sonos.repeat.on.intent": Intent(lambda said: verbs.repeat("all", said.room)),
    "sonos.repeat.off.intent": Intent(lambda said: verbs.repeat("off", said.room)),
    "sonos.volume.up.intent": Intent(
        lambda said: verbs.volume(VOLUME_STEP, said.room, relative=True), device_volume=True),
    "sonos.volume.down.intent": Intent(
        lambda said: verbs.volume(-VOLUME_STEP, said.room, relative=True), device_volume=True),
    "sonos.volume.louder.intent": Intent(
        lambda said: verbs.volume(LARGE_VOLUME_STEP, said.room, relative=True), device_volume=True),
    "sonos.volume.quieter.intent": Intent(
        lambda said: verbs.volume(-LARGE_VOLUME_STEP, said.room, relative=True), device_volume=True),
    "sonos.volume.set.intent": Intent(
        lambda said: verbs.volume(values.level(said.slot("volume"), said.lang), said.room),
        device_volume=True),
    "sonos.mute.intent": Intent(lambda said: verbs.mute(True, said.room), device_volume=True),
    "sonos.unmute.intent": Intent(lambda said: verbs.mute(False, said.room), device_volume=True),
    "sonos.group.intent": Intent(_group),
    "sonos.group.all.intent": Intent(lambda said: verbs.join_all(said.room)),
    "sonos.ungroup.intent": Intent(lambda said: verbs.unjoin(said.room)),
    "sonos.tv.intent": Intent(lambda said: verbs.home_theater("tv", said.room),
                              sonos_only=True),
    "sonos.night.on.intent": Intent(lambda said: verbs.home_theater("night_on", said.room),
                                    sonos_only=True),
    "sonos.night.off.intent": Intent(lambda said: verbs.home_theater("night_off", said.room),
                                     sonos_only=True),
    "sonos.speech.on.intent": Intent(lambda said: verbs.home_theater("speech_on", said.room),
                                     sonos_only=True),
    "sonos.speech.off.intent": Intent(lambda said: verbs.home_theater("speech_off", said.room),
                                      sonos_only=True),
    "sonos.what.is.playing.intent": Intent(lambda said: verbs.now_playing(said.room)),
    "sonos.which.artist.intent": Intent(lambda said: verbs.now_playing(said.room),
                                        artist_only=True),
    "sonos.speaker.info.intent": Intent(lambda said: verbs.speaker_info(said.room),
                                        sonos_only=True),
    "sonos.discovery.intent": Intent(lambda said: verbs.targets()),
    "sonos.service.intent": Intent(lambda said: verbs.sources()),
}

#: The bridge's answer key -> the dialogs that can say it, richest first. The first one whose
#: `{placeholders}` the answer can all fill is said, and the last of each row needs none.
ANSWERS: dict[str, tuple[str, ...]] = {
    "music_playing": ("music.playing.room", "music.playing", "music.playing.ok"),
    "music_playing_by": ("music.playing.by.room", "music.playing.by", "music.playing.room",
                         "music.playing", "music.playing.ok"),
    "music_queued_next": ("music.queued.next", "music.queued.next.plain"),
    "music_queued_add": ("music.queued.add", "music.queued.add.plain"),
    "music_favorites": ("music.favorites.room", "music.favorites"),
    "music_no_favorites": ("music.no_favorites",),
    "music_not_found": ("music.not_found", "music.not_found.plain"),
    "music_failed": ("music.failed",),
    "music_nothing_playing": ("music.nothing_playing",),
    "music_now_playing": ("music.now_playing.room", "music.now_playing", "music.nothing_playing"),
    "music_now_playing_by": ("music.now_playing.by.room", "music.now_playing.by",
                             "music.now_playing.room", "music.now_playing", "music.nothing_playing"),
    "music_now_paused": ("music.now_paused", "music.now_paused.plain"),
    "music_now_paused_by": ("music.now_paused.by", "music.now_paused", "music.now_paused.plain"),
    "music_shuffle_on": ("music.shuffle_on",),
    "music_shuffle_off": ("music.shuffle_off",),
    "music_repeat_off": ("music.repeat_off",),
    "music_repeat_one": ("music.repeat_one",),
    "music_repeat_all": ("music.repeat_all",),
    "music_unjoined": ("music.unjoined.room", "music.unjoined"),
    "music_muted": ("music.muted.room", "music.muted"),
    "music_unmuted": ("music.unmuted",),
    "music_paused": ("music.paused",),
    "music_resumed": ("music.resumed",),
    "music_stopped": ("music.stopped",),
    "music_next": ("music.next",),
    "music_previous": ("music.previous",),
    "music_joined": ("music.joined.with", "music.joined"),
    "music_volume_set": ("music.volume_set", "music.volume_set.plain"),
    "music_volume_up": ("music.volume_up", "music.volume_up.plain"),
    "music_volume_down": ("music.volume_down", "music.volume_down.plain"),
    "music_targets": ("music.targets", "music.targets.none"),
    "music_player_unavailable": ("music.player_unavailable", "music.player_unavailable.plain"),
    "music_sources": ("music.sources", "music.sources.none"),
    "music_provider_not_configured": ("music.provider_not_configured",
                                      "music.provider_not_configured.plain"),
    "music_provider_unknown": ("music.provider_unknown", "music.provider_unknown.plain"),
    "sonos_joined_all": ("sonos.joined_all.room", "sonos.joined_all"),
    "sonos_night_on": ("sonos.night_on.room", "sonos.night_on"),
    "sonos_night_off": ("sonos.night_off.room", "sonos.night_off"),
    "sonos_speech_on": ("sonos.speech_on.room", "sonos.speech_on"),
    "sonos_speech_off": ("sonos.speech_off.room", "sonos.speech_off"),
    "sonos_speech_level": ("sonos.speech_level.room", "sonos.speech_level",
                           "sonos.speech_on.room", "sonos.speech_on"),
    "sonos_tv": ("sonos.tv.room", "sonos.tv"),
    "sonos_no_home_theater": ("sonos.no_home_theater", "sonos.no_home_theater.plain"),
    "sonos_speaker_info": ("sonos.speaker_info", "sonos.speaker_info.model", "music.failed"),
    "sonos_which_room": ("sonos.which_room", "sonos.which_room.plain"),
    "sonos_queue_end": ("sonos.queue_end",),
    "sonos_provider_sign_in": ("sonos.provider_sign_in", "sonos.provider_sign_in.plain"),
}

#: The bridge's own error codes, for an error that carries no key.
ERROR_CODES: dict[str, tuple[str, ...]] = {
    "not_found": ANSWERS["music_not_found"],
    "player_unavailable": ANSWERS["music_player_unavailable"],
    "permission": ("error.permission",),
    "auth": ANSWERS["sonos_provider_sign_in"],
    "unreachable": ("bridge.unreachable",),
    "timeout": ("sonos.timeout",),
    "server": ("music.failed",),
    "invalid_request": ("music.failed",),
    "unsupported": ("error.unsupported",),
    "busy": ("error.busy",),
    "provider_not_configured": ANSWERS["music_provider_not_configured"],
    "provider_unknown": ANSWERS["music_provider_unknown"],
}

#: The router's own errors (`origin: "hub"`): the request produced no answer at home.
HUB_DIALOGS: dict[str, str] = {
    "not_linked": "link.none",
    "agent_unavailable": "link.offline",
    "busy": "error.busy",
    "not_available": "link.not_available",
    "invalid_request": "music.failed",
    "unsupported": "link.outdated",
    "timeout": "link.timeout",
}

#: Nothing by that name, said with the kind of thing that was asked for (and its artist).
NOT_FOUND: dict[tuple[str, bool], str] = {
    ("album", True): "music.not_found.album.artist", ("album", False): "music.not_found.album",
    ("artist", False): "music.not_found.artist", ("playlist", False): "music.not_found.playlist",
    ("podcast", False): "music.not_found.podcast", ("radio", False): "music.not_found.radio",
    ("track", True): "music.not_found.track.artist", ("track", False): "music.not_found.track",
}

#: Answer keys that say WHICH room themselves: the request's own room is never put in its place.
_PLAYER_FROM_ANSWER_ONLY = frozenset({"music_player_unavailable", "music_joined",
                                      "sonos_which_room"})
#: Whole numbers an answer may carry, and the range each must be in to be said.
_NUMBERS = {"level": (0, 100), "count": (0, MAX_ITEMS)}

def _placeholders(template: str) -> set[str]:
    """The `{names}` a dialog line needs filled."""
    try:
        return {name for _, name, _, _ in Formatter().parse(template) if name}
    except ValueError:
        return set()


def outside(value: Any, lang: str) -> str:
    """A word that is not ours (a title, an artist, a room, a service), made safe to say, or "".

    The kit's cleaner takes out markup, control characters and what is too long. Braces go too:
    they are how a dialog line marks its own holes, and a title must never look like one.
    """
    cleaned = speakable(value, lang=lang) if isinstance(value, str) else ""
    return " ".join(cleaned.replace("{", " ").replace("}", " ").split())


def spoken_list(names: list[str], lang: str) -> str:
    """`names` as the language writes a list ("A, B and C"), by its CLDR pattern."""
    if len(names) <= 1:
        return "".join(names)
    try:
        from babel.lists import format_list

        tag = lang.replace("-", "_")
        for locale in (tag, values.language(lang)):
            try:
                joined = format_list(names, locale=locale)
            except Exception:  # noqa: BLE001 - a region Babel does not know: try the language
                continue
            # Persian's direction mark and the no-break space are written forms, not spoken ones.
            return joined.replace("\u200f", "").replace("\xa0", " ")
    except Exception:
        LOG.debug("sonos: no list pattern for %s", lang, exc_info=True)
    return ", ".join(names)


class SonosSkill(ThalovantFallbackSkill):
    """Voice control of a household's Sonos through the hub's home router."""

    #: The rung in the hub's fallback ladder. The claim is narrow (one of this skill's own lines,
    #: from end to end, said in a household with a Sonos link), so it is asked early in the band.
    FALLBACK_PRIORITY = 91

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Set up what must exist before OVOS binds the skill to a bus."""
        self._link: ConnectorLink | None = None
        self._link_lock = threading.Lock()
        self._own_lines: OwnLines | None = None
        #: (intent, "required" or "blacklist", language) -> the phrases of that locale file.
        self._phrase_files: dict[tuple[str, str, str], tuple[str, ...]] = {}
        super().__init__(*args, **kwargs)

    def initialize(self) -> None:
        """Listen for the router's answers, then register the fallback and every intent file."""
        super().initialize()
        self.link()
        for name in INTENTS:
            self.register_intent_file(name, self._handler(name))
        self.register_entity_file("service.entity")

    def shutdown(self) -> None:
        """Stop listening and release the requests still waiting."""
        with self._link_lock:
            link, self._link = self._link, None
        if link is not None:
            link.close()
        super().shutdown()

    def link(self) -> ConnectorLink:
        """The skill's one line to the hub's router, made on first use."""
        with self._link_lock:
            if self._link is None:
                self._link = ConnectorLink(self.bus, getattr(self, "skill_id", "") or "sonos")
            return self._link

    def _handler(self, name: str) -> Callable[[Any], None]:
        """The bus handler of one intent file."""
        def handle(message: Any) -> None:
            """Answer one sentence of this intent."""
            self.handle_intent(name, message)

        handle.__name__ = "handle_" + name.removesuffix(".intent").replace(".", "_")
        return handle

    # -- reading the sentence -----------------------------------------------------------------

    def own_lines(self) -> OwnLines:
        """This skill's intent lines, for reading a sentence's slots back."""
        if self._own_lines is None:
            self._own_lines = OwnLines(self.locale_dir(), Path(__file__).parent / HANDED_BACK)
        return self._own_lines

    def names_sonos(self, said: str, lang: str) -> bool:
        """Whether the sentence says "Sonos", as `lang` (or English) writes it."""
        return self.mentions(said, SONOS_WORD, lang)

    def _sonos_words(self, lang: str) -> set[str]:
        """The word "Sonos" in every spelling the language's vocabulary holds, folded."""
        resources = self.locale_resources
        return {fold(term) for candidate in resources.candidate_langs(lang)
                for term in resources.lines(candidate, "vocab", f"{SONOS_WORD}.voc") if fold(term)}

    def _services(self, lang: str) -> set[str]:
        """The names on the language's list of music services, folded."""
        resources = self.locale_resources
        return {fold_words(line) for candidate in resources.candidate_langs(lang)
                for line in resources.lines(candidate, "intents", "service.entity")
                if fold_words(line)}

    def _phrases(self, name: str, kind: str, lang: str) -> tuple[str, ...]:
        """The phrases of an intent's `.required` or `.blacklist` file in `lang`, folded.

        The same files the intent stages read (OVOS-INTENT-2, sections 4.3 and 4.5), from the
        language of the sentence only: English keywords say nothing about a French sentence.
        """
        key = (name, kind, lang)
        found = self._phrase_files.get(key)
        if found is None:
            resources = self.locale_resources
            stem = name.removesuffix(".intent")
            found = ()
            for locale in resources.matching_langs(lang):
                found = tuple(dict.fromkeys(
                    fold_words(line) for line in resources.lines(locale, "intents", f"{stem}.{kind}")
                    if fold_words(line)))
                if found:
                    break  # the closest locale that has the list
            if len(self._phrase_files) > 4096:  # the language tag is the client's to write
                self._phrase_files.clear()
            self._phrase_files[key] = found
        return found

    def _kept_away(self, name: str, phrasings: list[str], lang: str, *, own_line: bool) -> bool:
        """Whether the sentence must not be read as the intent `name` after all.

        Two word lists per intent and language decide, the same ones the stages use. A phrase of
        the `.blacklist` file keeps the intent away from any sentence that holds it ("add
        Formidable to the queue" is no request to group two rooms). And a sentence a stage gave
        the skill without its being one of the skill's lines must hold one keyword of the
        `.required` file: the nearest example of a stage can be far ("turn the lamps off" came as
        "turn off shuffle" once two other skills had handed it back).
        """
        said = [f" {fold_words(text)} " for text in phrasings]
        if any(f" {phrase} " in text for phrase in self._phrases(name, "blacklist", lang)
               for text in said):
            return True
        required = self._phrases(name, "required", lang)
        return bool(required) and not own_line and not any(
            f" {phrase} " in text for phrase in required for text in said)

    def room(self, said: str | None, lang: str) -> str | None:
        """The room a slot names, or None when it names none (`slots.room`)."""
        return values.room(said, lang, self._sonos_words(lang))

    @staticmethod
    def _phrasings(data: dict) -> list[str]:
        """Every wording of the sentence a message carries, what was said first.

        OVOS keeps what was said in `utterances` and hands the sentence it matched, in lower
        case, as `utterance`.
        """
        said = data.get("utterances")
        said = [said] if isinstance(said, str) else said if isinstance(said, (list, tuple)) else []
        return list(dict.fromkeys(text.strip() for text in (*said, data.get("utterance"))
                                  if isinstance(text, str) and text.strip()))

    def _own_reading(self, phrasings: list[str], lang: str) -> Read | None:
        """The sentence as one of the skill's own lines, with each slot as it was said.

        The first wording a line reads gives the intent. OVOS also carries a tidied wording with
        every sign set apart ("AC / DC", "Hey Ya !"), sometimes before what was said: of two
        wordings the same line reads with the same words in every slot, the one written in fewer
        pieces is what was said, and gives the values.
        """
        locales = self.locale_resources.matching_langs(lang)
        best: Read | None = None
        spaces = 0
        for said in phrasings:
            read = self.own_lines().read(said, locales)
            if read is None or read.intent not in INTENTS:
                continue
            if best is None or (
                    read.intent == best.intent and read.slots.keys() == best.slots.keys()
                    and all(fold_words(read.slots[key]) == fold_words(best.slots[key])
                            for key in read.slots)
                    and len(said.split()) < spaces):
                best, spaces = read, len(said.split())
        return best

    def _read(self, name: str, message: Any, lang: str) -> tuple[str, Said]:
        """The intent and the slots of the sentence in `message`.

        A sentence that is one of this skill's own lines from end to end is read from that line:
        its intent wins over the one the pipeline named, and its slots are what was said, letter
        for letter. Any other sentence (a paraphrase a stage matched) keeps the pipeline's intent
        and the slots the pipeline extracted, each put back in the letters it was said in.
        Raises `_NotOurs` for a sentence the intent's word lists keep away (`_kept_away`).
        """
        data = getattr(message, "data", None)
        data = data if isinstance(data, dict) else {}
        phrasings = self._phrasings(data)
        plainer: dict[str, str] | None = None
        read = self._own_reading(phrasings, lang)
        if read is not None:
            if read.intent != name:
                LOG.info("sonos: %s read as %s from the skill's own lines", name, read.intent)
            name, slots, plainer = read.intent, dict(read.slots), read.plainer
        else:
            slots = {key: values.as_said(value, phrasings) for key, value in data.items()
                     if isinstance(value, str) and key not in ("utterance", "lang")
                     and ":" not in key and value.strip()}
            if "groupspeaker" in slots:  # how some engines spell a slot name with an underscore
                slots.setdefault("group_speaker", slots.pop("groupspeaker"))
        if name in INTENTS and self._kept_away(name, phrasings, lang, own_line=read is not None):
            raise _NotOurs(name)
        names = INTENTS[name].names if name in INTENTS else ()
        if names:
            services = self._services(lang)
            slots = values.peel_service(slots, lang, services, names)
            plainer = values.peel_service(plainer, lang, services, names) if plainer else None
        return name, self._said(slots, lang, self._said(plainer, lang) if plainer else None)

    def _said(self, slots: dict[str, str], lang: str, plainer: Said | None = None) -> Said:
        """What a set of slots asks for: each name as it was said, and the rooms they name."""
        named = {key: values.name(value) for key, value in slots.items() if values.name(value)}
        return Said(named, self.room(slots.get("speaker"), lang),
                    self.room(slots.get("group_speaker"), lang), lang, plainer)

    # -- whose sentence it is -----------------------------------------------------------------

    def _ours(self, message: Any, intent: Intent, said: Said, lang: str) -> bool:
        """Whether this skill answers the sentence. Read from the router's stamp only.

        False hands the sentence back: the household has no Sonos link (or the router says nothing
        about the device); its Music Assistant link is online and the sentence, without saying
        Sonos, starts music, skips a track or names no room (see the module's first lines); or it
        is a volume or mute sentence that names neither a room nor Sonos.
        """
        context = self.context_of(message)
        if link_state(context, CONNECTOR) not in LINKED:
            return False
        if self.names_sonos(self.utterance(message), lang):
            return True
        if link_state(context, MUSIC_ASSISTANT) == "online" and not intent.sonos_only and (
                intent.music_assistant_too or (said.room is None and said.other is None)):
            return False
        return not (intent.device_volume and said.room is None)

    def handle_intent(self, name: str, message: Any) -> None:
        """Answer one sentence that matched the intent file `name`, or hand it back."""
        lang = self.lang_of(message)
        try:
            name, said = self._read(name, message, lang)
            ours = self._ours(message, INTENTS[name], said, lang)
        except _NotOurs:
            ours = False
        except Exception:
            LOG.warning("sonos: could not decide whose sentence this is", exc_info=True)
            ours = False
        if not ours or not self._answer(name, said, message, lang):
            self.pass_on(message)

    def pass_on(self, message: Any) -> bool:
        """Hand the sentence back to the other skills as it was said.

        A stage gives a handler the sentence in lower case; handed back that way, the next skill
        would search for "rumours" and say it so. The wording that was said is in `utterances`.
        """
        data = getattr(message, "data", None)
        if isinstance(data, dict) and isinstance(data.get("utterance"), str):
            said = values.as_said(data["utterance"], self._phrasings(data))
            if said != data["utterance"]:
                try:
                    message = message.forward(message.msg_type, {**data, "utterance": said})
                except Exception:
                    LOG.debug("sonos: handing the sentence back as the stage gave it", exc_info=True)
        return super().pass_on(message)

    # -- what no intent stage matched ---------------------------------------------------------

    def _claim(self, message: Any) -> tuple[str, Said] | None:
        """The intent and slots of a sentence no stage matched, when it is this skill's to answer.

        Only a sentence that is one of the skill's own lines from end to end, in a household
        whose Sonos link the router vouches for, and under the same rules as a matched intent
        (`_ours`). That covers the sentences another skill publishes and hands back, and a line
        the template engine scored too low because of a name it had never seen.
        """
        if link_state(self.context_of(message), CONNECTOR) not in LINKED:
            return None
        lang = self.lang_of(message)
        data = getattr(message, "data", None)
        if not isinstance(data, dict) or self._own_reading(self._phrasings(data), lang) is None:
            return None
        try:
            name, said = self._read("", message, lang)
        except _NotOurs:
            return None
        if any(len(room.split()) > MAX_ROOM_WORDS for room in (said.room, said.other) if room):
            return None
        return (name, said) if self._ours(message, INTENTS[name], said, lang) else None

    def can_answer(self, message: Any) -> bool:
        """Whether the fallback stage should give this sentence to the skill. In memory only."""
        try:
            return self._claim(message) is not None
        except Exception:
            LOG.warning("sonos: could not read a sentence for the fallback", exc_info=True)
            return False

    def handle_fallback(self, message: Any) -> bool:
        """Answer a sentence no intent stage matched; False leaves it to the next skill."""
        try:
            claim = self._claim(message)
        except Exception:
            LOG.warning("sonos: could not read a sentence for the fallback", exc_info=True)
            return False
        return claim is not None and self._answer(*claim, message, self.lang_of(message))

    # -- asking the home ----------------------------------------------------------------------

    def _answer(self, name: str, said: Said, message: Any, lang: str) -> bool:
        """Send the request of a sentence that is ours and say what came back.

        False when the sentence lacks what the request needs (no title after "play"): nothing
        was said, and another skill may know what was meant.
        """
        intent = INTENTS[name]
        if link_state(self.context_of(message), CONNECTOR) != "online":
            self.say(message, ("link.offline",), lang=lang)
            return True
        try:
            act = intent.build(said)
        except _NotOurs:
            return False
        except InvalidArgument:
            if name == "sonos.volume.set.intent":
                self.say(message, ("error.volume",), {"volume": said.slot("volume")}, lang=lang)
            else:
                self.say(message, ("music.failed",), lang=lang)
            return True
        outcome = self.link().ask(message, act.verb, act.args, lang=lang)
        if said.plainer is not None:
            # "Stand by Me" was asked for as the song "Stand" by "Me" and the home has no such
            # song, or "Walking on Sunshine" as the song "Walking" in a room called "Sunshine":
            # ask once more for the whole title before saying what was not found.
            try:
                again = intent.build(said.plainer)
            except (_NotOurs, InvalidArgument):
                again = None
            if again is not None and self._ask_again(outcome, act, again):
                act = again
                outcome = self.link().ask(message, act.verb, act.args, lang=lang)
        self.speak_outcome(message, act, outcome, lang, artist_only=intent.artist_only)
        return True

    @staticmethod
    def _ask_again(outcome: Outcome, asked: Action, plainer: Action) -> bool:
        """Whether the plainer reading of the sentence is worth a second request.

        Only after the home answered that nothing was done for want of a name: nothing by that
        title, or, when the plainer reading names another room or none, no such room.
        """
        answer = outcome.answer
        if (outcome.kind != ANSWER or answer is None or outcome.hub_error is not None
                or plainer.args == asked.args):
            return False
        said = {answer.get("speech_key"), answer.get("error_code")}
        if said & {"music_not_found", "not_found"}:
            return True
        return (bool(said & {"music_player_unavailable", "player_unavailable"})
                and plainer.args.get("target") != asked.args.get("target"))

    # -- saying what happened -----------------------------------------------------------------

    def _needs(self, dialog: str, lang: str) -> set[str] | None:
        """The placeholders the lines of `dialog` need in `lang`, or None when no locale has it."""
        lines = self.locale_resources.dialog_lines(dialog, lang)
        if not lines:
            return None
        return set().union(*(_placeholders(line) for line in lines))

    def say(self, message: Any, dialogs: tuple[str, ...], data: dict | None = None, *,
            lang: str, claimed: bool = False) -> str | None:
        """Say the first of `dialogs` whose placeholders `data` can fill. Returns its name.

        Every text value is somebody else's word (a title, a room, a service name) and goes
        through the kit's cleaner before it is placed in the sentence; a value that cleans to
        nothing counts as absent, so the plainer line is said instead of a sentence with a hole.
        """
        values: dict[str, Any] = {}
        for key, value in (data or {}).items():
            if isinstance(value, bool) or value is None:
                continue
            if isinstance(value, int):
                values[key] = value
            elif isinstance(value, str) and (cleaned := outside(value, lang)):
                values[key] = cleaned
        for dialog in dialogs:
            needs = self._needs(dialog, lang)
            if needs is None or not needs <= values.keys():
                continue
            self.speak_to(message, self.dialog(dialog, lang, values), lang=lang,
                          meta={CLAIMED_META_KEY: True} if claimed else None)
            return dialog
        LOG.warning("sonos: no dialog of %s could be said", dialogs)
        return None

    def speak_outcome(self, message: Any, act: Action, outcome: Outcome, lang: str, *,
                      artist_only: bool = False) -> bool:
        """Say how a request ended. True when it was a success at home."""
        if outcome.kind != ANSWER or outcome.answer is None:
            # Nothing routed it: the hub's own router is out of reach, not the person's home.
            self.say(message, ("hub.unreachable" if outcome.kind == UNROUTED else "link.timeout",),
                     lang=lang)
            return False
        hub = outcome.hub_error
        if hub is not None:
            lost = hub == "agent_unavailable" and outcome.delivered and act.mutating
            # Sent home and then the link dropped: it may well have worked, so never "offline".
            self.say(message, ("link.lost" if lost else HUB_DIALOGS.get(hub, "music.failed"),),
                     lang=lang)
            return False
        answer = outcome.answer
        if answer.get("origin") == "hub":  # a hub error this skill does not know yet
            self.say(message, ("music.failed",), lang=lang)
            return False
        return self.speak_answer(message, act, answer, lang, artist_only=artist_only)

    def speak_answer(self, message: Any, act: Action, answer: dict, lang: str, *,
                     artist_only: bool = False) -> bool:
        """Say the bridge's answer key in the person's language. True for a success."""
        ok = answer.get("response_type") in ("action_done", "query_answer")
        key = answer.get("speech_key")
        key = key if isinstance(key, str) else ""
        data = self._data(act, answer, key)
        if ok and act.verb in ("targets", "sources"):
            return self._speak_list(message, act, answer, data, lang)
        dialogs = ANSWERS.get(key)
        if dialogs is None and ok:
            dialogs = ("done",)  # a success whose key this version does not know is still a success
        elif dialogs is None:
            code = answer.get("error_code")
            dialogs = ERROR_CODES.get(code if isinstance(code, str) else "", ("music.failed",))
        if dialogs is ANSWERS["music_not_found"]:
            media = act.media
            typed = NOT_FOUND.get((media.get("type", ""), bool(media.get("artist"))))
            if typed is not None:
                data.setdefault("artist", media.get("artist"))
                dialogs = (typed, *dialogs)
        if artist_only and key.startswith(("music_now_playing", "music_now_paused")):
            dialogs = ("music.artist.room", "music.artist", "music.artist.unknown")
        self.say(message, dialogs, data, lang=lang, claimed=ok)
        return ok

    @staticmethod
    def _data(act: Action, answer: dict, key: str) -> dict:
        """The answer's placeholders, plus what it left out and the request itself knows."""
        raw = answer.get("placeholders")
        data = dict(raw) if isinstance(raw, dict) else {}
        for name, (low, high) in _NUMBERS.items():
            value = data.get(name)
            if key == "sonos_speech_level" and name == "level":
                high = 4
            if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
                data.pop(name, None)  # not a number in range: the plainer line is said
        media = act.media
        for name in ("query", "provider"):
            if not data.get(name) and media.get(name):
                data[name] = media[name]
        if not data.get("title") and data.get("query") and key.startswith("music_queued"):
            data["title"] = data["query"]
        named = act.named
        if not data.get("player") and len(named) == 1 and key not in _PLAYER_FROM_ANSWER_ONLY:
            data["player"] = named[0]  # one room was said: that is the one the answer is about
        return data

    def _speak_list(self, message: Any, act: Action, answer: dict, data: dict, lang: str) -> bool:
        """Say the household's rooms (`targets`) or music services (`sources`), by name."""
        raw = answer.get("items")
        items = [item for item in (raw if isinstance(raw, list) else [])[:MAX_ITEMS]
                 if isinstance(item, dict) and item.get("available", True) is not False]
        if act.verb == "targets" and any(item.get("kind") == "player" for item in items):
            items = [item for item in items if item.get("kind") == "player"]
        names = [name for name in (outside(item.get("name"), lang) for item in items) if name]
        names = list(dict.fromkeys(names))
        prefix = "music.targets" if act.verb == "targets" else "music.sources"
        if not names:
            self.say(message, (f"{prefix}.none",), lang=lang, claimed=True)
            return True
        # The names are already cleaned one by one; cleaning the joined list again would cut it.
        said = self.dialog(prefix, lang, {"count": len(names), "names": spoken_list(names, lang)})
        self.speak_to(message, said, lang=lang, meta={CLAIMED_META_KEY: True})
        return True


__all__ = ["ANSWERS", "ERROR_CODES", "HUB_DIALOGS", "INTENTS", "NOT_FOUND", "Intent", "Said",
           "SonosSkill", "__version__", "outside", "spoken_list"]
