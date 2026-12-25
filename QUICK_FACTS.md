# Quick facts

| | |
| --- | --- |
| Distribution | `thalovant-skill-sonos` |
| Module | `thalovant_skill_sonos` |
| Version | `0.2.2` (`thalovant_skill_sonos/version.py`), on the stable channel; published by the tag `v0.2.2`. Its tests use a simulated router and the real intent stages of a hub; none reaches a real hub, bridge or speaker. 0.1.0, 0.2.0 and 0.2.1 were asked questions in a real household, 0.2.1 also by voice ([AUDIT.md](AUDIT.md#asked-of-a-real-household)); 0.2.2 was not run on a hub |
| Skill id | `thalovant-skill-sonos.thalovant` |
| Entry point | group `opm.skill`: `thalovant-skill-sonos.thalovant = thalovant_skill_sonos:SonosSkill` |
| Base class | `thalovant_skillkit.skill.ThalovantFallbackSkill` |
| Fallback priority | 91; claims only one of its own lines, said from end to end, in a home with a Sonos link |
| Python | 3.11 or newer (CI: 3.11, 3.12, 3.14) |
| Runtime dependency | `thalovant-skillkit>=0.41.0`, nothing else |
| Licence | BSD-3-Clause |
| Fork of | [smartgic/skill-sonos-controller](https://github.com/smartgic/skill-sonos-controller) 0.3.0 |
| Talks to speakers | no; it asks the hub's home router, which asks the home's bridge |
| State kept per home | none |
| Settings | none |

## Bus messages

| Message | Direction | Data |
| --- | --- | --- |
| `thalovant.connector.request` | skill to router | `request_id`, `connector: "sonos"`, `verb`, `args`, `lang` |
| `thalovant.connector.routed` | router to skill | `request_id` |
| `thalovant.connector.response` | router to skill | `request_id`, `origin`, `response_type`, `speech_key`, `placeholders`, `items`, `error_code` |
| `intent.service.intent.get` | skill to core | `utterance`, `lang`; in a session of its own (`<session id>:sonos_probe`) that leaves this skill out and keeps the intent stages. Only with Music Assistant online, before a hand-back |
| `intent.service.intent.reply` | core to skill | `intent` (the match of another skill, or none) |

The router's stamp is `context["thalovant_connector"]`: `link` (the state of each connector for the
device that spoke), `device`, and on a reply `request_id` and `session_id`.

## Verbs sent

`play_media`, `playback`, `shuffle`, `repeat`, `volume`, `mute`, `unmute`, `join`, `join_all`,
`unjoin`, `home_theater`, `now_playing`, `speaker_info`, `targets`, `sources`, and since 0.2.0
`sleep_timer`, `sleep_timer_status`, `transfer`, `seek`, `tone`, `sound_option`, `device_option`,
`queue_next_up`, `queue_clear`, `line_in`, `battery`.

## Waits

| What | Seconds | Where |
| --- | --- | --- |
| For `routed` | 3 | `connector.ROUTED_WAIT` |
| For the answer, after `routed` | 13.5 | `connector.ROUTER_DEADLINE` + `connector.ANSWER_MARGIN` |
| For the core's reply to "who else would take this sentence?" | 1 | `PROBE_SECONDS` in `__init__.py`; after a silence the question rests for 300 s (`PROBE_REST_SECONDS`) |

## Intent stages of a Thalovant hub, in order

`stop` (high), `converse`, Padatious (high), Adapt (high), model2vec prototypes (high 0.85, then
medium 0.8), the skills' fallbacks (low band). `test/parsing.py` holds the list (`HUB`) and the
prototype stage's settings; `test/test_parsing.py` runs every English and French sentence through
it.

## Files

| Path | What |
| --- | --- |
| `thalovant_skill_sonos/__init__.py` | `SonosSkill`, `INTENTS` (intent file to request), `ANSWERS` (answer key to dialogs) |
| `thalovant_skill_sonos/connector.py` | `ConnectorLink`: one request, one answer |
| `thalovant_skill_sonos/verbs.py` | the requests and their limits |
| `thalovant_skill_sonos/lines.py` | `OwnLines`: a sentence read against the skill's own lines |
| `thalovant_skill_sonos/slots.py` | the one place a said value is changed: room, level, duration, signed setting, name, service |
| `thalovant_skill_sonos/locale/<lang>/intents/` | 69 `.intent` files and `service.entity`; in `en-US` and `fr-FR` also a `.required` list per intent and 41 `.blacklist` lists. In the 14 other locales the 34 intent files added in 0.2.0 hold no sentence |
| `thalovant_skill_sonos/locale/<lang>/dialog/` | 193 dialog files |
| `thalovant_skill_sonos/locale/<lang>/vocab/SonosKeyword.voc` | the word "Sonos"; in `en-US` also "sonospeakers", as a hub's speech recognition wrote "Sonos speakers" |
| `thalovant_skill_sonos/handed_back/<lang>/` | 212 lines read but not published: 6 short forms with a room, 2 English lines in the tense a hub's speech recognition wrote ("stopped (the) music", "skipped this / the song / track"), the others published by another skill of the fleet |
| `test/parsing.py` | the parsing cases and the bench; `python test/parsing.py` prints the counts |
| `test/test_loading.py` | the skill loaded in a real core with English, French, German and Hindi: what it registers and what it writes in the log |
| Log line at load | `sonos: sentences registered for de-DE (35 of 69 intents), en-US (69 of 69), fr-FR (69 of 69); none for hi-IN` (`registered_line`), once, at info level |

## As a hub's speech recognition wrote them (0.2.2, English only)

| Said | Written | Read as | Where |
| --- | --- | --- | --- |
| "which Sonos speakers do I have" | "which sonospeakers do i have" | `sonos.discovery` | 2 lines of `sonos.discovery.intent`, `sonos.discovery.required`, `SonosKeyword.voc` |
| "skip the song in the office" | "skipped the song in the office" | `sonos.next.music` | 1 line of `sonos.next.music.intent`, 4 phrases of `sonos.next.music.required`, 9 of `sonos.next.music.blacklist` ("ago", "I skipped" and 7 like it) |
| "stop the music in the office" | "stopped music in the office" | `sonos.stop.music` | 1 line of `sonos.stop.music.intent`, 2 phrases of `sonos.stop.music.required`, 19 of `sonos.stop.music.blacklist` ("stopped the movie" and 9 like it, "ago", "I stopped" and 7 like it) |
| "stop the music in twenty minutes" | not seen; "stopped the music in twenty minutes" | `sonos.sleep.after` | 6 lines of `sonos.sleep.after.intent`, 9 phrases of `sonos.sleep.after.blacklist` |
| "skip the song", "stop the music" | not seen; "skipped the song", "stopped the music" | `sonos.next.music`, `sonos.stop.music` | `handed_back/en-US/`, read but not published |

## Locales

`ca-ES da-DK de-DE en-US es-ES eu-ES fa-IR fr-FR gl-ES it-IT nl-BE nl-NL pl-PL pt-BR pt-PT uk-UA`.
Complete: `en-US`, `fr-FR`.
