"""What this skill may ask of a household's Sonos: the closed verb set of the ``sonos`` connector.

Every spoken request becomes one `Action`: a verb and its arguments, in the shapes the hub's router
checks again before anything leaves the hub. The limits below are the connector's own (names of
80 characters, a search of 120, a service name of 40, a volume from -100 to 100, a sleep timer of
0 to 1439 minutes, a jump of 1 to 3600 seconds, bass and treble from -10 to 10). They are kept
here too because the skill cannot import the connector's definition: an argument that does not fit
is refused here, with `InvalidArgument`, and nothing is put on the bus.

A request that names no room carries no target. The household's bridge then finds the room itself:
the speaking device's own, the one that is playing, its default. The skill never guesses a room and
never holds a list of them.
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from typing import Any

#: The connector id of Sonos on the hub's home router: every request of this skill names it.
CONNECTOR = "sonos"

#: The longest room name, music-service name and search text the connector accepts.
MAX_NAME, MAX_PROVIDER, MAX_QUERY = 80, 40, 120

MEDIA_TYPES = frozenset({"track", "album", "artist", "playlist", "radio", "podcast"})
PLAYBACK = frozenset({"play", "pause", "stop", "next", "previous"})
SHUFFLE = frozenset({"on", "off"})
REPEAT = frozenset({"off", "one", "all"})
HOME_THEATER = frozenset({"night_on", "night_off", "speech_on", "speech_off", "tv"})
VOLUME_MODES = frozenset({"absolute", "relative"})
#: Where a found title goes: played now, in place of the queue, after the title that plays, or
#: at the end of the queue.
ENQUEUE = frozenset({"play", "replace", "next", "add"})
SEEK = frozenset({"forward", "back", "restart"})
TONE = frozenset({"bass", "treble"})
SOUND_OPTIONS = frozenset({"loudness", "crossfade", "subwoofer", "surround"})
DEVICE_OPTIONS = frozenset({"status_light", "buttons"})

#: The longest sleep timer, in minutes (one minute short of a day), the longest jump inside a
#: title, in seconds, and how far bass and treble go either side of zero.
MAX_SLEEP_MINUTES, MAX_SEEK_SECONDS, MAX_TONE = 1439, 3600, 10

#: Every verb of the connector, and whether it changes something at home.
VERBS: dict[str, bool] = {
    "play_media": True, "now_playing": False, "playback": True, "shuffle": True, "repeat": True,
    "volume": True, "mute": True, "unmute": True, "join": True, "join_all": True, "unjoin": True,
    "home_theater": True, "targets": False, "sources": False, "speaker_info": False,
    "sleep_timer": True, "sleep_timer_status": False, "transfer": True, "seek": True,
    "tone": True, "sound_option": True, "device_option": True, "queue_next_up": False,
    "queue_clear": True, "line_in": True, "battery": False,
}


class InvalidArgument(ValueError):
    """A spoken value that the connector would refuse: empty, too long, or out of range."""


@dataclass(frozen=True)
class Action:
    """One verb of the connector with its arguments."""

    verb: str
    args: dict = field(default_factory=dict)

    @property
    def mutating(self) -> bool:
        """Whether this verb changes something at home, as opposed to reading."""
        return VERBS.get(self.verb, True)

    @property
    def named(self) -> list[str]:
        """The room names this request says: its target, then the other room (of a group, of a
        transfer, or the one whose line-in is played)."""
        return [self.args[key]["name"] for key in ("target", "other", "from")
                if isinstance(self.args.get(key), dict) and self.args[key].get("name")]

    @property
    def media(self) -> dict:
        """What a play request asked for, or {} for any other verb."""
        media = self.args.get("media")
        return media if isinstance(media, dict) else {}


def text(value: Any, limit: int) -> str:
    """`value` as one line of plain text that fits `limit`, or raise `InvalidArgument`.

    Control and format characters become spaces and runs of whitespace collapse. Angle brackets
    are refused rather than removed: the connector takes no markup, and a name silently changed
    here would be searched for as something the person did not say.
    """
    if not isinstance(value, str):
        raise InvalidArgument("not text")
    cleaned = "".join(" " if unicodedata.category(char)[0] == "C" else char for char in value)
    cleaned = " ".join(cleaned.split())
    if not cleaned or len(cleaned) > limit or "<" in cleaned or ">" in cleaned:
        raise InvalidArgument("empty, too long or not plain text")
    return cleaned


def target(room: str | None) -> dict | None:
    """The room a request names, or None: the bridge then finds the speaking device's own."""
    return {"name": text(room, MAX_NAME)} if room else None


def action(verb: str, room: str | None = None, **fields: Any) -> Action:
    """`verb` with its target (when a room was named) and its own fields; None fields are left out."""
    if verb not in VERBS:
        raise InvalidArgument(f"unknown verb {verb!r}")
    args: dict = {}
    if (named := target(room)) is not None:
        args["target"] = named
    args.update({key: value for key, value in fields.items() if value is not None})
    return Action(verb, args)


def whole(value: Any, low: int, high: int, what: str) -> int:
    """`value` when it is a whole number from `low` to `high`, or raise `InvalidArgument`."""
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise InvalidArgument(f"{what} is a whole number from {low} to {high}")
    return value


def play(query: str, kind: str | None, room: str | None = None, *, artist: str | None = None,
         provider: str | None = None, enqueue: str | None = None) -> Action:
    """Search for `query` as a `kind` and play it, only on `provider` when one was said.

    `kind` None leaves the search open ("add Formidable to the queue" names no kind). `enqueue`
    says where the title goes when it is not simply played: `next` after the title that plays,
    `add` at the end of the queue.
    """
    if kind is not None and kind not in MEDIA_TYPES:
        raise InvalidArgument(f"unknown media type {kind!r}")
    if enqueue is not None and enqueue not in ENQUEUE:
        raise InvalidArgument(f"unknown place in the queue {enqueue!r}")
    media: dict = {"query": text(query, MAX_QUERY)}
    if kind is not None:
        media["type"] = kind
    if artist:
        media["artist"] = text(artist, MAX_QUERY)
    if provider:
        media["provider"] = text(provider, MAX_PROVIDER)
    if enqueue is not None:
        media["enqueue"] = enqueue
    return action("play_media", room, media=media)


def playback(value: str, room: str | None = None) -> Action:
    """Pause, resume (`play`), stop, next or previous."""
    if value not in PLAYBACK:
        raise InvalidArgument(f"unknown playback command {value!r}")
    return action("playback", room, value=value)


def shuffle(on: bool, room: str | None = None) -> Action:
    """Shuffle on or off."""
    return action("shuffle", room, value="on" if on else "off")


def repeat(value: str, room: str | None = None) -> Action:
    """Repeat `off`, `one` or `all`."""
    if value not in REPEAT:
        raise InvalidArgument(f"unknown repeat mode {value!r}")
    return action("repeat", room, value=value)


def volume(value: int, room: str | None = None, *, relative: bool = False) -> Action:
    """Set the volume to `value` (0 to 100), or step it by `value` (-100 to 100) when `relative`."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidArgument("a volume is a whole number")
    if not (-100 <= value <= 100) or (not relative and value < 0):
        raise InvalidArgument("a volume is 0 to 100, a step -100 to 100")
    return action("volume", room, value=value, mode="relative" if relative else "absolute")


def mute(muted: bool, room: str | None = None) -> Action:
    """Mute or unmute."""
    return action("mute" if muted else "unmute", room)


def join(leader: str, member: str) -> Action:
    """`member` joins `leader`; the leader's music is what the group plays."""
    return action("join", leader, other={"name": text(member, MAX_NAME)})


def join_all(leader: str | None = None) -> Action:
    """Every room of the household joins `leader`."""
    return action("join_all", leader)


def unjoin(room: str | None = None) -> Action:
    """Take a room out of its group."""
    return action("unjoin", room)


def home_theater(value: str, room: str | None = None, level: int | None = None) -> Action:
    """Night mode, speech enhancement or the TV input of a soundbar.

    `level` (0 to 4) goes only with `speech_on`, for the soundbars that have levels.
    """
    if value not in HOME_THEATER:
        raise InvalidArgument(f"unknown home theater option {value!r}")
    if level is not None:
        if value != "speech_on" or isinstance(level, bool) or not isinstance(level, int):
            raise InvalidArgument("a level goes with speech_on only, as a whole number")
        if not 0 <= level <= 4:
            raise InvalidArgument("a speech level is 0 to 4")
    return action("home_theater", room, value=value, level=level)


def sleep_timer(minutes: int, room: str | None = None) -> Action:
    """Stop the music of the room's group after `minutes` (1 to 1439); 0 cancels the timer."""
    return action("sleep_timer", room,
                  minutes=whole(minutes, 0, MAX_SLEEP_MINUTES, "a sleep timer, in minutes,"))


def sleep_timer_status(room: str | None = None) -> Action:
    """How long the sleep timer has left."""
    return action("sleep_timer_status", room)


def transfer(room: str | None = None, source: str | None = None) -> Action:
    """Move the music to `room` (none: the room of the device that heard it), from `source` or,
    with none, from the only group that is playing. It then plays in `room` alone."""
    return action("transfer", room, other=target(source))


def seek(value: str, room: str | None = None, seconds: int | None = None) -> Action:
    """Go `forward` or `back` in the title that plays, by `seconds` (the home takes 30 when none
    is given), or `restart` it."""
    if value not in SEEK:
        raise InvalidArgument(f"unknown seek {value!r}")
    if seconds is not None:
        if value == "restart":
            raise InvalidArgument("a restart takes no seconds")
        whole(seconds, 1, MAX_SEEK_SECONDS, "a jump, in seconds,")
    return action("seek", room, value=value, seconds=seconds)


def tone(setting: str, value: int, room: str | None = None, *, relative: bool = False) -> Action:
    """Set a room's `bass` or `treble` to `value` (-10 to 10), or step it by `value`."""
    if setting not in TONE:
        raise InvalidArgument(f"unknown tone setting {setting!r}")
    whole(value, -MAX_TONE, MAX_TONE, setting)
    return action("tone", room, setting=setting, value=value,
                  mode="relative" if relative else "absolute")


def sound_option(setting: str, on: bool, room: str | None = None) -> Action:
    """Switch a room's loudness, its group's crossfade, its subwoofer or its surround speakers."""
    if setting not in SOUND_OPTIONS:
        raise InvalidArgument(f"unknown sound option {setting!r}")
    return action("sound_option", room, setting=setting, value="on" if on else "off")


def device_option(setting: str, on: bool, room: str | None = None) -> Action:
    """Switch a speaker's status light or its buttons; buttons off are locked."""
    if setting not in DEVICE_OPTIONS:
        raise InvalidArgument(f"unknown device option {setting!r}")
    return action("device_option", room, setting=setting, value="on" if on else "off")


def queue_next_up(room: str | None = None) -> Action:
    """What the queue plays next."""
    return action("queue_next_up", room)


def queue_clear(room: str | None = None) -> Action:
    """Empty the queue."""
    return action("queue_clear", room)


def line_in(room: str | None = None, source: str | None = None) -> Action:
    """Make a line-in what `room` plays: its own, or the one of the room `source`."""
    return action("line_in", room, **{"from": target(source)})


def battery(room: str | None = None) -> Action:
    """How full a room's battery is."""
    return action("battery", room)


def now_playing(room: str | None = None) -> Action:
    """What is playing."""
    return action("now_playing", room)


def speaker_info(room: str | None = None) -> Action:
    """The model and software version of a speaker. Nothing else about it leaves the home."""
    return action("speaker_info", room)


def targets() -> Action:
    """The rooms and groups of the household."""
    return Action("targets")


def sources() -> Action:
    """The music services of the household."""
    return Action("sources")


__all__ = [
    "CONNECTOR", "DEVICE_OPTIONS", "ENQUEUE", "HOME_THEATER", "MAX_NAME", "MAX_PROVIDER", "MAX_QUERY",
    "MAX_SEEK_SECONDS", "MAX_SLEEP_MINUTES", "MAX_TONE", "MEDIA_TYPES", "PLAYBACK", "REPEAT", "SEEK",
    "SHUFFLE", "SOUND_OPTIONS", "TONE", "VERBS", "VOLUME_MODES", "Action", "InvalidArgument",
    "action", "battery", "device_option", "home_theater", "join", "join_all", "line_in", "mute",
    "now_playing", "play", "playback", "queue_clear", "queue_next_up", "repeat", "seek", "shuffle",
    "sleep_timer", "sleep_timer_status", "sound_option", "sources", "speaker_info", "target",
    "targets", "text", "tone", "transfer", "unjoin", "volume", "whole",
]
