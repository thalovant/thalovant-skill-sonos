# Changelog

## 0.3.0 (2026-12-25)

Needs a hub on image v1.36.0 or newer: the hub image pins SkillKit by hash (0.46.1 from v1.36.0, 0.43.1 before), so on an older image this version's install is refused and 0.2.2 stays the version to pin.

The skill asks the home through SkillKit's client of the hub's home router
(`thalovant_skillkit.connector`, new in thalovant-skillkit 0.46.0) and no longer through a client
of its own. No new sentence and no new request. For everything 0.2.2 answered, a person hears the
same line with the same words. Not run on a hub before the release; after it, 29 typed questions
on a hub got the lines 0.2.2 said ([AUDIT.md](AUDIT.md#versions-022-and-030)).

- **Changed: the client of the home router is SkillKit's.** `thalovant_skill_sonos/connector.py`
  is deleted. `SonosSkill.initialize` builds `ConnectorLink.for_skill(self)`, which is closed when
  the skill is unloaded, and `SonosSkill._ask` hands it each request. The skill keeps what is
  about Sonos: the connector id and the closed verb set (`verbs.CONNECTOR`, `verbs.py`), and
  which line says how a request ended (`ANSWERS`, `HUB_DIALOGS`, `UNANSWERED` and `hub_dialog` in
  `__init__.py`).
- **Requires thalovant-skillkit 0.46.0 or newer** (0.41.0 before).
- **Unchanged:** the request and its 32-character id; the waits (3 s for `routed`, then 13.5 s
  for the answer); the line for every answer of the home, for each of the router's seven error
  codes, for a hub that routes nothing and for a home that does not answer in time; how a title,
  an artist or a room from the home is cleaned before it is said (the skill's own `outside`, as
  before: SkillKit's `Outcome.values()` also takes out `( ) [ ] |`, which would change "Rumours
  (Deluxe Edition)", so it is not used).
- **New: at most four requests wait at once** on one hub (`MAX_IN_FLIGHT` of the link). A fifth
  sentence that arrives while four homes are still waiting is not sent and hears "Too many
  requests right now. Try again in a moment." (`error.busy`, the line of the router's own
  `busy`). Before, it was sent. A handler that waits holds a thread of the pool that also
  delivers the answers, so past that number the answers themselves could not arrive.
- **A hub whose bus client is not connected, or cannot send:** the request is not sent and the
  outcome is "Thalovant can't reach your home right now" at once. Before, the handler waited up
  to 10 s for the connection and 3 s more, to the same line, or the error left the handler.
- **An answer must carry the router's stamp with its request id.** Before, a stamp that named
  the session and no request id was taken too. The router writes both on everything it sends.
- **A room that is literally named "Ago" is skipped and stopped by its name.** The word is in
  three `.blacklist` lists to keep "a moment ago" away, and it kept such a room away too. The
  skill no longer counts a time word that directly follows the room's preposition ("in the Ago
  room", "on Ago"); "two days ago", "ages ago" and "three songs ago" still keep a sentence away.
  On a hub the sentence comes through the skill's fallback, because the stages read the same
  list ([known issue 18](AUDIT.md#known-issues)).
- **Not changed, and why:** "skipped the song on the music player" is still read from a
  published line, as "skip the song on the music player" is: the words name no room, and the
  other skills are asked first ([known issue 19](AUDIT.md#known-issues)).

## 0.2.2 (2026-12-24)

Three spoken questions that a hub's speech recognition wrote differently from the sentences of
the skill. English only. No new request, no new answer. Not run on a hub before the
release: the tests send the words the hub wrote to a local core. After it, the three sentences
were typed and spoken on a hub and did what was said ([AUDIT.md](AUDIT.md#versions-022-and-030)).

On a hub with 0.2.1, linked to a real household, questions were spoken to a Thalovant Mini. Three
reached no Sonos request:

| Said | Written by the hub | Since 0.2.2 |
| --- | --- | --- |
| "Which Sonos speakers do I have?" | "which sonospeakers do I have?" (another skill answered) | the list of rooms |
| "Skip the song in the office." | "skipped the song in the office." | the next song in the office |
| "Stop the music in the office." | "stopped music in the office." | the music stops in the office |

- **Fixed: the three sentences above**, as the hub wrote them. "Sonospeakers" is read where
  "Sonos speakers" is, in "which / what sonospeakers do I have" and "list / find / discover my
  sonospeakers", and it counts as saying "Sonos". "Skipped" is read where "skip" is and
  "stopped" where "stop" is, in the lines that name a room: "skipped this / the song / track in
  {room}", "stopped (the) music in {room}".
- **"Stopped the music in twenty minutes" is a sleep timer**, as "stop the music in twenty
  minutes" is, and never a room called "twenty minutes" to stop now.
- **Without a room** ("skipped the song", "stopped the music") the sentence is read but not
  published, like "next song" and "stop the music": the skill takes it when a stage hands it
  over or when no skill's intent matched it. With Music Assistant online and no room, another
  skill takes it, as with 0.2.1.
- **"Stopped the movie" is not about music**: the phrases that keep "stop the movie / film /
  video / episode / show" away from this skill are there for "stopped" too. A length, a sleep
  timer, a queue, "forward" and "ahead" keep a plain stop or skip away as before.
- **Somebody who stopped the music is not asking for it.** "I stopped the music", "who skipped
  the song", "the music stopped" and a sentence that says "ago" are not read as a request: the
  word lists hold the forms of the lines ("stopped the music"), not the bare past tense, and a
  subject before the verb keeps the intent away.
- **Not fixed here: the recognizer.** These forms are a patch for three sentences that were
  seen. Another tense, another glued word or another language is not read
  ([suggestion 17](SUGGESTIONS.md#17-teach-the-hubs-speech-recognition-sonos-speakers-and-the-imperative)).
  A sentence in the past tense that has the form of a line ("stopped the music in the office")
  is now a request.

## 0.2.1 (2026-12-24)

Two faults seen with 0.2.0 on a hub linked to a real household. No new sentence, no new request.

- **Fixed: 344 lines in the hub's log each time the skill loaded.** The core registers every
  intent file for every language of the hub. It wrote a warning for each intent file that holds
  comments only ("not registering template … it has no valid samples": 274 on that hub, where 8
  languages lack the 34 intents of 0.2.0) and an error for each file of a language the skill has
  no locale for ("Unable to find …": 70 for Hindi). An intent is now registered for the languages that have a
  sentence for it, and one line says which: "sonos: sentences registered for de-DE (35 of 69
  intents), en-US (69 of 69), fr-FR (69 of 69); none for hi-IN". What a language can be asked
  did not change.
- **Fixed: "What is playing in Office does not allow that." for a room where nothing played.**
  The home gives the same answer (`sonos_not_on_this_source`) for a room that plays a radio
  station and for one that is stopped with the station loaded, and the skill cannot know which.
  The lines now name the source the room is set to: "Office is set to a source that does not
  allow that, such as a radio station." Asking what plays next and asking to repeat have their
  own line, as skipping and jumping had: "… a source that has no list of what comes next …",
  "… a source that can't be repeated …". English and French; the 14 other locales say the
  English lines, as before.

## 0.2.0 (2026-12-24)

The new requests need a hub router and a home bridge that know connector specification 0.9.0.
Where one does not, the answer is `unsupported`: from the router, the skill says the bridge needs
an update; from the bridge, that the Sonos cannot do that. Not tried against an older bridge.

- **New requests**, with sentences in English and French: a sleep timer ("set a sleep timer for
  30 minutes", "stop the music in an hour", cancel, how long is left); moving the music to
  another room; a jump in the track ("skip forward 30 seconds in the kitchen", back, restart);
  bass and treble (set from -10 to 10, more, less); loudness, crossfade, the subwoofer and the
  surround speakers on or off; the status light and the buttons of a speaker; what plays next and
  clearing the queue; a speaker's line input; a portable speaker's battery.
  [The table](REFERENCE.md#sentences-and-requests).
- **New sentences** for three requests 0.1.0 could send but nobody could say: a speech
  enhancement level ("set the speech enhancement to level 3 in the living room"), the queue ("add
  Formidable to the queue", "play Formidable next") and repeat one ("repeat this song").
- **New answers**: 85 dialogs in English and French for the 31 answer keys of those requests, among
  them the five that say a speaker cannot do something (the source does not allow it, a fixed
  volume, no subwoofer, no line input, no battery), and four that say the range when a number is
  out of it. What a source refuses is said by what was asked: "skip the song in the office" on a
  radio station answers "What is playing in Office can't be skipped, as with a radio station."
  (0.1.0 did not know the key and said "Your Sonos can't do that.").
- **Languages**: every answer of the home now has its own line in all 16 locales. In the 14
  locales nobody translated, that line is English: the answers of 0.2.0, and nine answers of
  0.1.0 that were said there as the general failure line (nothing found, room not found, service
  unknown or not set up, sign-in needed, which room, not a soundbar, no favourites, end of the
  queue). The general failure line stays for the link, the hub and a refused number
  ([the list](REFERENCE.md#languages)).
- **Fixed**: the list of rooms left out a room that leads a group. A household where one room
  played together with another was told one room fewer than it has. Every room the home lists is
  now said.
- **Who answers**: a sentence about a status light, buttons, a battery, the bass, the treble,
  loudness, a subwoofer, surround speakers or a line input is this skill's only when it names a
  room or says "Sonos"; a jump in the track also when it names the music ("in this song"). "Turn
  off the light", "what is the battery level" and "skip forward 30 seconds" are handed back. "Set
  a timer for 30 minutes" was never a sentence of this skill.
- **Who answers, with Music Assistant online**: before handing back a sentence that does not say
  "Sonos", the skill asks the hub's intent stages whether another skill would take it, and
  answers itself when none would. 0.1.0 handed all of them back, and a sentence the Music
  Assistant skill has no line for was answered by nobody
  ([the question](REFERENCE.md#asking-who-else-would-answer), [the numbers](AUDIT.md#beside-the-other-skills-of-a-hub)).
- **Parsing**: "the music", "the music player", "the speakers" and their French forms are never
  sent as a room; said before a room ("mute the music player in the kitchen") they are left out
  and the room is kept. A minus written onto a figure is kept ("set the bass to -5").
- **Parsing**: a number the request cannot hold sends nothing; the skill says the range.
- **Languages**: the 14 other locales get no sentence for the new requests. Their 34 new intent
  files hold comments only, because the kit's locale check wants every locale to carry every file.
- **Tests**: the parsing bench now sends 3,767 English and 5,002 French generated sentences, the
  196 read without being published and 104 hand-written ones through a real core with a hub's
  stages; every one ends as the right request ([the counts](AUDIT.md#parsing)).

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
