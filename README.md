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

- It needs a Thalovant hub with the home router, and a Thalovant home bridge in the home with its
  Sonos connector switched on. Without both, the skill stays silent and leaves every sentence to
  the other skills.
- Version 0.1.0 is the first release. It was proven against a simulated router and a real
  OpenVoiceOS core with the intent stages of a Thalovant hub. The proof on a real hub, with a real
  bridge and a real speaker, is still to come.
- If the home also has Music Assistant linked and online, "pause the music", "next song in the
  kitchen" and "play the album Rumours in the kitchen" go to Music Assistant. Say "Sonos" to reach
  this skill: "pause the Sonos", "play the album Rumours on Sonos". A sentence about a room's
  volume, pause or grouping ("pause the music in the kitchen", "mute the kitchen speaker") stays
  with this skill.
- Some sentences cannot be settled by their words. "Play the song Stand by Me in the kitchen" is
  asked as the song "Stand" by "Me" first, and as "Stand by Me" when the home has no such song.
- The short forms "pause the kitchen" and "shuffle on in the kitchen" are not understood. Say
  "pause the music in the kitchen", "turn on shuffle in the kitchen".
- "Volume up" and "mute" alone change the device you are talking to, not a Sonos speaker. Name a
  room or say "Sonos": "turn up the volume in the kitchen", "turn down the Sonos".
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
| "Turn on speech enhancement in the living room" | Soundbars only. |
| "What is playing in the kitchen?" · "Which artist is playing?" | |
| "List my Sonos speakers" · "List my music services" | |

In French: « Joue l'album Rumours dans la cuisine », « Mets la musique en pause dans le séjour »,
« Monte le son de la cuisine », « Groupe la cuisine avec le séjour », « Active le mode nuit dans
le séjour », « Qu'est-ce qui joue dans la cuisine ? ».

Every sentence and the request it becomes: [REFERENCE.md](REFERENCE.md#sentences-and-requests).

## Install

0.1.0 is the first release; it is published when the tag `v0.1.0` is made. A Thalovant hub gets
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
../.venv-skill-sonos/bin/python -m pytest -q --timeout=400
../.venv-skill-sonos/bin/thalovant-skillkit check
```

The suite needs no speaker. Two things use the network: `thalovant-skillkit check` downloads the
fleet's sentence index to compare this skill's sentences with the other skills', and
`test/test_parsing.py` downloads the sentence encoder of the hubs' prototype stage once (7 MB,
from Hugging Face); without it the tests of that stage are skipped and the others run.

`python test/parsing.py` prints how many English and French sentences each intent stage reads
right ([the counts](AUDIT.md#parsing)).

## Credits and licence

A fork of [smartgic/skill-sonos-controller](https://github.com/smartgic/skill-sonos-controller),
whose intent sentences and translations this skill reuses. BSD 3-Clause, as the original:
[LICENSE](LICENSE).
