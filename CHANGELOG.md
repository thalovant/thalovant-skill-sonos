# Changelog

## 0.1.0 (2026-12-24)

First release of the Thalovant fork of
[smartgic/skill-sonos-controller](https://github.com/smartgic/skill-sonos-controller) 0.3.0.
A final version, not a pre-release: production hubs install from the stable channel only. It was
proven against a simulated router and the real intent stages of a Thalovant hub; the proof on a
real hub, bridge and speaker is still to come ([AUDIT.md](AUDIT.md#not-proven)). The same code was
reviewed as 0.1.0a1, which was never tagged or published.

The skill no longer talks to speakers. It runs on a Thalovant hub that serves many homes and asks
the home that spoke through the hub's home router. For direct control on the same network, keep
using the original skill.

- **Package renamed**: distribution `thalovant-skill-sonos`, module `thalovant_skill_sonos`, skill
  id `thalovant-skill-sonos.thalovant`, entry point group `opm.skill`. Python 3.11 or newer.
- **Removed**: SoCo and every code path that reaches a speaker on the network; speaker discovery
  at start; the music-service authentication intent and its broker; the settings
  (`default_source`, `link_code`, `duck`, `url_shortener`) and both `settingsmeta.json`; volume
  ducking while the assistant listens; the `docker/` folder. The only runtime dependency is
  `thalovant-skillkit`.
- **New**: every sentence becomes one request of the `sonos` connector (`play_media`, `playback`,
  `shuffle`, `repeat`, `volume`, `mute`, `unmute`, `join`, `join_all`, `unjoin`, `home_theater`,
  `now_playing`, `speaker_info`, `targets`, `sources`), sent to the router and answered by the
  home's bridge. [The table](REFERENCE.md#sentences-and-requests).
- **New**: the skill answers only for a home with a Sonos link. Without one it hands the sentence
  back to the other skills and says nothing. With Music Assistant online in the same home, a
  sentence that starts music, skips a track or names no room is Music Assistant's unless it says
  "Sonos". A volume or mute sentence without a room or "Sonos" is left to the device's own volume.
  [Who answers](REFERENCE.md#who-answers-a-sentence).
- **New**: the skill is also a fallback (priority 91) for a sentence no intent stage matched that
  is one of its own lines from end to end, in a home with a Sonos link.
- **Parsing**: every sentence is read against the skill's own lines, so the request holds each
  value as it was said ("AC/DC", "Hey Ya!", "Zoé's Office"), whichever intent stage matched and
  whatever case it handed over. The original read the stage's slots, in lower case, and parsed the
  sentence a second time with another engine when a slot was missing; that second parse is gone.
  A level is read from figures or words, with or without "percent". A music service said after
  "on" or « sur » is read as the service. A title that holds "by", "de" or "in" is asked for
  twice when the first reading finds nothing. The one place a value is changed is `slots.py`.
- **Parsing**: in English and French each intent has a list of words one of which a sentence must
  hold (`.required`), and 23 intents a list of phrases that keep them away (`.blacklist`).
- **Tests**: every sentence the English and French lines stand for (1,207 and 1,259), the 90
  sentences read without being published, and 57 hand-written hard ones are sent through a real
  OpenVoiceOS core with the intent stages of a Thalovant hub, and the request is checked value by
  value ([the counts](AUDIT.md#parsing)).
- **New**: nothing about a home is kept on the hub between two requests.
- **Sentences**: 174 sentences that another skill of a Thalovant hub already publishes word for
  word are no longer intent lines here. They are still read when that skill hands them back
  ([why](thalovant_skill_sonos/handed_back/README.md)). Each sentence that ends in a room also
  exists with "Sonos" in the room's place.
- **Languages**: the 16 locales stay. English and French are rewritten and complete. The 14 others
  keep the original translations where one says the same thing; the rest of what the skill says
  there is English or a general failure line ([the list](REFERENCE.md#languages)).
- **Licence**: BSD 3-Clause, unchanged.
