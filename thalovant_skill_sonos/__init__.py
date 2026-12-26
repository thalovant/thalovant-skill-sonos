"""Control a household's Sonos speakers by voice from any Thalovant device, on a shared hub.

Someone says "play the album Rumours in the kitchen" to a Thalovant device. This skill turns the
sentence into one verb of the hub's ``sonos`` connector and hands it to the hub's home router,
which sends it to the home bridge of the household whose device spoke. The bridge talks to the
speakers on its own network and answers with a key; this skill says that key in the person's
language. There is no Sonos code here and nothing reaches a home network from the hub.

A hub serves many households at once, so the skill holds nothing about any of them: no speaker
list, no room name, no default service, no volume limit, no token. Those live on each household's
bridge. The only state is the table of requests in flight, keyed by request id, and SkillKit
keeps it: the send-and-wait is `thalovant_skillkit.connector.ConnectorLink`, the one client of
the hub's home router. What is this skill's own is which verb a sentence asks for (`verbs`) and
which line says how a request ended (`ANSWERS`, `HUB_DIALOGS`, `UNANSWERED`).

Who answers a sentence (`SonosSkill._ours`), read from the router's stamp and from nothing else:

- the household has no Sonos link, or the router says nothing about this device: the sentence is
  handed back to the other skills, silently (`pass_on`);
- a sentence that names neither a room nor Sonos and that another skill plausibly owns is handed
  back: a volume or mute sentence (the volume of the device that heard it is the Volume skill's),
  a status light, buttons, a battery, bass, treble, loudness, a subwoofer, surround speakers or a
  line-in (`Intent.needs_room`), and a jump inside a title that names no music either ("skip
  forward 30 seconds" is the screen's, `Intent.needs_music`);
- the household's Music Assistant link is online and the sentence does not say "Sonos": a
  sentence that starts music, skips a track, queues a title or moves the music, and any sentence
  that names no room, is the Music Assistant skill's when that skill has a line for it. The hub's
  intent stages are asked, without running anything, whether another skill would take the
  sentence (`SonosSkill._wanted_elsewhere`): if one would, the sentence is handed back, so
  "pause the music" and "play the album Rumours in the kitchen" are answered there; if none
  would, it is answered here, because handed back it reached nobody. What names a room and is
  not Music Assistant's to answer (its volume, mute, pause, grouping, what plays there) is kept
  without asking, and so is what no other music skill has a sentence for (night sound, speech
  enhancement, the TV input, a sleep timer, a jump inside the title that plays, "what is this
  speaker");
- the Sonos link is offline: the skill says the home's Sonos is not reachable;
- otherwise the request is sent, and the answer is spoken.

People who want direct control of speakers on the same network as a plain OVOS device should use
the original skill, https://github.com/smartgic/skill-sonos-controller.
"""
from __future__ import annotations

import logging
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from string import Formatter
from typing import Any

from ovos_workshop.skills import ovos as _core
from thalovant_skillkit.connector import (
    ANSWER,
    BUSY,
    CLOSED,
    HUB_ERROR,
    TIMEOUT,
    UNROUTED,
    ConnectorLink,
    Outcome,
)
from thalovant_skillkit.device import LINKED, link_state
from thalovant_skillkit.safety import speakable
from thalovant_skillkit.skill import ThalovantFallbackSkill
from thalovant_skillkit.text import fold, fold_words

from thalovant_skill_sonos import slots as values
from thalovant_skill_sonos import verbs
from thalovant_skill_sonos.lines import OwnLines, Read
from thalovant_skill_sonos.verbs import CONNECTOR, Action, InvalidArgument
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

#: A word of a `.blacklist` list that says when something happened ("a moment ago"), by language,
#: with the words a room's name follows. Where the word directly follows one of them it is a
#: room's name and not a time: nobody says when as "in ago" or "on the ago", and a time keeps the
#: word before it ("two days ago", "ages ago", "three songs ago").
TIME_WORDS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "en": (("ago",), ("in", "on", "in the", "on the")),
}

#: Volume steps, as the original skill had them: "volume up" and "louder".
VOLUME_STEP, LARGE_VOLUME_STEP = 10, 30
#: How far "more bass" or "less treble" moves a setting that goes from -10 to 10.
TONE_STEP = 2

#: The bus topics of the core's read-only question "which intent would this sentence match?".
PROBE, PROBE_REPLY = "intent.service.intent.get", "intent.service.intent.reply"
#: The stages asked that question, by a part of their name: the ones that match an intent of a
#: skill. The fallback stage is left out: a sentence one of this skill's lines matched at an intent
#: stage comes before any skill's fallback in the pipeline's own order, and beside six other
#: skills of a hub the only fallbacks that claimed such a sentence were wrong about it ("turn on
#: shuffle mode", claimed for a home device). So is a stage that holds a conversation, stops what
#: plays or answers anything at all.
PROBE_STAGES = ("padatious", "adapt", "m2v")
#: How long the core may take to say so, and how long the question is not asked again after it
#: said nothing at all (a core that does not know the topic).
PROBE_SECONDS, PROBE_REST_SECONDS = 1.0, 300.0
#: The context key that ties a reply to its question.
PROBE_KEY = "sonos_probe"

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
    #: The music, or what plays it, was said where a room goes ("mute the music player").
    music: bool = False
    #: The whole sentence, for the few lines that hold a value in words and not in a slot.
    text: str = ""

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
    #: Starting music, skipping a track, queueing a title, moving the music: with Music Assistant
    #: online these are its sentences, with a room or without one, unless "Sonos" is said or its
    #: skill has no line for the sentence.
    music_assistant_too: bool = False
    #: Something other things in a home have too (a light, buttons, a battery, bass): without a
    #: room and without the word Sonos the sentence is another skill's.
    needs_room: bool = False
    #: A jump inside a title: without a room, the word Sonos or a word for the music ("in this
    #: song") it is the screen's.
    needs_music: bool = False
    #: The dialog that says a spoken number cannot be used (`InvalidArgument`).
    invalid: str = "music.failed"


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


def _sleep(said: Said) -> Action:
    """A sleep timer for the minutes or the hours that were said."""
    worded = None
    if not said.slot("minutes") and not said.slot("hours"):
        worded = values.worded_minutes(said.text, said.lang)  # « d'une demi-heure »: no slot
    minutes = worded or values.minutes(said.slot("minutes"), said.slot("hours"), said.lang)
    if minutes < 1:
        raise InvalidArgument("a sleep timer lasts one minute at least")
    return verbs.sleep_timer(minutes, said.room)


def _seek(direction: str) -> Intent:
    """A jump forward or back inside the title that plays."""
    def build(said: Said) -> Action:
        """`seek` by the seconds or minutes that were said; the home takes 30 seconds for none."""
        return verbs.seek(direction, said.room, values.seconds(
            said.slot("seconds"), said.slot("minutes"), said.lang))
    # No other music skill of a hub has a sentence for it: with Music Assistant online it stays here.
    return Intent(build, sonos_only=True, needs_music=True, invalid="error.seek")


def _tone(setting: str, step: int | None = None) -> Intent:
    """Bass or treble: set to the level that was said, or moved by `step`."""
    def build(said: Said) -> Action:
        """`tone` for one room."""
        if step is not None:
            return verbs.tone(setting, step, said.room, relative=True)
        return verbs.tone(setting, values.whole(said.needed("level"), said.lang, -verbs.MAX_TONE,
                                                verbs.MAX_TONE), said.room)
    return Intent(build, sonos_only=True, needs_room=True, invalid="error.tone")


def _sound(setting: str, on: bool, *, needs_room: bool = True) -> Intent:
    """Loudness, crossfade, the subwoofer or the surround speakers, on or off."""
    return Intent(lambda said: verbs.sound_option(setting, on, said.room), sonos_only=True,
                  needs_room=needs_room)


def _device(setting: str, on: bool) -> Intent:
    """A speaker's status light or its buttons, on or off."""
    return Intent(lambda said: verbs.device_option(setting, on, said.room), sonos_only=True,
                  needs_room=True)


def _queue(place: str) -> Intent:
    """A title put in the queue: after the one that plays (`next`) or at the end (`add`)."""
    def build(said: Said) -> Action:
        """`play_media` with its place in the queue; the kind only when the sentence said one."""
        for kind in ("track", "album", "playlist"):
            if said.slot(kind):
                return verbs.play(said.slot(kind), kind, said.room, enqueue=place)
        return verbs.play(said.needed("query"), None, said.room, enqueue=place)
    return Intent(build, music_assistant_too=True)


def _speech_level(said: Said) -> Action:
    """Speech enhancement at a level, for the soundbars that have levels."""
    return verbs.home_theater("speech_on", said.room,
                              values.whole(said.needed("level"), said.lang, 0, 4))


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
    "sonos.repeat.one.intent": Intent(lambda said: verbs.repeat("one", said.room)),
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
        device_volume=True, invalid="error.volume"),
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
    # -- round 2 -----------------------------------------------------------------------------
    "sonos.speech.level.intent": Intent(_speech_level, sonos_only=True,
                                        invalid="error.speech_level"),
    "sonos.sleep.set.intent": Intent(_sleep, sonos_only=True, invalid="error.sleep"),
    "sonos.sleep.after.intent": Intent(_sleep, sonos_only=True, invalid="error.sleep"),
    "sonos.sleep.cancel.intent": Intent(lambda said: verbs.sleep_timer(0, said.room),
                                        sonos_only=True),
    "sonos.sleep.status.intent": Intent(lambda said: verbs.sleep_timer_status(said.room),
                                        sonos_only=True),
    "sonos.transfer.intent": Intent(lambda said: verbs.transfer(said.room, said.other),
                                    music_assistant_too=True),
    "sonos.seek.forward.intent": _seek("forward"),
    "sonos.seek.back.intent": _seek("back"),
    "sonos.seek.restart.intent": Intent(lambda said: verbs.seek("restart", said.room)),
    "sonos.bass.set.intent": _tone("bass"),
    "sonos.bass.up.intent": _tone("bass", TONE_STEP),
    "sonos.bass.down.intent": _tone("bass", -TONE_STEP),
    "sonos.treble.set.intent": _tone("treble"),
    "sonos.treble.up.intent": _tone("treble", TONE_STEP),
    "sonos.treble.down.intent": _tone("treble", -TONE_STEP),
    "sonos.loudness.on.intent": _sound("loudness", True),
    "sonos.loudness.off.intent": _sound("loudness", False),
    "sonos.crossfade.on.intent": _sound("crossfade", True, needs_room=False),
    "sonos.crossfade.off.intent": _sound("crossfade", False, needs_room=False),
    "sonos.subwoofer.on.intent": _sound("subwoofer", True),
    "sonos.subwoofer.off.intent": _sound("subwoofer", False),
    "sonos.surround.on.intent": _sound("surround", True),
    "sonos.surround.off.intent": _sound("surround", False),
    "sonos.light.on.intent": _device("status_light", True),
    "sonos.light.off.intent": _device("status_light", False),
    "sonos.buttons.unlock.intent": _device("buttons", True),
    "sonos.buttons.lock.intent": _device("buttons", False),
    "sonos.queue.next.up.intent": Intent(lambda said: verbs.queue_next_up(said.room)),
    "sonos.queue.clear.intent": Intent(lambda said: verbs.queue_clear(said.room)),
    "sonos.queue.add.intent": _queue("add"),
    "sonos.queue.next.intent": _queue("next"),
    "sonos.line.in.intent": Intent(lambda said: verbs.line_in(said.room, said.other),
                                   sonos_only=True, needs_room=True),
    "sonos.battery.intent": Intent(lambda said: verbs.battery(said.room), sonos_only=True,
                                   needs_room=True),
}


def _switch(stem: str) -> tuple[str, str]:
    """The two dialogs of an answer that names a room or does not."""
    return f"{stem}.room", stem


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
    # -- round 2 -----------------------------------------------------------------------------
    "music_transferred": _switch("music.transferred"),
    "sonos_sleep_set": (*_switch("sonos.sleep_set"), "sonos.sleep_set.plain"),
    "sonos_sleep_cancelled": _switch("sonos.sleep_cancelled"),
    "sonos_sleep_remaining": (*_switch("sonos.sleep_remaining"), "sonos.sleep_remaining.plain"),
    "sonos_sleep_none": _switch("sonos.sleep_none"),
    "sonos_seek_done": ("done",),
    "sonos_bass_set": (*_switch("sonos.bass_set"), "sonos.bass_set.plain"),
    "sonos_treble_set": (*_switch("sonos.treble_set"), "sonos.treble_set.plain"),
    "sonos_loudness_on": _switch("sonos.loudness_on"),
    "sonos_loudness_off": _switch("sonos.loudness_off"),
    "sonos_crossfade_on": _switch("sonos.crossfade_on"),
    "sonos_crossfade_off": _switch("sonos.crossfade_off"),
    "sonos_sub_on": _switch("sonos.sub_on"),
    "sonos_sub_off": _switch("sonos.sub_off"),
    "sonos_surround_on": _switch("sonos.surround_on"),
    "sonos_surround_off": _switch("sonos.surround_off"),
    "sonos_light_on": _switch("sonos.light_on"),
    "sonos_light_off": _switch("sonos.light_off"),
    "sonos_buttons_locked": _switch("sonos.buttons_locked"),
    "sonos_buttons_unlocked": _switch("sonos.buttons_unlocked"),
    "sonos_next_up": ("sonos.next_up.by.room", "sonos.next_up.by", "sonos.next_up.room",
                      "sonos.next_up", "music.failed"),
    "sonos_queue_empty": _switch("sonos.queue_empty"),
    "sonos_queue_cleared": _switch("sonos.queue_cleared"),
    "sonos_line_in": _switch("sonos.line_in"),
    "sonos_battery": (*_switch("sonos.battery"), "music.failed"),
    "sonos_battery_charging": (*_switch("sonos.battery_charging"), "sonos.battery_charging.plain"),
    "sonos_not_on_this_source": ("sonos.not_on_this_source", "sonos.not_on_this_source.plain"),
    "sonos_fixed_volume": ("sonos.fixed_volume", "sonos.fixed_volume.plain"),
    "sonos_no_subwoofer": ("sonos.no_subwoofer", "sonos.no_subwoofer.plain"),
    "sonos_no_line_in": ("sonos.no_line_in", "sonos.no_line_in.plain"),
    "sonos_no_battery": ("sonos.no_battery", "sonos.no_battery.plain"),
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

#: What a source refuses (`sonos_not_on_this_source`), said by what was asked: the request's
#: verb and value (none for a verb that has no value) to the lines tried first. A radio station
#: has no next song, no position to move in, no list of what comes next and nothing to repeat;
#: the key itself does not say which of these was refused, the request does. No line says that
#: something is playing: the home answers the same for a room that is stopped with a station
#: loaded. It is the source the room is set to that refuses, and the lines say so.
NOT_ON_SOURCE: dict[tuple[str, str], tuple[str, str]] = {
    ("playback", "next"): ("sonos.not_on_this_source.skip", "sonos.not_on_this_source.skip.plain"),
    ("playback", "previous"): ("sonos.not_on_this_source.skip",
                               "sonos.not_on_this_source.skip.plain"),
    ("seek", "forward"): ("sonos.not_on_this_source.seek", "sonos.not_on_this_source.seek.plain"),
    ("seek", "back"): ("sonos.not_on_this_source.seek", "sonos.not_on_this_source.seek.plain"),
    ("seek", "restart"): ("sonos.not_on_this_source.seek", "sonos.not_on_this_source.seek.plain"),
    ("queue_next_up", ""): ("sonos.not_on_this_source.next_up",
                            "sonos.not_on_this_source.next_up.plain"),
    ("repeat", "one"): ("sonos.not_on_this_source.repeat", "sonos.not_on_this_source.repeat.plain"),
    ("repeat", "all"): ("sonos.not_on_this_source.repeat", "sonos.not_on_this_source.repeat.plain"),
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

#: A request the home did not answer and the router did not refuse, by how it ended
#: (`Outcome.kind`), to the line that says so.
UNANSWERED: dict[str, str] = {
    # Nothing routed it: the hub's own router is out of reach, not the person's home.
    UNROUTED: "hub.unreachable",
    TIMEOUT: "link.timeout",
    # The skill was unloaded while the request waited. The request may have been carried out, and
    # the person hears the line they heard before SkillKit told this case apart from a timeout.
    CLOSED: "link.timeout",
    # Not sent: this hub's skill already has as many requests waiting as its link allows.
    BUSY: "error.busy",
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
_NUMBERS = {"level": (0, 100), "count": (0, MAX_ITEMS), "minutes": (0, verbs.MAX_SLEEP_MINUTES),
            "percent": (0, 100)}
#: The answers whose number has a range of its own.
_KEY_NUMBERS: dict[str, dict[str, tuple[int, int]]] = {
    "sonos_speech_level": {"level": (0, 4)},
    "sonos_bass_set": {"level": (-verbs.MAX_TONE, verbs.MAX_TONE)},
    "sonos_treble_set": {"level": (-verbs.MAX_TONE, verbs.MAX_TONE)},
    "sonos_sleep_set": {"minutes": (1, verbs.MAX_SLEEP_MINUTES)},
}


#: The answers that have another form for some numbers, and those forms (`_form`).
FORMS: dict[str, tuple[str, ...]] = {
    "sonos_sleep_set": ("one",), "sonos_sleep_remaining": ("one", "soon"),
    "sonos_bass_set": ("minus",), "sonos_treble_set": ("minus",),
}


def _form(key: str, data: dict) -> str:
    """The form of an answer its number asks for, or "" for the usual one. May change `data`.

    One minute is not said "1 minutes" (`one`); no whole minute left is "less than a minute"
    (`soon`); a level below zero is said "minus 3" with the dialog's own word, never as a sign a
    voice may skip (`minus`, and the number without its sign).
    """
    forms = FORMS.get(key, ())
    form = {1: "one", 0: "soon"}.get(data.get("minutes"), "")
    if form in forms:
        return form
    if "minus" in forms and isinstance(data.get("level"), int) and data["level"] < 0:
        data["level"] = -data["level"]
        return "minus"
    return ""


def _in_form(dialogs: tuple[str, ...], form: str) -> tuple[str, ...]:
    """`dialogs` in one form: "sonos.sleep_set.room" in the form `one` is
    "sonos.sleep_set.one.room". The last dialog of a row needs no number and is kept as it is."""
    if not form:
        return dialogs
    shaped = [f"{name[:-5]}.{form}.room" if name.endswith(".room") else f"{name}.{form}"
              for name in dialogs[:-1]]
    return (*shaped, dialogs[-1])


def _placeholders(template: str) -> set[str]:
    """The `{names}` a dialog line needs filled."""
    try:
        return {name for _, name, _, _ in Formatter().parse(template) if name}
    except ValueError:
        return set()


def hub_dialog(outcome: Outcome, act: Action) -> str:
    """The line for an answer the router gave itself (`Outcome.kind` is `HUB_ERROR`).

    The router's own answers are errors with a code. One that is no error, or whose code this
    version has no line for, is said as a plain failure.
    """
    answer = outcome.answer or {}
    code = outcome.hub_error if answer.get("response_type") == "error" else None
    if code == "agent_unavailable" and outcome.delivered and act.mutating:
        # Sent home and then the link dropped: it may well have worked, so never "offline".
        return "link.lost"
    return HUB_DIALOGS.get(code or "", "music.failed")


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


def registered_line(counts: dict[str, int], intents: int) -> str:
    """The one line a hub's log gets about the languages the skill has sentences in.

    `counts` maps each language of the hub to the number of intents registered for it.
    """
    have = sorted(lang for lang, count in counts.items() if count)
    without = sorted(lang for lang, count in counts.items() if not count)
    parts = [f"{lang} ({counts[lang]} of {intents}{' intents' if place == 0 else ''})"
             for place, lang in enumerate(have)]
    line = "sonos: sentences registered for " + (", ".join(parts) if parts else "no language of this hub")
    return line + (f"; none for {', '.join(without)}" if without else "")


class SonosSkill(ThalovantFallbackSkill):
    """Voice control of a household's Sonos through the hub's home router."""

    #: The rung in the hub's fallback ladder. The claim is narrow (one of this skill's own lines,
    #: from end to end, said in a household with a Sonos link), so it is asked early in the band.
    FALLBACK_PRIORITY = 91

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Set up what must exist before OVOS binds the skill to a bus."""
        #: The skill's one line to the hub's router, made in `initialize` and closed with the skill.
        self.home: ConnectorLink | None = None
        self._own_lines: OwnLines | None = None
        #: (intent, "required" or "blacklist", language) -> the phrases of that locale file.
        self._phrase_files: dict[tuple[str, str, str], tuple[str, ...]] = {}
        #: The clock time before which the core is not asked who else would take a sentence.
        self._probe_rest = 0.0
        #: The languages one registration is made for, on the thread that makes it (`_only`).
        self._registering = threading.local()
        super().__init__(*args, **kwargs)

    @property
    def native_langs(self) -> list[str]:
        """The hub's languages; during one registration, those that have the file (`_only`)."""
        narrowed = getattr(getattr(self, "_registering", None), "langs", None)
        return list(narrowed) if narrowed is not None else super().native_langs

    @contextmanager
    def _only(self, langs: list[str]) -> Iterator[None]:
        """Make the core register what is registered inside for `langs` and no other language.

        The core registers a file for every language of the hub: it writes an error for a
        language the skill has no locale for and a warning for a file that holds comments only.
        Both are true of every hub that runs a language nobody wrote the sentences in, for
        every intent, at every load. Only the thread that registers sees the shorter list.
        """
        self._registering.langs = list(langs)
        try:
            yield
        finally:
            self._registering.langs = None

    def _langs_with(self, kind: str, name: str) -> list[str] | None:
        """The hub's languages whose locale holds the file `name` with at least one line.

        Found and read the way the core does when it registers the file, so that a language is
        left out here exactly when the core would have had nothing to register for it. None
        when the core's reader is not where this was written for: the file is then registered
        for every language, as the core does by itself.
        """
        find, read = getattr(_core, "ResourceFile", None), getattr(_core, "read_resource_file", None)
        if find is None or read is None:
            return None
        found = []
        for lang in self.native_langs:
            try:
                path = find(getattr(self.load_lang(self.res_dir, lang).types, kind), name).file_path
                if path is not None and any(isinstance(line, str) and line.strip()
                                            for line in read(Path(str(path)))):
                    found.append(lang)
            except Exception:
                LOG.debug("sonos: could not read %s for %s", name, lang, exc_info=True)
                return None
        return found

    def initialize(self) -> None:
        """Listen for the router's answers, then register the fallback and every intent file.

        The link is SkillKit's, with its waits and its cap on requests waiting at once, and it
        is closed when the skill is unloaded (`ConnectorLink.for_skill`). It is made before
        anything is registered, so that no sentence arrives before it.

        An intent is registered for the languages that have a sentence for it, and one line
        says which those are.
        """
        if self.home is None or self.home.closed:
            self.home = ConnectorLink.for_skill(self)
        super().initialize()
        counts = dict.fromkeys(self.native_langs, 0)
        for name in INTENTS:
            langs = self._langs_with("intent", name)
            if langs is None:
                self.register_intent_file(name, self._handler(name))
                continue
            for lang in langs:
                counts[lang] += 1
            if langs:
                with self._only(langs):
                    self.register_intent_file(name, self._handler(name))
            else:
                LOG.debug("sonos: no language of this hub has a sentence for %s", name)
        langs = self._langs_with("entity", "service")
        if langs is None:
            self.register_entity_file("service.entity")
        elif langs:
            with self._only(langs):
                self.register_entity_file("service.entity")
        self.log.info(registered_line(counts, len(INTENTS)))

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
               for text in map(lambda text: self._rooms_named_like_a_time_left_out(text, lang), said)):
            return True
        required = self._phrases(name, "required", lang)
        return bool(required) and not own_line and not any(
            f" {phrase} " in text for phrase in required for text in said)

    @staticmethod
    def _rooms_named_like_a_time_left_out(text: str, lang: str) -> str:
        """`text` (folded, a space at each end) without a time word that stands where a room's
        name does (`TIME_WORDS`): "skip the song in the ago room" is about a room called Ago, and
        "skipped the song in the kitchen a moment ago" still says when."""
        words, before = TIME_WORDS.get(lang.split("-")[0].lower(), ((), ()))
        for word in words:
            for lead in before:
                text = text.replace(f" {lead} {word} ", f" {lead} ")
        return text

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
        text = phrasings[0] if phrasings else ""
        return name, self._said(slots, lang, self._said(plainer, lang, text=text) if plainer else None,
                                text=text)

    def _said(self, slots: dict[str, str], lang: str, plainer: Said | None = None, *,
              text: str = "") -> Said:
        """What a set of slots asks for: each name as it was said, and the rooms they name."""
        named = {key: values.name(value) for key, value in slots.items() if values.name(value)}
        return Said(named, self.room(slots.get("speaker"), lang),
                    self.room(slots.get("group_speaker"), lang), lang, plainer,
                    music=values.names_the_music(slots.get("speaker"), lang,
                                                 self._sonos_words(lang)), text=text)

    # -- whose sentence it is -----------------------------------------------------------------

    def _ours(self, message: Any, intent: Intent, said: Said, lang: str, *,
              last_resort: bool = False) -> bool:
        """Whether this skill answers the sentence. Read from the router's stamp, and for one
        case from the hub's own intent stages.

        False hands the sentence back: the household has no Sonos link (or the router says nothing
        about the device); the sentence names neither a room nor Sonos and is another skill's
        without one (`Intent.device_volume`, `needs_room`, `needs_music`); or the household's
        Music Assistant link is online and the sentence, without saying Sonos, starts music,
        skips a track or names no room, and another skill would take it (see the module's first
        lines). `last_resort` is a sentence no intent stage matched for any skill: nobody else
        would take it, so nothing is asked.
        """
        context = self.context_of(message)
        if link_state(context, CONNECTOR) not in LINKED:
            return False
        sentence = self.utterance(message)
        if self.names_sonos(sentence, lang):
            return True
        named = said.room is not None or said.other is not None
        if not named:
            if intent.needs_room or (intent.device_volume and not said.music):
                return False
            if intent.needs_music and not values.mentions_music(sentence, lang):
                return False
        if link_state(context, MUSIC_ASSISTANT) == "online" and not intent.sonos_only and (
                intent.music_assistant_too or not named):
            return last_resort or not self._wanted_elsewhere(message, lang)
        return True

    def _probe_stages(self, session: dict) -> list[str]:
        """The stages of the sentence's pipeline that are asked who else would take it."""
        pipeline = session.get("pipeline")
        if not isinstance(pipeline, list) or not pipeline:
            try:
                pipeline = (self.config_core.get("intents") or {}).get("pipeline")
            except Exception:  # noqa: BLE001 - no configuration: nothing is asked
                pipeline = None
        return [stage for stage in pipeline or [] if isinstance(stage, str)
                and any(part in stage for part in PROBE_STAGES)]

    def _wanted_elsewhere(self, message: Any, lang: str) -> bool:
        """Whether another skill of the hub would take the sentence if it were handed back.

        The core is asked what the sentence matches (`intent.service.intent.get`, which runs no
        handler) in a session of its own that leaves this skill out, as a hand-back does, and
        keeps only the stages that match a skill's intent (`PROBE_STAGES`). True when
        another skill matches, and also when the question cannot be asked or gets no answer in
        `PROBE_SECONDS`: handing back is what the skill did before it could ask. A core that
        does not answer at all is not asked again for `PROBE_REST_SECONDS`.
        """
        bus = getattr(self, "bus", None)
        skill_id = getattr(self, "skill_id", "") or ""
        data = getattr(message, "data", None)
        phrasings = self._phrasings(data if isinstance(data, dict) else {})[:2]
        if bus is None or not skill_id or not phrasings or time.monotonic() < self._probe_rest:
            return True
        context = dict(self.context_of(message))
        session = context.get("session")
        session = dict(session) if isinstance(session, dict) else {}
        stages = self._probe_stages(session)
        if not stages:
            return True
        listed = session.get("blacklisted_skills")
        listed = [name for name in listed if isinstance(name, str)] if isinstance(listed, list) else []
        session["blacklisted_skills"] = list(dict.fromkeys([*listed, skill_id]))
        session["pipeline"] = stages
        # A session of its own: the person's session keeps its pipeline and its skills.
        session["session_id"] = f"{session.get('session_id') or 'default'}:{PROBE_KEY}"
        context["session"] = session
        for sentence in phrasings:
            asked = uuid.uuid4().hex
            replied = threading.Event()
            found: list[Any] = []

            def reply(answer: Any, asked: str = asked, found: list = found,
                      replied: threading.Event = replied) -> None:
                """Keep the core's answer to this question, and to no other."""
                if (getattr(answer, "context", None) or {}).get(PROBE_KEY) != asked:
                    return
                found.append((getattr(answer, "data", None) or {}).get("intent"))
                replied.set()

            bus.on(PROBE_REPLY, reply)
            try:
                from ovos_bus_client.message import Message

                bus.emit(Message(PROBE, {"utterance": sentence, "lang": lang},
                                 {**context, PROBE_KEY: asked}))
                if not replied.wait(PROBE_SECONDS):
                    self._probe_rest = time.monotonic() + PROBE_REST_SECONDS
                    LOG.warning("sonos: the core did not say who else would take a sentence")
                    return True
            except Exception:
                LOG.warning("sonos: could not ask who else would take a sentence", exc_info=True)
                return True
            finally:
                bus.remove(PROBE_REPLY, reply)
            match = found[0] if found else None
            if isinstance(match, dict) and match.get("skill_id") not in (None, "", skill_id):
                return True
        return False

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
        ours = self._ours(message, INTENTS[name], said, lang, last_resort=True)
        return (name, said) if ours else None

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
            # A number that cannot be used: say which numbers can, with the words that were said.
            self.say(message, (intent.invalid, "music.failed"), dict(said.slots), lang=lang)
            return True
        outcome = self._ask(message, act, lang)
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
                outcome = self._ask(message, act, lang)
        self.speak_outcome(message, act, outcome, lang, artist_only=intent.artist_only)
        return True

    def _ask(self, message: Any, act: Action, lang: str) -> Outcome:
        """Ask the Sonos of the household whose device said `message` for one action.

        The request is the action as `verbs` built and checked it, for the `sonos` connector, with
        the language of the sentence. Sending it and waiting for its answer is SkillKit's.
        """
        return self.home.ask(message, CONNECTOR, act.verb, act.args, lang=lang)

    @staticmethod
    def _ask_again(outcome: Outcome, asked: Action, plainer: Action) -> bool:
        """Whether the plainer reading of the sentence is worth a second request.

        Only after the home answered that nothing was done for want of a name: nothing by that
        title, or, when the plainer reading names another room or none, no such room.
        """
        answer = outcome.answer
        if outcome.kind != ANSWER or answer is None or plainer.args == asked.args:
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
        """Say how a request ended. True when it was a success at home.

        The home's answer is said by its key (`speak_answer`), the router's own by its code
        (`hub_dialog`), and a request neither of them answered by how it ended (`UNANSWERED`).
        """
        answer = outcome.answer
        if outcome.kind == ANSWER and answer is not None:
            return self.speak_answer(message, act, answer, lang, artist_only=artist_only)
        if outcome.kind == HUB_ERROR and answer is not None:
            self.say(message, (hub_dialog(outcome, act),), lang=lang)
            return False
        self.say(message, (UNANSWERED.get(outcome.kind, "link.timeout"),), lang=lang)
        return False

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
        if dialogs is not None:
            dialogs = _in_form(dialogs, _form(key, data))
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
        if key == "sonos_not_on_this_source":
            asked = act.args.get("value")
            dialogs = NOT_ON_SOURCE.get((act.verb, asked if isinstance(asked, str) else ""), dialogs)
        if artist_only and key.startswith(("music_now_playing", "music_now_paused")):
            dialogs = ("music.artist.room", "music.artist", "music.artist.unknown")
        self.say(message, dialogs, data, lang=lang, claimed=ok)
        return ok

    @staticmethod
    def _data(act: Action, answer: dict, key: str) -> dict:
        """The answer's placeholders, plus what it left out and the request itself knows."""
        raw = answer.get("placeholders")
        data = dict(raw) if isinstance(raw, dict) else {}
        for name, (low, high) in {**_NUMBERS, **_KEY_NUMBERS.get(key, {})}.items():
            value = data.get(name)
            if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
                data.pop(name, None)  # not a number in range: the plainer line is said
        media = act.media
        for name in ("query", "provider"):
            if not data.get(name) and media.get(name):
                data[name] = media[name]
        if not data.get("title") and data.get("query") and key.startswith("music_queued"):
            data["title"] = data["query"]
        named = act.named
        target = act.args.get("target")
        if (not data.get("player") and len(named) == 1 and isinstance(target, dict)
                and target.get("name") == named[0] and key not in _PLAYER_FROM_ANSWER_ONLY):
            # One room was said, as the room to act on: that is the one the answer is about.
            data["player"] = named[0]
        return data

    def _speak_list(self, message: Any, act: Action, answer: dict, data: dict, lang: str) -> bool:
        """Say the household's rooms (`targets`) or music services (`sources`), by name.

        Every item of `targets` is a room, whatever its `kind`: a room that leads a group of
        several rooms comes as a `group` under the room's own name, and it is still a room of
        the house. A name that comes twice is said once.
        """
        raw = answer.get("items")
        items = [item for item in (raw if isinstance(raw, list) else [])[:MAX_ITEMS]
                 if isinstance(item, dict) and item.get("available", True) is not False]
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


__all__ = ["ANSWERS", "ERROR_CODES", "FORMS", "HUB_DIALOGS", "INTENTS", "NOT_FOUND",
           "NOT_ON_SOURCE", "PROBE",
           "PROBE_REPLY", "PROBE_STAGES", "UNANSWERED", "Intent", "Said", "SonosSkill",
           "__version__", "hub_dialog", "outside", "registered_line", "spoken_list"]
