# Audit

Known issues, what is not proven, and what was measured. Written 2026-12-24 for version 0.2.0
and changed for 0.2.1, 0.2.2 and, on 2026-12-25, 0.3.0, from the test runs and measurements named
in each section. A fixed issue is deleted from this file, not struck through.

## Not proven

- **What the hub run of 0.3.0 did not cover.** 0.3.0 was asked 29 typed questions on a hub
  ([below](#versions-022-and-030)); it installs only on hub image v1.36.0 or newer, which pins
  thalovant-skillkit 0.46.1 (0.43.1 before). The skill asks through SkillKit's client of the home
  router (`thalovant_skillkit.connector.ConnectorLink`). In the tests that client meets SkillKit's
  `FakeRouter` and nothing else
  ([`test/house.py`](test/house.py), [`test/test_connector.py`](test/test_connector.py)). On the
  hub it met the real router, bus client and bridge for those 29 questions, one at a time. Three
  things were still read and not run:
  - The link takes an answer only when the router's stamp carries the request id; the skill's
    own client also took a stamp with the session and no id. The router writes both on
    everything it sends a skill: read in its source.
  - With a bus client that is not connected the link sends nothing and says so at once. A real
    bus client was never disconnected in a test: a double says it is
    (`test_a_bus_that_is_not_connected_is_a_hub_out_of_reach_and_nothing_is_sent`).
  - How often four requests wait at once on a hub (the link's cap,
    [known issue 6](#known-issues)) was not measured.
- **No test of this repository reaches a real home, and 0.3.0 has not been on a hub.** Every test
  speaks to a simulated router ([`test/house.py`](test/house.py)). The bridge's side of the
  `sonos` connector, the real router's timing, and a real speaker were not part of any run here.
  Versions 0.1.0, 0.2.0, 0.2.1 and 0.2.2 were asked questions in a real household
  ([below](#asked-of-a-real-household)). Of the 0.2.0 run this file holds the two faults that
  led to 0.2.1 and nothing else: which of `sleep_timer`, `seek`, `tone`, `device_option`,
  `queue_clear`, `line_in`, `battery` and `transfer` a bridge has answered is not recorded here.
  Of the 0.2.1 run it holds the counts and the three sentences that led to 0.2.2: whether the
  hub's log showed the one line at load, and whether a stopped room was asked again, is not
  recorded here. 0.2.2 was loaded by one production hub on 2026-12-25: its load log had no warning
  of the skill's, the three sentences a hub had written in another tense were typed (12 of 12
  questions right; "who stopped the music in the office" sent nothing), then six questions were
  spoken to a real device (6 of 6 right, one of them heard as "stopped the music in the office",
  which stopped the room). The run's log is kept outside this repository. The shape of a request is checked against a copy of the connector specification
  0.9.0's argument rules written by hand in [`verbs.py`](thalovant_skill_sonos/verbs.py), not
  against the specification's own vectors: the skill does not depend on that package
  ([suggestion 1](SUGGESTIONS.md#1-test-against-a-real-hub-bridge-and-speaker)).
- **The languages a hub's log line names were read in a test core, not on a hub.** The line of
  0.2.1 was read with English, French, German and Hindi
  ([`test/test_loading.py`](test/test_loading.py)). The hub that showed the fault runs eleven
  languages; the other seven were not loaded here.
- **The question to the core was asked on an in-process bus only.**
  `SonosSkill._wanted_elsewhere` sends `intent.service.intent.get` and waits one second for the
  reply. The tests run it against a real core of the hub's version
  (`test_with_music_assistant_online_a_sentence_no_other_skill_takes_is_answered_here` and the two
  beside it in [`test/test_pipeline.py`](test/test_pipeline.py)), where the reply comes back on
  the calling thread. On a hub the bus is a socket and the core answers from another thread while
  the skill's handler waits; that was not run. If the reply does not come, the sentence is handed
  back as in 0.1.0 and the question rests for five minutes.
- **How long the question takes on a hub with 40 skills** was not measured. Here, with the seven
  skills of the measurement below in one core, 7 ms (median) and 97 ms at most.
- **Not run on a hub.** The intent stages are the hub's, in the hub's order and at the hub's
  package versions, started by the tests in a local core
  ([`test/parsing.py`](test/parsing.py), `HUB`, `PROTOTYPE_CONFIG`, `ENCODER`). The speech
  recognizer in front of them, the hub's other skills beyond the six measured below, and the
  persona stages were not.
- **The 14 other locales are checked for form, not for meaning.** Their sentences load, each reads
  back as its own intent with its slots
  (`test_every_sentence_of_a_locale_reads_back_as_its_own_intent_with_its_slots` in
  [`test/test_lines.py`](test/test_lines.py)), and their dialogs hold the right placeholders
  (`thalovant-skillkit check`). Nobody who speaks those languages read them, and their sentences
  were not sent through the intent stages.
- **Speech recognition.** Every case is typed. Six hand-written cases are typed in the words a
  hub's recognizer wrote for three spoken sentences, or one step from them
  ([below](#version-021)). How often a recognizer writes another word than the one said, for
  which sentences and which voices, is not measured, and neither is what it makes of « Bureau de
  Zoé » ([suggestion 18](SUGGESTIONS.md#18-count-what-the-recognizer-writes-per-skill-sentence)).
- **The forms without a room were never seen.** "Skipped the song" and "stopped the music" are
  read because the forms with a room were written that way; no hub wrote them. The same goes
  for "stopped the music in twenty minutes" and "list my sonospeakers".

## Asked of a real household

Version 0.1.0, installed on a Thalovant hub, was asked 25 questions in English and French on
2026-12-24 by a household with several Sonos rooms, through the home bridge 0.8.0. This is a
report of that run, not a test of this repository.

What went wrong:

| Asked | Said | Cause | In 0.2.0 |
| --- | --- | --- | --- |
| "which sonos speakers do i have" | one room fewer than the household has | The room that led a group was left out: the home lists it as a `group` under its own name, and the list kept the items of kind `player` only | Every room the home lists is said (`SonosSkill._speak_list`; `test_a_room_that_leads_a_group_is_still_in_the_list` in [`test/test_dialogs.py`](test/test_dialogs.py)) |
| "skip the song in the office", on a radio station | "Your Sonos can't do that." | The home answered with the key `sonos_not_on_this_source`, which 0.1.0 did not know; it said the line of the error code | "What is playing in Office can't be skipped, as with a radio station.", and a line of its own for every answer key in all 16 locales (`NOT_ON_SOURCE`; `test_what_the_source_refuses_is_said_by_what_was_asked`, `test_no_answer_of_the_home_is_said_as_a_general_failure`) |
| « qu'est-ce qui joue dans le bureau », where the room is named "Office" | « Je n'arrive pas à joindre une enceinte Sonos appelée bureau. » | The room is sent as it was said, without its article, with the language of the sentence (`lang`) | Unchanged here: the skill holds no table of room words. The row for this sentence in [`test/test_pipeline.py`](test/test_pipeline.py) pins what is sent. The home bridge finds the room since its version 0.8.1 ([known issue 14](#known-issues)) |

What worked, in both languages: the list of rooms and of music services, a speaker's model, what
is playing, a volume set and turned up (the household limits its volume, and the answer said the
level that was reached), mute and unmute, stop, a radio station (4.5 s until the answer), pause
and resume. The median was 0.5 s from the question to the answer through the hub.

### Version 0.2.0

Version 0.2.0 was installed on the same hub on 2026-12-24 and asked questions in the same
household. Two faults of that run are recorded here; they are what 0.2.1 changes.

| Seen | Cause | In 0.2.1 |
| --- | --- | --- |
| 344 lines in the hub's log each time the skill loaded: 274 warnings "not registering template … it has no valid samples" and 70 errors "Unable to find …" | The hub runs eleven languages. The core registers every intent file for each of them: 8 of those languages have a locale whose 34 intent files for what 0.2.0 added hold comments only, and Hindi has no locale at all (69 intents and the service list). 0.1.0 already wrote 36 such errors | An intent is registered for the languages that have a sentence for it (`SonosSkill._langs_with`, `_only`), and one line says which (`registered_line`). [`test/test_loading.py`](test/test_loading.py) loads the skill in a real core with German and Hindi among its languages and reads the log |
| "Turn on the crossfade in the office" and "what is playing next in the office", asked of a room that was stopped with a radio station loaded, and "repeat this song in the office" while the station played: "What is playing in Office does not allow that." | The home answers `sonos_not_on_this_source` in both states, and the skill cannot know whether anything is audible. The line presumed it was | The lines name the source the room is set to, and "what plays next" and repeat have their own (`NOT_ON_SOURCE`; `test_what_the_source_refuses_is_said_by_what_was_asked`, `test_no_line_about_a_source_says_that_something_is_playing` in [`test/test_dialogs.py`](test/test_dialogs.py)) |

### Version 0.2.1

Version 0.2.1 ran on the same hub on the evening of 2026-12-24. The same household was asked
typed questions and, for the first time, spoken ones: a laptop played the questions to a
Thalovant Mini. The numbers were measured on the hub by Thalovant; this is a report of that
run, not a test of this repository.

**Typed**, with the household's bridge signed in to Spotify: 17 of 18 questions were right. A
track started 5.9 s after the question, an album 4.0 s, a title in French 2.8 s. The one that
was wrong, "music by an artist from Spotify", found nothing: a fault of the home bridge, not of
this skill, fixed in thalovant-home-bridge 0.8.2.

**Spoken**: 9 of 15 clips reached the speakers. The six others:

| Clips | Why |
| --- | --- |
| 1 | the test rig |
| 2 | the hub's wake check refused a real clip |
| 1 | the device did not wake |
| 2 | the hub's speech recognition wrote another tense than the one said: the last two rows below |

Three spoken questions reached no Sonos request because of the words the recognizer wrote. They
are what 0.2.2 changes:

| Said | Written by the hub | What happened | In 0.2.2 |
| --- | --- | --- | --- |
| "Thalovant, which Sonos speakers do I have?" | "which sonospeakers do I have?", seen with one voice | another skill answered | Two lines of [`sonos.discovery.intent`](thalovant_skill_sonos/locale/en-US/intents/sonos.discovery.intent) hold "sonospeakers", which is also a word of the intent's `.required` list and of [`SonosKeyword.voc`](thalovant_skill_sonos/locale/en-US/vocab/SonosKeyword.voc): the sentence says "Sonos" (`test_sonospeakers_says_sonos_so_the_question_stays_here_with_music_assistant_online` in [`test/test_gate.py`](test/test_gate.py)) |
| "Thalovant, skip the song in the office." | "skipped the song in the office." with one of two voices; with the other it was written as said and the song was skipped | no Sonos request | `(skip \| skipped) (this \| the) (song \| track) (on \| in) {speaker}` in [`sonos.next.music.intent`](thalovant_skill_sonos/locale/en-US/intents/sonos.next.music.intent); "skipped the song" and its three neighbours in its `.required` list |
| "Thalovant, stop the music in the office." | "stopped music in the office." with the other voice; with the first it was written as said and the music stopped | no Sonos request | `(stop \| stopped) (the \| ) music (on \| in) {speaker}` in [`sonos.stop.music.intent`](thalovant_skill_sonos/locale/en-US/intents/sonos.stop.music.intent); "stopped music" and "stopped the music" in its `.required` list; "stopped the movie" and its nine neighbours in its `.blacklist` |

The three sentences as the hub wrote them, in lower case and without the wake word, are cases of
`HARD` in [`test/parsing.py`](test/parsing.py) and rows of `HEARD` in
[`test/test_gate.py`](test/test_gate.py)
(`test_a_sentence_as_the_recognizer_wrote_it_is_the_request_that_was_said`).

### Versions 0.2.2 and 0.3.0

Both ran on the same hub on 2026-12-25, with the same household. The numbers were measured on
the hub by Thalovant; this is a report of those runs, not a test of this repository.

**0.2.2, typed**: the three sentences as the recognizer wrote them, their plain forms and the
statements that must stay out, 12 of 12 right. "which sonospeakers do i have" listed the six
rooms, "skipped the song in the office" went to the next track, "stopped music in the office"
stopped the room, and "who stopped the music in the office" sent no Sonos request.

**0.2.2, spoken** to a Thalovant Mini, one voice: 6 of 6 did the right thing. The hub wrote
"stopped the music in the office" for "stop the music in the office" again, and the room stopped.

**0.3.0, typed**, through the home bridge 0.8.4, after a live update from 0.2.2 (the skill
reloaded in 9.3 s, 10 languages registered, no error in the load log):

| Set | Right | Time to the answer |
| --- | --- | --- |
| Rooms, services, a speaker's model, what is playing, volume, mute, stop, in English and French, and a room that does not exist | 15 of 15 | 0.46 s to 0.93 s |
| Pause, resume and stop, a podcast by name in English and French, a podcast from TuneIn, a podcast that does not exist | 14 of 14 | median 0.79 s, 5.99 s at most (a podcast that starts) |

Every answer had the words 0.2.2 said. "Set the volume in the office to 90" set 60, the cap of
that household's bridge. Not asked of 0.3.0: anything spoken, Spotify by artist, grouping, and
more than one request at a time (the cap of four was never reached).

One question to another skill, sent while the hub reloaded this one, waited 10.5 s. The same wait
was measured with 0.2.2 and with other skills: it was the hub's, during any skill update, and not
a fault of this skill. Hub image v1.36.2 removes it: on Daily Desk on 2026-12-26, 62 questions
asked while the hub went from 0.2.2 to 0.3.0 were all answered, 0.89 s at most. Hubs on an older
image still have the wait.

## Known issues

1. **A sentence the words do not settle sends a wrong request first.** "Play the song Stand by Me
   in the kitchen" asks for "Stand" by "Me", then for "Stand by Me"
   (`SonosSkill._answer`, `_ask_again` in
   [`__init__.py`](thalovant_skill_sonos/__init__.py);
   `test_a_sentence_the_words_do_not_settle_is_asked_twice` in
   [`test/test_parsing.py`](test/test_parsing.py)). If a home really has a song "Stand" by an
   artist "Me", it plays.
2. **"The" before a title is dropped where a line allows an article there.** "Play The Daily
   podcast" asks for "Daily" (`HARD` in [`test/parsing.py`](test/parsing.py) holds the case with
   the value the skill sends).
3. **A room named with "in" or "on" inside it is split at the last one**
   ("Room on the Roof"), [`lines.py`](thalovant_skill_sonos/lines.py), `OwnLines.read`.
4. **With Music Assistant online, a room only Music Assistant knows gets "no such speaker"** for a
   sentence about volume, mute, pause, stop, resume, repeat, shuffle or grouping
   (`SonosSkill._ours`; `test_music_assistant_online_leaves_what_names_a_room_and_is_not_its_own`
   in [`test/test_gate.py`](test/test_gate.py)). The hub cannot know which system a room belongs
   to ([suggestion 8](SUGGESTIONS.md#8-let-the-router-say-which-music-system-a-room-belongs-to)).
5. **A sentence another skill hands back arrives in lower case**, so its title is sent as
   "rumours" ([suggestion 2](SUGGESTIONS.md#2-hand-a-sentence-back-in-the-letters-it-was-said-in-in-the-kit)).
   What this skill hands back keeps its letters (`SonosSkill.pass_on`;
   `test_a_sentence_is_handed_back_in_the_letters_it_was_said_in`).
6. **One handler thread waits for one home**, up to 16.5 s for one request (3 s for the router to
   take it, then 13.5 s for the answer) and up to 33 s for a sentence that is asked for twice,
   **and four at most wait at once on a hub** (`SonosSkill._ask`; `ConnectorLink.ask` and `MAX_IN_FLIGHT` in
   `thalovant_skillkit.connector`). A fifth sentence that arrives while four homes are still
   waiting is told "Too many requests right now. Try again in a moment." and is not sent
   (`test_a_fifth_household_asking_while_four_wait_is_told_to_try_again` in
   [`test/test_connector.py`](test/test_connector.py)). The four places are the hub's, not a
   home's: four slow homes keep every other home out until one of them ends. Until 0.2.2 there
   was no cap, and a hub with five handler threads would have had none left to deliver an
   answer. `test_one_home_that_never_answers_does_not_hold_another_back` in
   [`test/test_households.py`](test/test_households.py) shows that a second home is not held
   back by a first
   ([suggestion 7](SUGGESTIONS.md#7-do-not-block-a-handler-thread-while-a-home-answers)).
7. **In a home with Sonos and no other link, a few sentences meant for another system are read
   as Sonos sentences**: "what's playing on the TV" asks what plays in a room called "TV". See
   [the examples below](#sentences-of-the-other-skills).
8. **The 14 other locales have no word lists and no sentence for what 0.2.0 added**: each has 110
   word-list files that hold one comment line and 34 intent files that hold two, because the
   kit's locale check wants the same files in every locale
   (`test_every_intent_file_exists_in_every_locale_and_nothing_else_does` in
   [`test/test_contract.py`](test/test_contract.py),
   `test_an_intent_without_sentences_in_a_language_is_a_file_that_says_so` in
   [`test/test_lines.py`](test/test_lines.py)). Since 0.2.1 such a file is not handed to the
   core for that language, and one line of the hub's log says how many intents each language
   has ([suggestion 10](SUGGESTIONS.md#10-let-a-locale-leave-an-intent-out)).
9. **140 dialogs are English in the 14 other locales**, and 14 say only that something failed
   ([the list](REFERENCE.md#languages)).
10. **"All rooms" is sent as a room.** "Stop the music in all rooms" and « arrête la musique dans
    toutes les pièces » ask the home for a speaker of that name
    ([suggestion 11](SUGGESTIONS.md#11-a-request-for-every-room-at-once)).
11. **`intents.yml` can turn red without a change here**: it compares this skill's published
    sentences with the other skills of the fleet, and fails when one of them later publishes the
    same sentence ([`.github/CI.md`](.github/CI.md)).
12. **A duration of mixed units is not read**: "an hour and a half", "90 seconds" as a sleep
    timer, "one minute thirty" as a jump. The skill says the range it takes (`error.sleep`,
    `error.seek`; `slots.minutes`, `slots.seconds` in
    [`slots.py`](thalovant_skill_sonos/slots.py)).
13. **A skill that matches a sentence and then declines it is not seen by the question to the
    core.** With Music Assistant online, "pause" in a home without a screen is matched by the
    Media skill, which hands it back; this skill is not asked again and nobody answers
    ([the numbers](#sentences-of-this-skill)).
14. **A room said in another language than its name is found by the home bridge, not here.** The
    household names its rooms in the Sonos app; a person who speaks French says « le bureau » for
    a room named "Office". The skill sends "bureau" and the language of the sentence. A bridge
    older than 0.8.1 answers that no speaker has that name
    ([above](#asked-of-a-real-household)); 0.8.1 finds the room, and takes a household's own
    words in its `[adapters.sonos.room_names]` setting. That side is not tested here.
15. **Only three forms a speech recognizer wrote are read, and in English only**: "sonospeakers",
    "skipped" and "stopped", in the lines named [above](#version-021). Any other word a
    recognizer writes in place of the one said makes a sentence of no skill, as these three did
    until 0.2.2. The words are wrong before they reach the skill
    ([suggestion 17](SUGGESTIONS.md#17-teach-the-hubs-speech-recognition-sonos-speakers-and-the-imperative)).
16. **A statement in the past tense that has the form of a line is a request.** "Stopped the
    music in the office" stops the music in the office, and "skipped the song in the office"
    skips a song: that is the point of 0.2.2, and the skill cannot tell a tense the recognizer
    made up from one a person meant. A sentence with more words around it ("I stopped the music
    in the office", "stopped the music in the kitchen 5 minutes ago") is no line and is kept away
    by a word list (`NOT_A_STOP`, `STATEMENTS` in [`test/test_gate.py`](test/test_gate.py);
    [the measurement](#the-forms-of-022-beside-the-other-skills)).
17. **"Stop", "skip" or "next" in another role is a request** when the prototype stage hands the
    sentence to this skill: "who can stop the music" stops the music, "I will stop the music in
    the office" stops it without the room (a stage that only names the intent hands over no
    slot), "did you skip the song" skips one
    ([measured beside six other skills](#the-forms-of-022-beside-the-other-skills), with the
    lines of 0.2.2; those three words have been in the `.required` lists since 0.1.0). A word
    list says which words a sentence holds, not what they do in it
    ([suggestion 19](SUGGESTIONS.md#19-read-a-transport-verb-only-where-a-request-has-it)).
18. **A room that is literally named "Ago" is skipped and stopped by its name, on a hub by the
    slower way.** "Ago" is a phrase of
    [`sonos.next.music.blacklist`](thalovant_skill_sonos/locale/en-US/intents/sonos.next.music.blacklist),
    `sonos.stop.music.blacklist` and `sonos.sleep.after.blacklist`, to keep "a moment ago" away.
    Since 0.3.0 the skill does not count a time word that directly follows the room's
    preposition ("in the Ago room", "on Ago"): `TIME_WORDS` and
    `SonosSkill._rooms_named_like_a_time_left_out`
    (`test_a_room_called_ago_is_skipped_and_stopped_by_its_name`, and
    `test_a_time_still_keeps_the_sentence_away_also_beside_a_room_called_ago` for "two days ago",
    "ages ago", "three songs ago" beside such a room, in [`test/test_gate.py`](test/test_gate.py);
    found by CodeRabbit on pull request 5). What is left: the intent stages read the same list
    and cannot tell a room from a time, so on a hub no stage gives the skill this sentence; the
    skill's fallback reads it (`SonosSkill.can_answer`), after every published intent of the hub
    has had it. Checked in the tests only, not on a hub
    ([suggestion 20](SUGGESTIONS.md#20-let-a-word-list-leave-a-rooms-name-alone)).
19. **"Skipped the song on the music player" and "stopped the music on the music player" are
    read from a published line, without a room.** The lines with a room,
    `(skip | skipped) (this | the) (song | track) (on | in) {speaker}` and
    `(stop | stopped) (the | ) music (on | in) {speaker}`, also read "the music player", which
    names no room (`slots.NOT_ROOMS`), while the same tense without a room is read and not
    published (found by CodeRabbit on pull request 5). By design, and said so where the unpublished
    lines are described ([`handed_back/README.md`](thalovant_skill_sonos/handed_back/README.md)):
    an intent line cannot say what its slot may hold, and the sentence is the request the same
    words make in the tense that was said. "Skip the song on the music player" is a published line too, and
    both become a skip without a room; with Music Assistant online the other skills are asked
    first for both
    (`test_the_music_player_after_skipped_or_stopped_is_the_request_it_is_after_skip_or_stop`
    in [`test/test_gate.py`](test/test_gate.py)). Taking the past tense out of the lines with a
    room would undo 0.2.2.

## Parsing

Measured with [`test/parsing.py`](test/parsing.py) (`python test/parsing.py --per-intent`), which
starts a real OpenVoiceOS core with the stages of a Thalovant hub and a simulated router, sends
each sentence as a home with Sonos online, and compares the request that reaches the router with
the expected one, value by value and letter for letter. `test/test_parsing.py` runs the same
cases in CI.

The stages, in the order a hub asks them: stop (high), converse, Padatious (high confidence only,
0.95), Adapt (high), model2vec prototypes (0.85), the persona (high), prototypes again (0.8), the
skills' fallbacks (low band), the persona (low). The template engine comes before the prototype
stage. Package versions of the run: ovos-core 3.7.5a1, ovos-padatious 2.3.2a1,
ovos-m2v-pipeline 0.38.0a1, ovos-workshop 9.10.1a1, Python 3.14. The English rows were measured
again for 0.2.2, on the same versions, before its word lists were narrowed
([what was run](#what-was-run)); the French rows are those of 0.2.0, since no French sentence
changed.

The cases:

- **generated**: every sentence the published English and French intent lines stand for (each
  alternative, each optional part), with a concrete room, title, artist, service, level and
  duration in the slots: 3,810 English, 5,002 French (0.1.0: 1,207 and 1,259; 0.2.0 and
  0.2.1: 3,767 English). The values
  hold capitals, accents, apostrophes, figures and signs ("Zoé's Office", "Été 67", "AC/DC", "99%
  Invisible", a service no list holds, "minus 3", "half an hour").
- **read, not published**: the sentences of `handed_back/`: 78 English, 124 French (0.1.0: 25
  and 65; 0.2.0 and 0.2.1: 72 English).
- **hard**: written by hand for what a line cannot show (a title with "by", "de" or "in" in it,
  all capitals, a service after "on", "set the bass to -5", « d'une demi-heure », the three
  sentences [asked of a real household](#asked-of-a-real-household), and six in the words a
  hub's speech recognition wrote or one step from them, [above](#version-021)): 63 English, 47
  French (0.1.0: 30 and 27; 0.2.0 and 0.2.1: 57 English).

A request is right when the verb and every argument are the expected ones.

| Cases | Stages | Tried | Matched | Right intent | Request right |
| --- | --- | --- | --- | --- | --- |
| English, generated | hub order | 3,810 | 3,810 | 3,810 | 3,810 |
| English, generated | Padatious alone | 3,810 | 3,807 | 3,807 | 3,807 |
| English, generated | prototypes alone | 3,810 | 3,309 | 3,309 | 3,309 |
| English, read not published | hub order | 78 | 78 | 78 | 78 |
| English, read not published | Padatious alone | 78 | 12 | 12 | 12 |
| English, read not published | prototypes alone | 78 | 66 | 66 | 66 |
| English, hard | hub order | 63 | 63 | 63 | 63 |
| English, hard | Padatious alone | 63 | 63 | 63 | 63 |
| English, hard | prototypes alone | 63 | 40 | 40 | 40 |
| French, generated | hub order | 5,002 | 5,002 | 5,002 | 5,002 |
| French, generated | Padatious alone | 5,002 | 5,002 | 5,002 | 5,002 |
| French, generated | prototypes alone | 5,002 | 4,221 | 4,221 | 4,221 |
| French, read not published | hub order | 124 | 124 | 124 | 124 |
| French, read not published | Padatious alone | 124 | 16 | 16 | 16 |
| French, read not published | prototypes alone | 124 | 69 | 69 | 69 |
| French, hard | hub order | 47 | 47 | 47 | 47 |
| French, hard | Padatious alone | 47 | 44 | 44 | 44 |
| French, hard | prototypes alone | 47 | 20 | 20 | 20 |

What the table says:

- **On a hub, every case ends as the right request.** In hub order the template engine took
  3,807 of the 3,810 generated English sentences and 5,002 of the 5,002 French ones; the
  prototype stage took 2 and 0, the skill's fallback 1 and 0. Of the sentences read but not
  published, the fallback took 9 English and 40 French, the prototype stage 57 and 68, the
  template engine 12 and 16. The six hard cases of 0.2.2 were taken by the template engine.
- **The template engine's count moves by a few from one start to the next**, because it is trained
  at each start: alone it matched 3,762 then 3,763 of the 3,767 English generated sentences and 5,001 then 5,002
  of the 5,002 French ones in two runs of 0.2.0, 14 then 10 of the 72 English sentences
  read but not published and 20 then 16 of the 124 French ones. The hub-order result was the same
  in both runs: every case right. The prototype stage's counts did not move. For French the last
  of those runs is shown; for English the one run of 0.2.2.
- **The per-intent counts of the prototype stage alone are not comparable with those of 0.2.0.**
  The slots are filled from pools in turn, so the 43 English sentences 0.2.2 adds give most
  later sentences another room or title than they had. `what.is.playing` went from 36 of 38 to
  32 of 38 and `seek.back` from 302 of 352 to 310 with no line of theirs changed.
- **The slots a stage hands over are not what was said.** Taken as they come, as the original
  skill did, they give 1,904 of the 3,810 English requests right letter for letter and
  2,717 of the 5,002 French ones (3,647 and 4,779 when capitals are ignored): the template engine
  hands every slot in lower case ("rumours", "zoé's office"). The skill reads the sentence again
  against its own lines ([`lines.py`](thalovant_skill_sonos/lines.py)).
- **The prototype stage alone misses 501 of 3,810 English sentences and 781 of 5,002 French
  ones**: long titles, and short sentences that are mostly a room. It is not asked alone on a
  hub. What it matches ends on the right intent.
- **The generated sentences the template engine alone misses** (3 English, 0 French in the last
  run) name a music service it has no example of ("play Radiolab podcast from Community Radio
  Plus on sonos"); its score falls under 0.95 and the prototype stage or the fallback takes
  the sentence.

Where a value is changed, and only there: [`slots.py`](thalovant_skill_sonos/slots.py), tested in
[`test/test_slots.py`](test/test_slots.py). Names are compared without regard to case or accents
(`fold_words`), in the code and in the tests alike; no test lower-cases a value to make it pass.

### Per intent

The generated sentences of each intent file: how many end as the right request in hub order, and
how many each stage matches when it is asked alone. English as measured for 0.2.2, French as
measured for 0.2.0. The prototype stage alone matches no
grouping sentence (two rooms and little else) and 14 of the 144 French sentences that start a
track; the template engine reads them.

| Intent | English: tried | right, hub order | matched, Padatious alone | matched, prototypes alone | French: tried | right, hub order | matched, Padatious alone | matched, prototypes alone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `album` | 31 | 31 | 31 | 21 | 69 | 69 | 69 | 18 |
| `artist` | 32 | 32 | 32 | 21 | 32 | 32 | 32 | 17 |
| `discovery` | 51 | 51 | 51 | 51 | 26 | 26 | 26 | 26 |
| `group` | 3 | 3 | 3 | 0 | 5 | 5 | 5 | 0 |
| `group.all` | 25 | 25 | 25 | 25 | 10 | 10 | 10 | 8 |
| `mute` | 56 | 56 | 56 | 45 | 17 | 17 | 17 | 13 |
| `next.music` | 59 | 59 | 59 | 53 | 66 | 66 | 66 | 58 |
| `night.off` | 24 | 24 | 24 | 22 | 18 | 18 | 18 | 17 |
| `night.on` | 24 | 24 | 24 | 24 | 18 | 18 | 18 | 17 |
| `pause.music` | 11 | 11 | 11 | 10 | 10 | 10 | 10 | 10 |
| `playlist` | 112 | 112 | 110 | 73 | 128 | 128 | 128 | 34 |
| `podcast` | 24 | 24 | 23 | 14 | 48 | 48 | 48 | 11 |
| `previous.music` | 42 | 42 | 42 | 41 | 67 | 67 | 67 | 58 |
| `repeat.off` | 28 | 28 | 28 | 26 | 27 | 27 | 27 | 26 |
| `repeat.on` | 29 | 29 | 29 | 25 | 20 | 20 | 20 | 19 |
| `resume.music` | 19 | 19 | 19 | 14 | 14 | 14 | 14 | 13 |
| `service` | 14 | 14 | 14 | 14 | 10 | 10 | 10 | 10 |
| `shuffle.off` | 24 | 24 | 24 | 20 | 27 | 27 | 27 | 26 |
| `shuffle.on` | 24 | 24 | 24 | 18 | 17 | 17 | 17 | 16 |
| `speaker.info` | 13 | 13 | 13 | 11 | 10 | 10 | 10 | 10 |
| `speech.off` | 36 | 36 | 36 | 36 | 54 | 54 | 54 | 52 |
| `speech.on` | 36 | 36 | 36 | 35 | 54 | 54 | 54 | 52 |
| `station` | 46 | 46 | 46 | 38 | 26 | 26 | 26 | 16 |
| `stop.music` | 15 | 15 | 15 | 10 | 6 | 6 | 6 | 5 |
| `track` | 64 | 64 | 64 | 36 | 144 | 144 | 144 | 14 |
| `tv` | 32 | 32 | 32 | 27 | 12 | 12 | 12 | 11 |
| `ungroup` | 4 | 4 | 4 | 2 | 4 | 4 | 4 | 2 |
| `unmute` | 32 | 32 | 32 | 25 | 24 | 24 | 24 | 21 |
| `volume.down` | 38 | 38 | 38 | 33 | 32 | 32 | 32 | 29 |
| `volume.louder` | 54 | 54 | 54 | 50 | 40 | 40 | 40 | 37 |
| `volume.quieter` | 54 | 54 | 54 | 52 | 40 | 40 | 40 | 39 |
| `volume.set` | 64 | 64 | 64 | 44 | 64 | 64 | 64 | 49 |
| `volume.up` | 38 | 38 | 38 | 31 | 32 | 32 | 32 | 29 |
| `what.is.playing` | 38 | 38 | 38 | 32 | 46 | 46 | 46 | 41 |
| `which.artist` | 34 | 34 | 34 | 33 | 42 | 42 | 42 | 39 |
| **the intents of 0.1.0** | **1,230** | **1,230** | **1,227** | **1,012** | **1,259** | **1,259** | **1,259** | **843** |
| `bass.down` | 32 | 32 | 32 | 27 | 56 | 56 | 56 | 44 |
| `bass.set` | 32 | 32 | 32 | 21 | 64 | 64 | 64 | 43 |
| `bass.up` | 32 | 32 | 32 | 24 | 40 | 40 | 40 | 30 |
| `battery` | 30 | 30 | 30 | 28 | 23 | 23 | 23 | 20 |
| `buttons.lock` | 48 | 48 | 48 | 45 | 54 | 54 | 54 | 53 |
| `buttons.unlock` | 48 | 48 | 48 | 45 | 72 | 72 | 72 | 72 |
| `crossfade.off` | 68 | 68 | 68 | 64 | 56 | 56 | 56 | 55 |
| `crossfade.on` | 68 | 68 | 68 | 66 | 42 | 42 | 42 | 42 |
| `light.off` | 26 | 26 | 26 | 26 | 57 | 57 | 57 | 50 |
| `light.on` | 26 | 26 | 26 | 26 | 38 | 38 | 38 | 33 |
| `line.in` | 170 | 170 | 170 | 128 | 99 | 99 | 99 | 81 |
| `loudness.off` | 20 | 20 | 20 | 19 | 48 | 48 | 48 | 48 |
| `loudness.on` | 20 | 20 | 20 | 18 | 36 | 36 | 36 | 35 |
| `queue.add` | 58 | 58 | 58 | 48 | 80 | 80 | 80 | 59 |
| `queue.clear` | 22 | 22 | 22 | 19 | 48 | 48 | 48 | 48 |
| `queue.next` | 47 | 47 | 47 | 30 | 70 | 70 | 70 | 27 |
| `queue.next.up` | 75 | 75 | 75 | 67 | 50 | 50 | 50 | 44 |
| `repeat.one` | 92 | 92 | 92 | 85 | 100 | 100 | 100 | 91 |
| `seek.back` | 352 | 352 | 352 | 310 | 256 | 256 | 256 | 209 |
| `seek.forward` | 312 | 312 | 312 | 276 | 176 | 176 | 176 | 123 |
| `seek.restart` | 64 | 64 | 64 | 59 | 160 | 160 | 160 | 145 |
| `sleep.after` | 76 | 76 | 76 | 70 | 84 | 84 | 84 | 75 |
| `sleep.cancel` | 60 | 60 | 60 | 59 | 105 | 105 | 105 | 102 |
| `sleep.set` | 176 | 176 | 176 | 176 | 1,260 | 1,260 | 1,260 | 1,256 |
| `sleep.status` | 53 | 53 | 53 | 51 | 62 | 62 | 62 | 61 |
| `speech.level` | 192 | 192 | 192 | 176 | 96 | 96 | 96 | 84 |
| `subwoofer.off` | 24 | 24 | 24 | 22 | 128 | 128 | 128 | 121 |
| `subwoofer.on` | 24 | 24 | 24 | 21 | 64 | 64 | 64 | 61 |
| `surround.off` | 96 | 96 | 96 | 88 | 96 | 96 | 96 | 90 |
| `surround.on` | 96 | 96 | 96 | 85 | 48 | 48 | 48 | 46 |
| `transfer` | 45 | 45 | 45 | 45 | 95 | 95 | 95 | 72 |
| `treble.down` | 32 | 32 | 32 | 27 | 28 | 28 | 28 | 23 |
| `treble.set` | 32 | 32 | 32 | 22 | 32 | 32 | 32 | 19 |
| `treble.up` | 32 | 32 | 32 | 24 | 20 | 20 | 20 | 16 |
| **the intents added in 0.2.0** | **2,580** | **2,580** | **2,580** | **2,297** | **3,743** | **3,743** | **3,743** | **3,378** |
| **all** | **3,810** | **3,810** | **3,807** | **3,309** | **5,002** | **5,002** | **5,002** | **4,221** |

### Rooms no stage was told about

No room is registered with any stage. A hub serves many homes, and the rooms of one home as a
hub-wide list make another home's sentence score lower than no list at all. Sentences with rooms
the stages had never seen, on the hub's versions, prototype thresholds 0.85 and 0.8, measured
for 0.1.0 and not repeated:

| Sentence | Prototype score | Prototypes alone | Hub order |
| --- | --- | --- | --- |
| next in the Séjour | 0.552 | missed | right, by the fallback or the template engine |
| next on office | 0.501 | missed | right, by the fallback or the template engine |
| Previous on Office | 0.646 | missed | right (`Office`) |
| next song in the Séjour | 0.941 | right | right |
| pause the music in the Séjour | 0.963 | right | right |
| stop the music in Bureau de Zoé | 0.813 | right | right |
| resume the music in the Cuisine | 0.902 | right | right |
| previous song in the Cuisine | 0.893 | right | right |
| play track Formidable by Stromae in Cuisine | 0.851 | right | right |
| play the song Formidable by Stromae in the Cuisine | 0.802 | right | right |
| play the album Racine carrée in the Séjour | 0.818 | right | right |
| play the station FIP in Bureau de Zoé | 0.717 | missed | right |
| turn up the volume in the Séjour | 0.952 | right | right |
| set the volume to 30 in the Cuisine | 0.759 | missed | right |
| mute the Séjour | 0.851 | matched, no room extracted: handed back | right |
| what is playing in the Bureau de Zoé | 0.729 | missed | right |
| group the Séjour with the Cuisine | 0.683 | missed | right |
| turn on night mode in the Séjour | 0.955 | right | right |
| pause Bureau de Zoé | 0.489 | missed | missed: no such line |
| pause the Bureau de Zoé | 0.570 | missed | missed: no such line |
| shuffle on in the Cuisine | 0.649 | missed | missed: no such line. In a later start the template engine scored "shuffle on in the kitchen" above its threshold and the request was right |
| suivante dans le Séjour | 0.721 | missed | right |
| chanson suivante dans le Séjour | 0.906 | right | right |
| mets la musique en pause dans le Bureau de Zoé | 0.768 | missed | right |
| arrête la musique dans la Cuisine | 0.857 | right | right |
| reprends la musique dans le Séjour | 0.936 | right | right |
| chanson précédente dans la Cuisine | 0.830 | right | right |
| joue la chanson Formidable de Stromae dans la Cuisine | 0.681 (as "artist") | missed | right |
| joue l'album Racine carrée dans le Séjour | 0.762 | missed | right |
| mets la radio FIP dans le Bureau de Zoé | 0.691 | missed | right |
| monte le son dans le Séjour | 0.933 | right | right |
| mets le volume à 30 dans la Cuisine | 0.688 | missed | right |
| coupe le son dans le Séjour | 0.921 | right | right |
| qu'est-ce qui joue dans le Bureau de Zoé | 0.711 | missed | right |
| groupe le Séjour avec la Cuisine | 0.672 | missed | right |
| active le mode nuit dans le Séjour | 0.944 | right | right |
| active la lecture aléatoire dans la Cuisine | 0.888 | right | right |
| pause dans le Bureau de Zoé | 0.465 (as "TV") | missed | right since the short forms were added, by the fallback |

English: 12 of 21 right with the prototype stage alone, 18 of 21 in hub order. French: 8 of 17
alone, 17 of 17 in hub order with the short forms.

What was done about it, and why:

- **The template engine is asked first.** That is the hub's own order; nothing had to change. It
  reads the room from the line, whatever the room is called.
- **Three short forms are unpublished lines** ("next / previous / pause in {speaker}", and the
  French ones). The template engine's score for "next on office" was 0.933 to 0.942 in one
  training, 0.878 to 0.884 in the next, and above 0.95 in a third: around its threshold. As
  unpublished lines the skill's fallback claims them every time
  (`test_a_room_no_stage_was_ever_told_about_reaches_the_home`).
- **Required words per intent** (`.required`) keep the prototype stage's far guesses away from the
  skill, instead of a room list pulling the right sentences in.
- **Not done: a room list of any kind**, and no line "pause {speaker}" without "in": it would
  also read "pause the video" in a home with Sonos.
- The room is sent as it was said; the home's bridge resolves it.

### The original skill's three failing parsing tests

The original's last CI run on its main branch had three failing end-to-end tests. Each has a test
here that passes; none is skipped or marked as an expected failure.

| Original test | Here | Why it is not the same test |
| --- | --- | --- |
| `test_every_english_template_on_alternate_pipelines[m2v-prototype-…]` | `test_every_english_line_ends_on_its_intent_whichever_stage_takes_it` | The original wanted every line matched by the prototype stage alone. That stage alone still misses 501 of the 3,810 of this version, by its nature. The test asks what a hub needs: every line right in hub order, and no line given a wrong intent by the prototype stage. |
| `test_service_slot_accepts_runtime_advertised_names` | `test_a_service_the_list_does_not_hold_is_sent_as_it_was_said` | The original expected `community radio plus`; the request now holds "Community Radio Plus", as said. |
| `test_m2v_classifier_hydrates_freeform_entities` | `test_a_sentence_from_the_prototype_stage_reaches_the_home_with_its_slots` | Same sentence kind, checked on the request that reaches the router. |

Three tests of `test/test_parsing.py` skip themselves when the hubs' encoder cannot be downloaded
(a machine without network): the prototype-stage ones. They ran in every run counted below.

The original's `_hydrate_message_entities` ran when a stage handed the handler no slot at all
(the prototype stage): it parsed the sentence again with a second template engine, took that
engine's slots, and called another handler when that engine named another intent. It did nothing
for a sentence the template engine had matched, so the lower case stayed. What survives is its
purpose, not its code: the skill reads every sentence against its own lines (`lines.OwnLines`),
whichever stage matched, with a plain pattern per line and no second engine. That reading gives
the slots as said and corrects the intent; the stage's slots are used only for a sentence that is
none of the skill's lines.

## Beside the other skills of a hub

Measured on one laptop with seven skills in one core: this skill, and the Music Assistant, Media,
Home, Volume, Alarm and Timer skills at the versions a hub runs, on the hub's stages and package
versions. The router is simulated and answers every request with "not found". Each sentence is
sent as a new home in one of three states: **Sonos only** (a Sonos link online, no other link),
**all online** (Sonos, Music Assistant, a media server and Home Assistant links online) and **no
Sonos link** (the three others online). The measuring tool is not in this repository: it loads
the other skills, which this repository does not depend on.

What is not measured for this version:

- **French, all online.** The run was stopped to release this version. The 199 French sentences
  0.1.0 handed to nobody were not counted again; the English number below and the three tests of
  the question in [`test/test_pipeline.py`](test/test_pipeline.py) are what stands for them
  ([suggestion 12](SUGGESTIONS.md#12-measure-french-beside-the-other-skills-with-all-links-online)).
- **The other skills' sentences with all online, and every French row**, were measured one
  change before the last: with the skills' fallbacks still among the stages the core is asked
  about, and before the two shortened French sleep-timer lines. The English rows of a Sonos-only
  home and the English row "all online" of this skill's own sentences are of this version.

### Sentences of this skill

Every English and French case of the [parsing](#parsing) section.

| Home | Who answered | English, 0.1.0 | English, 0.2.0: the intents of 0.1.0 | English, 0.2.0: the new intents | French, 0.1.0 | French, 0.2.0: the intents of 0.1.0 | French, 0.2.0: the new intents |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Sonos only | tried | 1,262 | 1,264 | 2,632 | 1,351 | 1,351 | 3,568 |
| Sonos only | this skill | 1,262 | 1,264 | 2,632 | 1,349 | 1,349 | 3,567 |
| Sonos only | this skill, request right letter for letter | 1,244 | 1,247 | 2,612 | 1,320 | 1,318 | 3,550 |
| Sonos only | the Volume skill | 0 | 0 | 0 | 2 | 2 | 0 |
| Sonos only | the Timer skill | 0 | 0 | 0 | 0 | 0 | 1 |
| all online | tried | 1,262 | 1,264 | 2,632 | 1,351 | not measured | not measured |
| all online | this skill (every request right) | 966 | 1,016 | 2,518 | 957 | | |
| all online | the Music Assistant skill | 239 | 236 | 113 | 187 | | |
| all online | no skill | 45 | 0 | 0 | 199 | | |
| all online | the Media skill | 6 | 9 | 1 | 6 | | |
| all online | the Home skill | 6 | 3 | 0 | 0 | | |
| all online | the Volume skill | 0 | 0 | 0 | 2 | | |

What is left, with examples:

- **Sonos only, 37 English and 51 French requests not right letter for letter.** Another skill's
  intent matched the sentence first (Music Assistant 34 and 41, Media 3 and 7) and handed it back
  in lower case; "play the album Rumours on the Kitchen" arrives as `rumours`, `kitchen`
  (known issue 5). Every other value of these requests is right.
- **Sonos only, 2 French sentences go to the Volume skill**: « baisse le volume de la Cuisine »,
  « baisse le son de l'Entrée ». Its own intent matches them first and it never hands back.
- **Sonos only, 1 French sentence went to the Timer skill**: « mets une minuterie de sommeil d'une
  demi-heure » started a kitchen timer. The two shortened forms are lines of this version
  (« d'une heure », « d'une demi-heure ») and the template engine now takes them in the
  [parsing](#parsing) run; beside the Timer skill that was not run again.
- **All online, Music Assistant answers 349 English sentences**, 296 of which start music, skip a
  track, queue a title or move the music: its skill has a line for them, which is the rule.
- **All online, no English sentence is left without an answer** (45 in 0.1.0). The core was
  asked about 443 sentences; for 147 it named no other skill and this skill answered: "next track
  on the Kitchen", "add Formidable to the queue on the Living Room", "what music plays next",
  "list my music service", "transfer the music from the Séjour to Bedroom 2", "what is the
  current music".
- **All online, another skill answers 13 English sentences wrongly**: "pause music", "resume
  music", "stop music", "go back to the previous song", "stop repeating the queue" and "go back
  10 seconds on the Living Room" (Media, 10: its own intent matches, and it looks for a film);
  "turn on repeat", "turn on shuffle", "turn off shuffle" (Home, 3: its own intent matches and
  Home Assistant has no such device). The core names them as the skill that would take the
  sentence, which is true ([known issue 13](#known-issues)).

### The question to the core

Asked 443 times in the English run with all online, by this skill and no other: no reply was
missed; the core answered in 7 ms (median), 64 ms for 95 in 100 and 97 ms at most, with seven
skills loaded on a laptop that was also running the measurement. With the skills' fallbacks among
the stages asked, the Home skill's fallback claimed six sentences ("turn on repeat mode", "turn
on shuffle mode") and answered that Home Assistant was taking too long; with the intent stages
only (`PROBE_STAGES`) three are left, the ones its own intent matches.

### Sentences of the other skills

Every sentence of the six other skills in the fleet's sentence index, with a value in each slot:
how many this skill answered.

| Sentences of | Home | English tried | Answered here, 0.1.0 | 0.2.0 | French tried | Answered here, 0.1.0 | 0.2.0 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| the Music Assistant skill | Sonos only | 308 | 69 | 97 | 865 | 105 | 138 |
| the Media skill | Sonos only | 1,211 | 28 | 44 | 1,420 | 75 | 151 |
| the Home skill | Sonos only | 2,475 | 0 | 0 | 2,695 | 0 | 0 |
| the Volume skill | Sonos only | 945 | 0 | 0 | 274 | 2 | 2 |
| the Alarm skill | Sonos only | 425 | not measured | 0 | 388 | not measured | 0 |
| the Timer skill | Sonos only | 378 | not measured | 0 | 518 | not measured | 0 |
| the Music Assistant skill | all online | 308 | 1 | 3 | 865 | 2 | not measured |
| the Media skill | all online | 1,211 | 8 | 24 | 1,420 | 0 | not measured |
| the Home skill | all online | 2,475 | 0 | 0 | 2,695 | 0 | not measured |
| the Volume skill | all online | 945 | 0 | 0 | 274 | 2 | not measured |
| the Alarm skill | all online | 425 | not measured | 0 | 388 | not measured | not measured |
| the Timer skill | all online | 378 | not measured | 0 | 518 | not measured | not measured |

In a home with Sonos only, the other skill has no link and hands its sentence back; this skill
then reads it. Most of what it answers is what the person wants from the only music system of
the home: "next song", "pause the music", "what is playing", « chanson suivante », « joue l'album
… sur le Séjour ». The numbers went up with the new requests, which read more of those sentences:
"repeat this song", "restart this song", "clear the queue", "play Formidable next", "move the
music to the kitchen". What is wrong, with examples:

- **A word that is no room was sent as the room** in 9 English and 15 French sentences of the
  Music Assistant skill in 0.1.0 ("mute the music player", "ungroup the speakers", « baisse le
  son de la musique », « coupe le son sur le lecteur de musique »). Now 2 and 2:

  | Sent as the room | English, 0.1.0 | 0.2.0 | French, 0.1.0 | 0.2.0 |
  | --- | --- | --- | --- | --- |
  | the music or its player ("music player", "speakers", « musique », « lecteur de musique ») | 8 | 0 | 13 | 0 |
  | a room with "speaker" around it ("Zoé Bérubé speaker", « enceinte le Séjour ») | 1 | 2 | 1 | 1 |
  | « toutes les pièces » | | | 1 | 1 |

  The words are a closed list (`slots.NOT_ROOMS`). "All rooms" is not in it on purpose
  ([known issue 10](#known-issues)).
- **"the tv" is read as a room**, in a home with Sonos and no media server: "what's playing on the
  tv" (16), "set the volume of the tv to 30" (12); « qu'est-ce qui passe sur la télé » (16),
  « mets le volume de la télé à 30 » (32). A Sonos room can be called "TV", so the word is not
  refused.
- **A screen's name is read as a room for a jump**: "go back 30 seconds on the French" (16
  English, 76 French, where the measuring tool also put a word where a number goes and the skill
  said the range it takes). In a home with Sonos only, a jump "on" a name is a jump in that room.
- **All online: 8 English sentences of the Media skill**, "what's playing on the French tv": its
  own intent does not match a screen name of two words and the sentence reaches this skill. 16
  more are the jump above, with a number the tool filled wrongly in that run. 3 sentences of the
  Music Assistant skill are answered here because the core names no skill for them ("mute the
  music in the Zoé Bérubé", "repeat the queue", "repeat this track").
- **2 French sentences of the Volume skill**: « baisse le son de Formidable », « baisse le volume
  de la lampe du salon ». "de …" reads as a room here.

### Sentences that belong to another skill

51 English and 40 French sentences written to look like this skill's and belong to another, or
the reverse, in the three kinds of home (French with all online: before the last two fixes).

| Sentence | No Sonos link | Sonos only | All online |
| --- | --- | --- | --- |
| "set a timer for 30 minutes", "set a pizza timer for twenty minutes", "cancel the timer", "restart the timer" | Timer | Timer | Timer |
| "set a sleep timer for 30 minutes" (also "… in the kitchen"), "cancel the sleep timer", "how long is left on the sleep timer", "stop the music in 30 minutes" | Timer ("Sleep timer set for thirty minutes."), Media for the last; never this skill | this skill | this skill |
| "set an alarm for 7 am", "wake me up in 30 minutes" | Alarm | Alarm | Alarm |
| "turn off the light", "turn off the kitchen light", "turn on the light" | Home | no skill (no Home link) | Home |
| "turn off the status light on the kitchen speaker", "turn off the status light in the kitchen", "turn off the sonos light" | not this skill | this skill | this skill |
| "skip forward 30 seconds", "go back 10 seconds", "fast forward 2 minutes" | Media | no skill | Media |
| "skip forward 30 seconds in the kitchen", "… in this song", "rewind 15 seconds on the sonos" | not this skill | this skill | this skill |
| "what's the battery", "what is the battery level" | not this skill | no skill | no skill |
| "what is the battery level of the kitchen", "what is the sonos battery level" | not this skill | this skill | this skill |
| "turn up the bass", "more bass", "set the treble to 3" | not this skill | no skill | no skill |
| "more bass in the kitchen", "set the bass to 5 on the sonos" | not this skill | this skill | this skill |
| "turn it up", "volume up", "set the volume to 30" | Volume | Volume | Volume |
| "lock the front door", "turn on the subwoofer", "turn on loudness" | Home | no skill | Home |
| "lock the buttons on the kitchen speaker", "turn on the subwoofer in the living room", "turn on crossfade" | not this skill | this skill | this skill |
| "add milk to the shopping list", "clear the shopping list", "move the meeting to the kitchen", "what's next on my calendar" | not this skill | no skill | no skill |
| "pause the movie", "pause the tv" | Media | no skill | Media |

In a home without a Sonos link this skill took none of the 91 sentences. With a Sonos link all 51
English ones went where the table says. In French, with all online, « avance de 30 secondes dans
la cuisine » went to the Media skill, whose own intent matches it first; nothing here can take it
back. « avance de 30 secondes dans la chanson » went there too in that run and is kept here since
(`test_a_jump_that_names_the_music_stays_here_with_music_assistant_online` in
[`test/test_gate.py`](test/test_gate.py)); "add milk to the shopping list" was sent as two rooms
to group and is kept away since (`sonos.group.blacklist`).

### The forms of 0.2.2 beside the other skills

Measured for 0.2.2 with the same seven skills, stages and package versions, in English: 43
sentences in the three kinds of home, 27 of them also with the lines of 0.2.1. The measurements
above were not repeated for 0.2.2; this one is about its sentences only.

| Sentence, as a recognizer wrote it | Sonos only, 0.2.1 | Sonos only, 0.2.2 | All online, 0.2.1 | All online, 0.2.2 | No Sonos link, both |
| --- | --- | --- | --- | --- | --- |
| "which sonospeakers do i have", "list my sonospeakers" | no skill | this skill: the rooms | no skill | this skill | no skill |
| "skipped the song in the office" | no skill | this skill: next, office | no skill | this skill | no skill |
| "stopped music in the office", "stopped the music in the office" | no skill | this skill: stop, office | no skill | this skill | no skill |
| "stopped the music in twenty minutes", "stopped the music in the office in 5 minutes" | this skill, which said the range a sleep timer takes: the prototype stage named the intent and no number was read | this skill: a sleep timer of 20 minutes; of 5 minutes in the office | as Sonos only | as Sonos only | no skill |
| "skipped the song", "skipped this song", "stopped music" | no skill: the Music Assistant skill's stage matched, and it has no link | this skill: next or stop, no room | Music Assistant | Music Assistant | Music Assistant |
| "stopped the music" | no skill | this skill: stop | Music Assistant, which resumes the music | the same | Music Assistant, which resumes |
| "stopped the movie", "stopped the movie in the kitchen", "stopped the show" | no skill | no skill | no skill | no skill | no skill |
| "skipped forward 30 seconds", "skipped the next episode" | no skill | no skill | Media | Media | Media |
| "stopped the timer" | Timer | Timer | Timer | Timer | Timer |

What it says:

- **No sentence another skill answered with 0.2.1 is answered here with 0.2.2.** Every row that
  changed was answered by no skill, or by this skill with a line about a number it had not read.
  In a home without a Sonos link this skill took none of the 43, in both versions.
- **The three sentences a hub wrote reach the request in a home with Sonos**, with and without
  the other links. Here they are the template engine's (the first intent stage): on the hub,
  "which sonospeakers do I have" was answered by another skill, and which one is not recorded.
  A hub runs more skills than the seven of this measurement.
- **With all links online the sentence as it was said and as it was written can part.** "Stop
  the music in the office" is the Music Assistant skill's own line and goes there; "stopped the
  music in the office" is no line of that skill and comes here. Which system has the office is
  not known to the hub ([known issue 4](#known-issues)).
- **"Stopped the music" with Music Assistant online resumes the music**, in 0.2.1 and in 0.2.2:
  that skill's prototype stage reads it as its resume sentence. Nothing here can take it back
  ([suggestion 17](SUGGESTIONS.md#17-teach-the-hubs-speech-recognition-sonos-speakers-and-the-imperative)).
- **A statement was a request until the word lists were narrowed.** The first lists of this
  change held the bare words "stopped" and "skipped". With them, in a home with Sonos only, the
  prototype stage handed eight of ten statements to this skill and the music was stopped or
  skipped, without a room: "I stopped the music", "I stopped the music in the office", "who
  stopped the music", "the music stopped", "the music stopped in the office", "why has the music
  stopped", "I skipped the song", "I skipped the song in the office". "I stopped the music in
  the office 5 minutes ago" got the line about the range of a sleep timer. The lists of 0.2.2
  hold the forms of the lines ("stopped the music", "skipped the song"), and their blacklists a
  subject before the verb and the word "ago". Measured again with those and three more
  statements ("they stopped music in the office", "I stopped the music for 5 minutes", "stopped
  the music in the office a moment ago"): this skill answered none of the thirteen. With
  Music Assistant online that skill answered three of them ("I stopped the music", "I skipped
  the song", "the music stopped").
- **The present tense in another role is still a request**
  ([known issue 17](#known-issues)): in the same run, "who can stop the music" stopped the
  music, "I will stop the music in the office" stopped it without the room, and "did you skip
  the song" skipped one, in a home with Sonos only. "Why did the music stop" was nobody's.

### What was changed because of these numbers

- **The Music Assistant rule.** The first version handed back every sentence that does not say
  "Sonos" when Music Assistant is online, as the connector contract words it. 258 English and 408
  French sentences then had no answer and 127 and 78 a wrong one. Since 0.1.0 a sentence that
  names a room and is not about starting music or skipping a track stays here, and so does what
  only a Sonos does (`Intent.music_assistant_too`, `Intent.sonos_only`, `SonosSkill._ours`).
- **The question to the core** (0.2.0, `SonosSkill._wanted_elsewhere`): a sentence is handed back
  only when another skill would take it. English sentences without an answer: 45, then 0.
- **Word lists** per intent, English and French: `.required` and `.blacklist`
  ([REFERENCE.md](REFERENCE.md#word-lists)), read by the stages and by `SonosSkill._kept_away`.
- **Words that are never a room** (0.2.0, `slots.NOT_ROOMS`).
- **The forms of a line as required phrases, and a subject or "ago" as a blacklisted one**
  (0.2.2, `sonos.stop.music.*`, `sonos.next.music.*`, `sonos.sleep.after.blacklist`): the bare
  words "stopped" and "skipped" let eight statements through.
- **Who owns a sentence without a room** (0.2.0, `Intent.needs_room`, `Intent.needs_music`): a
  light, buttons, a battery, bass, treble, loudness, a subwoofer, surround speakers, a line-in
  and a jump are another skill's unless a room, Sonos or the music is named.
- **A sentence is handed back in the letters it was said in** (`SonosSkill.pass_on`).
- **The fallback refuses a room of more than five words** (`MAX_ROOM_WORDS`): "pause the music in
  the kitchen and then tell me the time" is no room.

## What was run

All on one laptop, 2026-12-24 and, for 0.3.0, 2026-12-25, one pytest process at a time. No test
was skipped in any run (the hubs' encoder was downloaded).

For 0.3.0:

| What | With | Result |
| --- | --- | --- |
| `pytest` (whole suite), once, on the final Python files | Python 3.12, thalovant-skillkit 0.46.0 (the lowest version `pyproject.toml` allows, and the newest), ovos-core 3.8.1a1, ovos-padatious 2.3.9a1, ovos-m2v-pipeline 0.38.2a3, ovos-workshop 9.10.23a1, ovos-bus-client 2.12.7a3 | 4,226 passed in 433 s, none skipped: 58 more than 0.2.2 has |
| `pytest test/test_connector.py test/test_households.py test/test_gate.py`, before that | the same | 388 passed in 5 s. A first run of the first two files alone had 1 failure, `test_nothing_about_a_home_stays_on_the_skill`: it counted the cache of word lists, which an earlier test file fills in a whole run. The test now leaves that cache out |
| The skill's cleaner (`outside`) beside the link's `Outcome.values()`, 42 sample values in English and French | thalovant-skillkit 0.46.0 | 12 values differ, all by `( ) [ ] \|` taken out: "Rumours (Deluxe Edition)" gives "Rumours Deluxe Edition". The skill keeps its cleaner |
| `ruff check .`, and `ruff check --select E9,F63,F7,F82 .` as `test.yml` runs it | ruff 0.17.8 | clean |
| `thalovant-skillkit check --no-fleet` | | ok: the skill keeps its contracts |
| `thalovant-skillkit check --fleet-only` | the fleet's public sentence index | ok: this change claims nothing another skill owns. 12 notes, none about a sentence of this change |
| `python -m build`, `thalovant-skillkit check-artifacts` | the 0.3.0 wheel and source archive | ok; the wheel requires `thalovant-skillkit>=0.46.0` and holds no `connector.py` |

Not run for 0.3.0: anything on a hub, or on a hub's package versions (its image carries
thalovant-skillkit 0.43.1, which 0.3.0 cannot be installed with); the whole suite on Python 3.11
and 3.14 (the checks of the pull request on GitHub run it on 3.11, 3.12 and 3.14); the parsing
bench and the measurement beside the other skills (no sentence and no word list changed);
`check_installed.py` on the built wheel; `twine check`, which the release workflow runs when a
version is tagged.

For 0.2.2:

| What | With | Result |
| --- | --- | --- |
| `pytest` (whole suite), once, on the final files | Python 3.12, current releases: thalovant-skillkit 0.44.0, ovos-core 3.8.1a1, ovos-padatious 2.3.9a1, ovos-m2v-pipeline 0.38.2a2, ovos-workshop 9.10.23a1 | 4,168 passed in 554 s, none skipped: 104 more than 0.2.1 has. The laptop was running other work |
| The new tests, with the word in `SonosKeyword.voc`, the "stopped the movie" phrases, the timed stop and the two unpublished lines taken out again | the same | 15 failed. Among them "stopped the movie in the kitchen": handed over by a stage, it was sent as a stop in the kitchen |
| `python test/parsing.py --per-intent --langs en-US` | Python 3.14, the hub's versions: thalovant-skillkit 0.43.1, ovos-core 3.7.5a1, ovos-padatious 2.3.2a1, ovos-m2v-pipeline 0.38.0a1, ovos-workshop 9.10.1a1 | [the English rows above](#parsing): every case right in hub order. Run with the lines of 0.2.2 and its first word lists; the lists were narrowed afterwards ("stopped the music" for "stopped", the subjects, "ago") and the bench was not run again. The whole suite sends the same sentences through hub order with the final lists |
| 43 English sentences beside six other skills, in three kinds of home; 27 of them also with the lines of 0.2.1 | the hub's versions | [the table above](#the-forms-of-022-beside-the-other-skills), with the final lists |
| `ruff check .`, and `ruff check --select E9,F63,F7,F82 .` as `test.yml` runs it | ruff 0.17.8 | clean |
| `thalovant-skillkit check --no-fleet` | | ok: the skill keeps its contracts |
| `thalovant-skillkit check --fleet-only` | the fleet's public sentence index | ok: this change claims nothing another skill owns. 10 notes, none about a sentence of this change |
| `python -m build`, `thalovant-skillkit check-artifacts` | the 0.2.2 wheel and source archive | ok |

Not run for 0.2.2: anything on a hub; the whole suite on Python 3.11 and 3.14 (the checks of the
pull request on GitHub run it on 3.11, 3.12 and 3.14); the French parsing bench (no French
sentence changed); the whole measurement beside the other skills (43 sentences about this change
were); `check_installed.py` on the built wheel; `twine check`, which the release workflow runs
when a version is tagged.

For 0.2.1:

| What | With | Result |
| --- | --- | --- |
| `pytest` (whole suite), once | Python 3.12, current releases: thalovant-skillkit 0.44.0, ovos-core 3.8.1a1, ovos-padatious 2.3.9a1, ovos-m2v-pipeline 0.38.2a2, ovos-workshop 9.10.23a1 | 4,063 passed, 1 failed in 599 s. The failure was `test_a_language_has_an_intent_when_its_file_holds_a_sentence`, new in [`test/test_loading.py`](test/test_loading.py): it read the languages of the session's shared skill, which depend on what ran before. The test was corrected; the whole suite was not run again |
| `pytest test/test_gate.py test/test_loading.py`, the order of that failure, after the correction | the same | 250 passed in 48 s |
| `pytest test/test_loading.py` | Python 3.14, the hub's versions: thalovant-skillkit 0.43.1, ovos-core 3.7.5a1, ovos-padatious 2.3.2a1, ovos-workshop 9.10.1a1 | 15 passed in 70 s. Before the change, the same core wrote the warnings and the errors of [the table above](#version-020) |
| `pytest test/test_dialogs.py test/test_loading.py test/test_contract.py` | Python 3.12, thalovant-skillkit 0.41.0, the lowest version `pyproject.toml` allows | 3,248 passed in 47 s |
| `ruff check .` | | clean |
| `thalovant-skillkit check --no-fleet` | | ok: the skill keeps its contracts |
| `thalovant-skillkit check --fleet-only` | the fleet's public sentence index | ok: no sentence here is another skill's; 1,797 notes, as for 0.2.0 |
| `thalovant-skillkit check-artifacts` | the 0.2.1 wheel and source archive | ok |
| `.github/scripts/check_installed.py` | the 0.2.1 wheel, installed in a clean environment outside the checkout | 792 passed in 91 s |

Not run for 0.2.1: the whole suite after the test's correction and on Python 3.11 and 3.14 (the
checks of the pull request on GitHub run it on 3.11, 3.12 and 3.14); the parsing bench on the
hub's versions (no sentence changed; the numbers of [Parsing](#parsing) are those of 0.2.0);
`twine check`, which the release workflow runs when a version is tagged.

For 0.2.0:

| What | With | Result |
| --- | --- | --- |
| `pytest` (whole suite) | Python 3.12, current releases: thalovant-skillkit 0.44.0, ovos-core 3.8.1a1, ovos-padatious 2.3.9a1, ovos-m2v-pipeline 0.38.2a2, ovos-workshop 9.10.23a1 | 4,024 passed in 539 s. The longest test, the 5,002 French sentences in the hub's order, took 185 s |
| `pytest --ignore test/test_parsing.py` | Python 3.12, thalovant-skillkit 0.41.0, the lowest version `pyproject.toml` allows | 4,000 passed in 90 s |
| `python test/parsing.py --per-intent` | Python 3.14, the hub's versions: thalovant-skillkit 0.43.1, ovos-core 3.7.5a1, ovos-padatious 2.3.2a1, ovos-m2v-pipeline 0.38.0a1, ovos-workshop 9.10.1a1 | [the table above](#parsing) |
| The README's examples, 48 English and 15 French, through a real core | the hub's versions | each sent the request the README says |
| `ruff check .` | | clean |
| `thalovant-skillkit check --no-fleet` | | ok: the skill keeps its contracts |
| `thalovant-skillkit check --fleet-only` | the fleet's public sentence index | ok: no sentence here is another skill's. 1,797 notes (521 lines about English, 1,267 about French) that the fleet's classifier reads a sentence as another skill's; that classifier was trained without this skill and is not a stage of the hubs measured here |
| `thalovant-skillkit check-artifacts` | the 0.2.0 wheel and source archive | ok |
| `.github/scripts/check_installed.py` | the 0.2.0 wheel, installed in a clean environment outside the checkout | 792 passed in 90 s |

Not run for 0.2.0:

- `pytest` on the hub's versions and on Python 3.11 and 3.14. The checks of the pull request on
  GitHub run the whole suite on Python 3.11, 3.12 and 3.14 with the current releases.
- `test/test_parsing.py` on thalovant-skillkit 0.41.0.
- `twine check`: the release workflow runs it when a version is tagged.

## Technical debt

- The kit's locale check wants the same files in every locale, so 1,540 word-list files of the 14
  other locales hold one comment line and 476 intent files hold two
  ([suggestion 10](SUGGESTIONS.md#10-let-a-locale-leave-an-intent-out)).
- `lines.py` and `slots.py` are in this repository; a hub's other connector skills would write
  the same. The client of the router was a third such file until 0.3.0, and is SkillKit's now.
- The skill cleans a value from the home itself (`outside` in `__init__.py`) and does not use the
  link's `Outcome.values()`: two cleaners for the same words
  ([suggestion 21](SUGGESTIONS.md#21-one-cleaner-for-the-words-of-a-home)).
- The intent handler blocks while the home answers (known issue 6).

## Security

- The skill opens no socket and reads no file outside its package
  (`test_no_module_reaches_a_speaker_or_a_network` in
  [`test/test_contract.py`](test/test_contract.py)). Its only way out is a message to the router.
- Which home a request belongs to is the router's stamp on the utterance, never something the
  skill or the speaking client writes (`test_a_stamp_that_names_another_device_is_not_believed`,
  `test_a_link_the_client_wrote_itself_is_not_believed` in [`test/test_gate.py`](test/test_gate.py)).
- Nothing about a home stays on the hub between two requests
  (`test_nothing_about_a_home_stays_on_the_skill`, `test_no_module_keeps_a_table_that_grows`,
  `test_ten_homes_asking_four_at_a_time_each_hear_their_own_music` in
  [`test/test_households.py`](test/test_households.py)). The table of requests in flight is
  SkillKit's (`ConnectorLink`), keyed by request id and emptied as each request ends.
- An answer reaches the home that asked and no other: it must name the request's id in its data
  and in the router's stamp, and the stamp must name the session that asked
  (`test_two_homes_with_the_same_room_and_session_get_their_own_answers` in
  [`test/test_households.py`](test/test_households.py),
  `test_an_answer_to_another_request_or_another_turn_is_ignored` in
  [`test/test_connector.py`](test/test_connector.py)).
- Text from a home (titles, rooms, services) is cleaned before it is spoken, and bounded in length
  (`test_a_title_from_outside_is_cleaned_before_it_is_said`, `test_a_very_long_title_is_cut` in
  [`test/test_dialogs.py`](test/test_dialogs.py)).
- A sentence longer than the reader's bound is not read at all
  (`test_a_very_long_sentence_is_not_read_at_all`, `test_reading_a_long_sentence_stays_fast` in
  [`test/test_lines.py`](test/test_lines.py)).
- No secret is in the repository; the release workflow reads its tokens from the repository's
  secrets and runs only on a tag.
