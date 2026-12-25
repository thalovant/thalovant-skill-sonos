<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/thalovant/.github/main/profile/assets/thalovant-logo-dark.png">
    <img src="https://raw.githubusercontent.com/thalovant/.github/main/profile/assets/thalovant-logo-light.png" alt="Thalovant" width="240">
  </picture>
</p>

# Sonos

[![Test](https://github.com/thalovant/thalovant-skill-sonos/actions/workflows/test.yml/badge.svg)](https://github.com/thalovant/thalovant-skill-sonos/actions/workflows/test.yml)

Control your home's Sonos speakers by voice from any Thalovant device.

> **This skill does not talk to speakers.** It runs on a Thalovant hub, which is shared by many
> homes and is not on any of their networks. It sends each request through the hub's home router
> to the Thalovant home bridge of the home that spoke, and the bridge controls the speakers.
>
> **To control Sonos speakers directly from an OpenVoiceOS device on the same network, use the
> original skill: [smartgic/skill-sonos-controller](https://github.com/smartgic/skill-sonos-controller).**
> This repository is a fork of it for Thalovant hubs and no longer contains that code.

Not commissioned or supported by Sonos, Inc. Sonos is a registered trademark of Sonos, Inc.

## Before you install

- Version 0.3.0 needs thalovant-skillkit 0.46.0 on the hub. Release only after hubs carry
  SkillKit 0.46.0: the hub image pins SkillKit by hash (0.43.1 today), so on an older image this
  version's install is refused. 0.2.2 is the last version for an older image.
- It needs a Thalovant hub with the home router, and a Thalovant home bridge in the home with its
  Sonos connector switched on. Without both, the skill stays silent and leaves every sentence to
  the other skills.
- The tests of this repository use a simulated router and a real OpenVoiceOS core with the
  intent stages of a Thalovant hub. None of them reaches a real hub, bridge or speaker. Versions
  0.1.0, 0.2.0 and 0.2.1 were asked questions on a hub linked to a real household, 0.2.1 also by
  voice; 0.2.2 and 0.3.0 were not run on a hub ([what is not proven](AUDIT.md#not-proven),
  [what the real household showed](AUDIT.md#asked-of-a-real-household)).
- What you say is written by the hub's speech recognition before this skill reads it, and it is
  not always written as you said it. By voice, on a hub with 0.2.1, "skip the song in the
  office" was written "skipped the song in the office" and nothing happened. Since 0.2.2 the
  skill reads three such forms, in English: "sonospeakers" for "Sonos speakers", "skipped" for
  "skip" and "stopped" for "stop". Any other is not read: say the sentence again.
- A room is sent as it was said, with the language of the sentence. In a household whose room is
  named "Office", « qu'est-ce qui joue dans le bureau » asks for a room called "bureau". The
  skill holds no table of room words: finding the room is the home bridge's part. Bridge 0.8.1
  finds a room said in another language, and a household's own words for its rooms go in the
  bridge's `[adapters.sonos.room_names]` setting; with bridge 0.8.0 the answer is that no speaker
  has that name.
- If the home also has Music Assistant linked and online, "pause the music", "next song in the
  kitchen" and "play the album Rumours in the kitchen" go to Music Assistant. Say "Sonos" to reach
  this skill: "pause the Sonos", "play the album Rumours on Sonos". A sentence about a room's
  volume, pause or grouping ("pause the music in the kitchen", "mute the kitchen speaker") stays
  with this skill.
- Some sentences cannot be settled by their words. "Play the song Stand by Me in the kitchen" is
  asked as the song "Stand" by "Me" first, and as "Stand by Me" when the home has no such song.
- The short form "pause the kitchen" is not understood, and "shuffle on in the kitchen" is no
  line of the skill: a stage may match it or not. Say
  "pause the music in the kitchen", "turn on shuffle in the kitchen".
- "Volume up" and "mute" alone change the device you are talking to, not a Sonos speaker. Name a
  room or say "Sonos": "turn up the volume in the kitchen", "turn down the Sonos".
- The same goes for the bass, the treble, loudness, the subwoofer, the surround speakers, the
  status light, the buttons, the line-in and the battery: "turn off the light" is not about a
  speaker. Say "turn off the status light on the kitchen speaker", "more bass in the living
  room", "what is the Sonos battery level".
- "Set a timer for 30 minutes" is a kitchen timer, not a sleep timer. Say "set a sleep timer for
  30 minutes" or "stop the music in 30 minutes".
- "Skip forward 30 seconds" alone is about a video where the home has a screen. Say "skip forward
  30 seconds in the kitchen" or "in this song".
- What 0.2.0 added (sleep timer, jump in a track, bass and treble, sound and device options, the
  queue, line-in, battery, moving the music) can be said in English and French only.
- English and French are complete. In the 14 other languages the sentences you say are the
  original skill's, and part of what the skill answers is still in English
  ([which lines](REFERENCE.md#languages)).
- There is nothing to configure on the hub. The default music service, the volume limit and the
  room a device stands in are settings of the home bridge.

## Say it

| You say | What happens |
| --- | --- |
| "Play the album Rumours in the kitchen" | The album starts in the kitchen. |
| "Play music by Beyoncé from Spotify in the living room" | That artist, from that service. |
| "Play the playlist Discover Weekly in the office" | |
| "Play the station FIP in the kitchen" | A radio station. |
| "Pause the music in the kitchen" · "Stop the Sonos" · "Next song in the kitchen" | |
| "Turn up the volume in the kitchen" · "Set the volume to 30 in the kitchen" | |
| "Mute the kitchen speaker" | |
| "Group the kitchen with the bedroom" · "Play everywhere from the kitchen" | The second room joins the first. |
| "Remove the bedroom from the group" | |
| "Switch the living room to TV" · "Turn on night mode in the living room" | Soundbars only. |
| "Turn on speech enhancement in the living room" · "Set the speech enhancement to level 3 in the living room" | Soundbars only. |
| "Set a sleep timer for 30 minutes" · "Stop the music in an hour" · "Cancel the sleep timer" | The music stops by itself. |
| "How long is left on the sleep timer?" | |
| "Move the music to the kitchen" · "Move the music from the kitchen to the bedroom" | What plays goes on in the other room. |
| "Skip forward 30 seconds in the kitchen" · "Go back 15 seconds in this song" · "Restart the song in the kitchen" | |
| "Set the bass to 5 in the kitchen" · "More bass in the kitchen" · "Less treble in the kitchen" | Bass and treble go from -10 to 10. |
| "Turn on loudness in the kitchen" · "Turn on crossfade" | |
| "Turn off the subwoofer in the living room" · "Turn off the surround speakers in the living room" | Where the room has them. |
| "Turn off the status light on the kitchen speaker" · "Lock the buttons on the kitchen speaker" | |
| "Add Formidable to the queue in the kitchen" · "Play Formidable next in the kitchen" | |
| "What plays next in the kitchen?" · "Clear the queue in the kitchen" | |
| "Repeat this song in the kitchen" | |
| "Play the line in from the living room in the kitchen" | A speaker with a line input. |
| "How much battery is left in the kitchen?" | Portable speakers. |
| "What is playing in the kitchen?" · "Which artist is playing?" | |
| "List my Sonos speakers" · "List my music services" | |

In French: « Joue l'album Rumours dans la cuisine », « Mets la musique en pause dans le séjour »,
« Monte le son de la cuisine », « Groupe la cuisine avec le séjour », « Active le mode nuit dans
le séjour », « Qu'est-ce qui joue dans la cuisine ? », « Mets une minuterie de sommeil de 30
minutes », « Arrête la musique dans une heure », « Avance de 30 secondes dans la cuisine »,
« Plus de basses dans le salon », « Ajoute Formidable à la file d'attente dans la cuisine ».

Every sentence and the request it becomes: [REFERENCE.md](REFERENCE.md#sentences-and-requests).

## Install

A version is published when its tag (`v0.3.0`) is made. A Thalovant hub gets
**Sonos** from the marketplace, or by hand in the hub's skill environment:

```sh
pip install --pre thalovant-skill-sonos
```

From a checkout: `pip install --pre .`

## Languages

English and French, complete. Catalan, Danish, German, Spanish, Basque, Persian, Galician,
Italian, Dutch (Belgium and Netherlands), Polish, Portuguese (Brazil and Portugal) and Ukrainian,
with the limits above. The list is `thalovant_skill_sonos/locale/supported.json`.

## How it works

1. A Thalovant device hears the sentence and the hub's OpenVoiceOS pipeline gives it to this skill.
2. The skill checks the home router's stamp on the message: does the home that spoke have a Sonos
   link, and is it online? With no link the sentence is handed back to the other skills.
3. The skill turns the sentence into one request of the `sonos` connector (`play_media`,
   `playback`, `volume`, `join`, `home_theater`, ...) and sends it to the router.
4. The router sends it to that home's bridge and brings the answer back: a key such as
   `music_playing_by` and the words to fill in. The skill says it in the person's language.

The hub keeps nothing about a home between two requests. [REFERENCE.md](REFERENCE.md) has the
details, [FAQ.md](FAQ.md) the common questions, [AUDIT.md](AUDIT.md) the known limits.

## Develop

Python 3.11 or newer, in a virtual environment outside the checkout.

```sh
uv venv ../.venv-skill-sonos
uv pip install --python ../.venv-skill-sonos/bin/python --prerelease=allow -e ".[test]" pytest-timeout
../.venv-skill-sonos/bin/python -m pytest -q --timeout=900
../.venv-skill-sonos/bin/thalovant-skillkit check
```

The suite takes about nine minutes on a laptop. Most of that is `test/test_parsing.py`, which
sends some 13,000 sentences through a real core; `--ignore test/test_parsing.py` runs the rest in
about two minutes.

The suite needs no speaker. Two things use the network: `thalovant-skillkit check` downloads the
fleet's sentence index to compare this skill's sentences with the other skills', and
`test/test_parsing.py` downloads the sentence encoder of the hubs' prototype stage once (7 MB,
from Hugging Face); without it the tests of that stage are skipped and the others run.

`python test/parsing.py --per-intent` prints how many English and French sentences each intent
stage reads right, for each intent ([the counts](AUDIT.md#parsing)); it takes a quarter of an
hour.

## Credits and licence

A fork of [smartgic/skill-sonos-controller](https://github.com/smartgic/skill-sonos-controller),
whose intent sentences and translations this skill reuses. BSD 3-Clause, as the original:
[LICENSE](LICENSE).
