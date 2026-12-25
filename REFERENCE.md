# Reference

How the Sonos skill decides whether a sentence is its own, what it sends to the hub's home router,
and what it says back. The code is in `thalovant_skill_sonos/`: `__init__.py` (the skill and its
tables), `verbs.py` (the requests), `lines.py` (reading a sentence against the skill's own lines),
`slots.py` (the one place a said value is changed). The client of the router is not in this
repository: it is `thalovant_skillkit.connector`, from thalovant-skillkit 0.46.0.

## Limits

- The skill needs a hub whose router stamps each message with the speaking device and the state
  of its home's `sonos` link. On a plain OpenVoiceOS device there is no stamp and the skill hands
  every sentence back. For direct control there, use
  [smartgic/skill-sonos-controller](https://github.com/smartgic/skill-sonos-controller).
- A sentence the words do not settle is asked for twice. "Play the song Stand by Me in the
  kitchen" is first the song "Stand" by "Me"; when the home has no such song, the whole title is
  asked for. The second request costs one more round trip to the home.
- "The" before a title is read as the sentence's own article where a line allows one there:
  "play The Daily podcast" asks for "Daily".
- A room whose name holds "in" or "on" after another word ("Room on the Roof") is split at the
  last one: the first part goes to the title when there is one.
- A sentence that is not one of the skill's own lines (a paraphrase a stage matched) keeps the
  slots the stage extracted. The prototype stage extracts little: a play sentence without a
  readable title is handed back; a transport sentence is sent without a room and the bridge
  chooses.
- "Pause the kitchen" and "shuffle on in the kitchen" are no line of the skill. The first is not
  matched; the second is when the template engine scores it above its threshold, which changes
  from one start to the next. Say "pause the music in the kitchen", "turn on shuffle in the kitchen". The short forms
  "next in the kitchen", "previous in the kitchen" and "pause in the kitchen" are read, but only
  after every published intent of the hub has had the sentence
  ([why](thalovant_skill_sonos/handed_back/README.md)).
- Only English and French have the word lists that keep a stage's far guess away
  ([word lists](#word-lists)). The 14 other locales take what a stage gives them.
- One request to the home waits up to 3 s for the hub's home router to take it, then up to 13.5 s
  for the answer: 16.5 s at most. A sentence that is asked for twice (above) makes two requests,
  so one intent handler can wait up to 33 s. At most four requests wait at once on one hub.
  A fifth sentence that arrives while four homes are still waiting is told "Too many requests
  right now. Try again in a moment." and is not sent.
- A sentence about the bass, the treble, loudness, the subwoofer, the surround speakers, the
  status light, the buttons, the line-in or the battery must name a room or say "Sonos". Without
  one it is handed back: "turn off the light" and "what is the battery level" belong to other
  skills. A sleep timer and crossfade need neither.
- "Skip forward 30 seconds" with no room, no "Sonos" and no word for the music ("in this song")
  is handed back: in a home with a screen it is about the video.
- A sleep timer is a whole number of minutes or hours, from one minute to 23 hours 59: "30
  minutes", "two hours", "half an hour", "an hour". "An hour and a half" and "90 seconds" are not
  read; the skill says what it takes (`error.sleep`). A jump in a track is 1 second to one hour.
- "More bass" and "less treble" move the setting by 2 on the speaker's scale of -10 to 10.
- "The music", "the speakers", "the music player" and their French forms are never sent as a room
  ([the list](#reading-the-slots)). "All rooms" and "everywhere" are: there is no request for
  every room at once except grouping ("play everywhere from the kitchen"), and the home answers
  that it has no such speaker.
- The requests added in 0.2.0 have sentences in English and French only. In the 14 other locales
  their intent files hold no sentence
  ([why they exist](#languages)).
- With Music Assistant online, a sentence that names no room and does not say "Sonos" costs one
  more pass through the hub's intent stages before it is answered or handed back
  ([the question](#asking-who-else-would-answer)).

## Who answers a sentence

`SonosSkill._ours` reads the router's stamp (`thalovant_skillkit.device.link_state`) and nothing
else. In this order:

| The home that spoke | The sentence | What the skill does |
| --- | --- | --- |
| has no Sonos link (`none`), or the router says nothing (`unavailable`), or the stamps do not name one device | any | hands it back, silently (`pass_on`) |
| has a Sonos link | says "Sonos" | answers |
| has a Sonos link | names no room and does not say "Sonos", and is about the device's own volume or mute, or about a status light, buttons, a battery, the bass, the treble, loudness, a subwoofer, surround speakers or a line-in | hands it back: another skill owns the sentence when no speaker is named |
| has a Sonos link | a jump in the track ("skip forward 30 seconds") with no room, no "Sonos" and no word for the music | hands it back: the Media skill's |
| has Music Assistant online | does not say "Sonos", and no other music skill has a sentence for it: night sound, speech enhancement, the TV input, a speaker's model, a sleep timer, crossfade, a jump in the track, and, said with a room, a status light, buttons, a battery, bass, treble, loudness, a subwoofer, surround speakers or a line-in | answers |
| has Music Assistant online | does not say "Sonos", names a room, and is about its volume, mute, pause, stop, resume, repeat, shuffle, grouping, what plays next, clearing the queue or what plays there | answers |
| has Music Assistant online | does not say "Sonos", and starts music, skips a track, queues a title, moves the music, or names no room | asks the hub's stages who else would take it: another skill, and it is handed back; no skill, and it answers |
| has a Sonos link that is `offline` | any other | says the home is not reachable; sends nothing |
| has a Sonos link that is `online` | any other | sends the request and says the answer |

A handed-back sentence goes through the pipeline again with this skill left out
(`blacklisted_skills`), so the next skill answers as if this one had never matched. Nothing is
said. The same copy is never handed back twice. It is handed back in the letters it was said in
(`SonosSkill.pass_on`), not in the lower case an intent stage gives a handler.

The skill is also a fallback, at priority 91 (`SonosSkill.can_answer`). It claims a sentence no
stage matched only when the sentence is one of its own lines from end to end and the table above
says it answers. That is how it gets the sentences another skill publishes and hands back, and a
line the template engine scored too low because of a name it had never seen. Deciding sends
nothing home; a test keeps it under 50 ms a sentence once the lines are read
(`test_deciding_for_the_fallback_is_fast_once_the_lines_are_read`).

### Asking who else would answer

A handed-back sentence has no second chance: if no other skill takes it, nobody answers. Version
0.1.0 handed back every sentence of the Music Assistant row, and on a hub with both skills 45
English and 199 French test sentences ended with no answer, because the Music Assistant skill has
no line for them ("list my music services", "next song in the kitchen", « mets le titre La Bohème
sur la cuisine »).

So before handing such a sentence back the skill asks the core (`SonosSkill._wanted_elsewhere`).
The question is the core's own read-only one, `intent.service.intent.get`: it runs the stages and
no handler. It is asked in a session of its own (the person's session id with `:sonos_probe`
added), with this skill left out as a hand-back leaves it out, and with only the stages that
match a skill's intent (`PROBE_STAGES`: Padatious, Adapt, the prototype stage). The stages that
stop what plays, hold a conversation or answer anything are not asked, and neither are the
skills' fallbacks: one of this skill's lines matched the sentence at an intent stage, which comes
before any fallback in the hub's own order.

- Another skill matches: the sentence is handed back, and that skill answers.
- No skill matches: this skill answers.
- No reply in 1 s, or the question cannot be asked: the sentence is handed back, as in 0.1.0, and
  the question is not asked again for 5 minutes (`PROBE_REST_SECONDS`).

What it cannot see: a skill that matches the sentence and then declines it. The Media skill
matches "pause" and hands it back in a home without a screen; the sentence then reaches nobody,
as before. The skill's fallback does not ask: a sentence that reaches the fallback stage was
already refused by every published intent of the hub.

"Sonos" is read from `locale/<lang>/vocab/SonosKeyword.voc`. Said where a room goes ("pause the
music on Sonos"), it names the system and no room: the request has no `target` and the bridge
chooses the room (the one the device stands in, or the one that is playing).

### Beside the other skills of a hub

- **Music Assistant skill.** It hands back when the home has no Music Assistant link; this skill
  hands back when the home has no Sonos link. With one link, the skill of that link answers. With
  both online and "Sonos" not said, Music Assistant gets what starts music ("play the album
  Rumours in the kitchen"), what skips a track, and every sentence without a room ("pause the
  music"); this skill keeps a sentence about a named room's volume, mute, pause, stop, resume,
  repeat, shuffle, grouping or what plays there, and what only a Sonos does. The first draft
  handed all of them back: on a hub with both skills, of the 643 English test sentences that do
  not say "Sonos", Music Assistant answered 258, no skill 258, and the Volume, Home or Media skill
  127. With this rule the three numbers were 239, 45 and 12 in 0.1.0. Since 0.2.0 a sentence is
  handed back only when the core names another skill for it
  ([above](#asking-who-else-would-answer)): of 3,896 English test sentences Music Assistant
  answers 349, no skill 0, the Media or Home skill 13
  ([AUDIT.md](AUDIT.md#beside-the-other-skills-of-a-hub); French was not measured again). A room
  that only Music Assistant knows is answered with "no such speaker" by this skill. With both links and Music Assistant
  offline, this skill answers.
- **Volume skill.** It never hands back. This skill publishes no volume or mute sentence without
  a room or "Sonos", and hands back any that reaches it.
- **Home skill.** It answers sentences about the home's devices and hands back without a Home
  Assistant link. Neither skill publishes a sentence of the other
  (`thalovant-skillkit check` fails on a duplicate).
- **Media skill.** It claims sentences that name a screen or a video. This skill's "TV" sentences
  name a room and an input ("switch the living room to TV"). A jump in what plays ("skip forward
  30 seconds") is the Media skill's unless a room, "Sonos" or a word for the music is said.
- **Timer and Alarm skills.** "Set a timer for 30 minutes" is no sentence of this skill. "Set a
  sleep timer for 30 minutes" is, in a home with a Sonos link; in a home without one it is handed
  back and the Timer skill sets a timer it calls "sleep". Of 803 English and 906 French sentences
  of those two skills, this skill answered none.

## Sentences and requests

Every intent file and the request its sentences become (`INTENTS` in `__init__.py`). `target` is
`{"name": <room as said>}` and is left out when no room was said. A leading article is dropped in
English and French ("the kitchen" is `kitchen`, "l'entrée" is `entrée`).

| Intent file | Example | Verb | Arguments |
| --- | --- | --- | --- |
| `sonos.album` | play the album Rumours by Fleetwood Mac from Spotify in the kitchen | `play_media` | `target`, `media {query, type: album, artist?, provider?}` |
| `sonos.artist` | play music by Beyoncé in the kitchen | `play_media` | `media {query, type: artist, provider?}` |
| `sonos.playlist` | play the playlist Discover Weekly in the kitchen | `play_media` | `media {query, type: playlist, provider?}` |
| `sonos.podcast` | play the podcast Hidden Brain in the kitchen | `play_media` | `media {query, type: podcast, provider?}` |
| `sonos.station` | play the station FIP in the kitchen | `play_media` | `media {query, type: radio, provider?}` |
| `sonos.track` | play the song Formidable by Stromae in the kitchen | `play_media` | `media {query, type: track, artist?, provider?}` |
| `sonos.pause.music` | pause the music in the kitchen | `playback` | `value: pause` |
| `sonos.stop.music` | stop the music in the kitchen | `playback` | `value: stop` |
| `sonos.resume.music` | resume the music in the kitchen | `playback` | `value: play` |
| `sonos.next.music` | next song in the kitchen | `playback` | `value: next` |
| `sonos.previous.music` | previous song in the kitchen | `playback` | `value: previous` |
| `sonos.shuffle.on` / `.off` | turn on shuffle in the kitchen | `shuffle` | `value: on` / `off` |
| `sonos.repeat.on` / `.off` | turn on repeat in the kitchen | `repeat` | `value: all` / `off` |
| `sonos.repeat.one` | repeat this song in the kitchen | `repeat` | `value: one` |
| `sonos.volume.up` / `.down` | turn up the volume in the kitchen | `volume` | `value: 10` / `-10`, `mode: relative` |
| `sonos.volume.louder` / `.quieter` | much louder in the kitchen | `volume` | `value: 30` / `-30`, `mode: relative` |
| `sonos.volume.set` | set the volume to 40 in the kitchen | `volume` | `value: 0..100`, `mode: absolute` |
| `sonos.mute` / `sonos.unmute` | mute the kitchen speaker | `mute` / `unmute` | |
| `sonos.group` | group the kitchen with the bedroom | `join` | `target` (the first room, which leads), `other` (the room that joins) |
| `sonos.group.all` | play everywhere from the kitchen | `join_all` | |
| `sonos.ungroup` | remove the bedroom from the group | `unjoin` | |
| `sonos.tv` | switch the living room to TV | `home_theater` | `value: tv` |
| `sonos.night.on` / `.off` | turn on night mode in the living room | `home_theater` | `value: night_on` / `night_off` |
| `sonos.speech.on` / `.off` | turn on speech enhancement in the living room | `home_theater` | `value: speech_on` / `speech_off` |
| `sonos.speech.level` | set the speech enhancement to level 3 in the living room | `home_theater` | `value: speech_on`, `level: 0..4` |
| `sonos.sleep.set` | set a sleep timer for 30 minutes in the kitchen | `sleep_timer` | `minutes: 1..1439` |
| `sonos.sleep.after` | stop the music in 30 minutes | `sleep_timer` | `minutes: 1..1439` |
| `sonos.sleep.cancel` | cancel the sleep timer in the kitchen | `sleep_timer` | `minutes: 0` |
| `sonos.sleep.status` | how long is left on the sleep timer | `sleep_timer_status` | |
| `sonos.transfer` | move the music from the kitchen to the bedroom | `transfer` | `target` (where it goes), `other` (where it plays now; left out when not said) |
| `sonos.seek.forward` / `.back` | skip forward 30 seconds in the kitchen | `seek` | `value: forward` / `back`, `seconds: 1..3600` (left out when none was said: the home takes 30) |
| `sonos.seek.restart` | restart the song in the kitchen | `seek` | `value: restart` |
| `sonos.bass.set`, `sonos.treble.set` | set the bass to minus 3 in the kitchen | `tone` | `setting: bass` / `treble`, `value: -10..10`, `mode: absolute` |
| `sonos.bass.up` / `.down`, `sonos.treble.up` / `.down` | more bass in the kitchen | `tone` | `value: 2` / `-2`, `mode: relative` |
| `sonos.loudness.on` / `.off` | turn on loudness in the kitchen | `sound_option` | `setting: loudness`, `value: on` / `off` |
| `sonos.crossfade.on` / `.off` | turn on crossfade | `sound_option` | `setting: crossfade` |
| `sonos.subwoofer.on` / `.off` | turn off the subwoofer in the living room | `sound_option` | `setting: subwoofer` |
| `sonos.surround.on` / `.off` | turn off the surround speakers in the living room | `sound_option` | `setting: surround` |
| `sonos.light.on` / `.off` | turn off the status light on the kitchen speaker | `device_option` | `setting: status_light`, `value: on` / `off` |
| `sonos.buttons.lock` / `.unlock` | lock the buttons on the kitchen speaker | `device_option` | `setting: buttons`, `value: off` (locked) / `on` |
| `sonos.queue.add` | add Formidable to the queue in the kitchen | `play_media` | `media {query, enqueue: add, type?}`; `type` only when the sentence said "the song", "the album" or "the playlist" |
| `sonos.queue.next` | play Formidable next in the kitchen | `play_media` | `media {query, enqueue: next, type?}` |
| `sonos.queue.next.up` | what plays next in the kitchen | `queue_next_up` | |
| `sonos.queue.clear` | clear the queue in the kitchen | `queue_clear` | |
| `sonos.line.in` | play the line in from the living room in the kitchen | `line_in` | `target` (where it is heard), `from` (the speaker whose input it is; left out when not said) |
| `sonos.battery` | how much battery is left in the kitchen | `battery` | |
| `sonos.what.is.playing` | what is playing in the kitchen | `now_playing` | |
| `sonos.which.artist` | which artist is playing in the kitchen | `now_playing` | the answer names the artist only |
| `sonos.speaker.info` | give me information about the kitchen speaker | `speaker_info` | |
| `sonos.discovery` | list my Sonos speakers | `targets` | none |
| `sonos.service` | list my music services | `sources` | none |

The original skill's `sonos.authenticate` intent is gone: a music service is signed in on the
home bridge, not by voice on a shared hub.

`test/test_verbs.py` holds a sentence for every row in English and in French, with the exact
request. A number the request cannot hold ("a sleep timer for 30 hours", "bass at 40") sends
nothing: the skill says the range (`error.sleep`, `error.seek`, `error.tone`,
`error.speech_level`, `error.volume`).

### Reading the slots

The intent stages do not agree on what they give a handler. The template engine gives the slots in
lower case ("rumours"); the prototype stage names an intent, extracts little, and can name a
neighbouring intent. So the skill reads every sentence itself:

1. `lines.OwnLines` reads the sentence, as it was said (`utterances` in the message), against the
   skill's own lines. A sentence that is one of them from end to end gives its intent, which wins
   over the stage's, and each slot letter for letter: "AC/DC", "Hey Ya!", "99% Invisible", "Zoé's
   Office". When several lines fit, the one that spells out the most of the sentence wins, then
   the one with the shortest last slot ("Walking on Sunshine in the kitchen": the room is "the
   kitchen"). French « de » also reads « d' » (« 21 d'Adele »).
2. A sentence that is no line of the skill keeps the stage's intent and slots, each put back in
   the letters it was said in (`slots.as_said`).
3. `slots.py` then makes the request's values, and is the only code that changes one:

| Value | What is changed | Example |
| --- | --- | --- |
| a title, an artist, a service (`slots.name`) | spaces collapsed, a trailing comma and wrapping quotes removed; case, accents and other signs kept | `"Hey Ya!"` stays `Hey Ya!` |
| a room (`slots.room`) | a leading article and the word "Sonos" removed, in English and French | "the Kitchen" is `Kitchen`; « l'Entrée » is `Entrée`; "the Sonos" is no room |
| a level (`slots.level`) | figures or words to a whole number 0..100; a percent sign or word dropped | "30%", "thirty", « trente pour cent » are `30` |
| a bass, treble or speech level (`slots.whole`) | figures or words to a whole number in the setting's range, with its sign | "minus 3", "-3", « moins trois » are `-3` |
| a duration (`slots.minutes`, `slots.seconds`) | figures or words, said before "minutes" or "hours" (a sleep timer), "seconds" or "minutes" (a jump), to whole minutes or seconds | "two hours" is `120` minutes; "half an hour", « une demi » heure are `30`; "an hour" is `60`; "two minutes" in a jump is `120` seconds |
| a length a line holds in words (`slots.worded_minutes`) | « d'une heure », « d'une demi-heure »: French shortens « de » before « une », the lines hold these two forms word for word and no slot carries a number | `60`, `30` |
| a word where a room goes that is no room (`slots.NOT_ROOMS`) | not sent as a room: "music", "music player", "player", "speaker", "speakers", "music speaker(s)"; « musique », « lecteur (de musique) », « enceinte(s) (de musique) » | "pause the music on the speakers" has no `target`; "tv" is a room |
| a service said after "on" or « sur » (`slots.peel_service`) | moved from the end of the title, or from where the room goes, to `provider`, when it is on the list in `service.entity` | « joue l'album Été 67 sur Spotify » asks Spotify for `Été 67` |

Names are compared without regard to case or accents where they are compared at all (the service
list, the word "Sonos"); what is sent is what was said.

Two ways of reading can both fit. "Play the song Stand by Me in the kitchen" is the song "Stand"
by "Me", or the song "Stand by Me". The skill sends the reading with the most slots first; when
the home answers that it has nothing by that name, or no room by that name while the plainer
reading names another room or none ("Message in a Bottle"), it asks once more with the plainer
reading before saying what was not found (`SonosSkill._ask_again`).

### Word lists

In `en-US` and `fr-FR` each intent has a `.required` file, and 41 intents a `.blacklist` file,
beside its `.intent` file. The intent stages read them (OVOS-INTENT-2, sections 4.3 and 4.5) and
so does the skill (`SonosSkill._kept_away`):

- a sentence that holds a phrase of the `.blacklist` file is never read as that intent: "add
  Formidable to the queue" is no request to group two rooms, "turn off shuffle" is not "turn on
  shuffle", "pause the movie" is not about music;
- a sentence a stage gave the skill, and that is not one of the skill's lines, must hold a word of
  the `.required` file. On a hub, a sentence two other skills handed back reached this skill as
  the prototype stage's third guess: "turn the lamps off" came as "turn off shuffle".

A sentence kept away is handed back. `test_every_line_of_an_intent_holds_one_of_its_required_words`
checks that no line of the skill loses its own intent.

### The stages of a hub

A Thalovant hub gives an utterance to its stages in this order: `stop` (high), `converse`,
Padatious (high confidence only), Adapt (high), model2vec prototypes (0.85, then 0.8), the skills'
fallbacks (low band), then the persona. `test/parsing.py` holds the list and the prototype stage's
settings and encoder; `test/test_parsing.py` sends every sentence the English and French lines
stand for through a real core with those stages and checks the request that reaches the router,
value by value.

The prototype stage compares a sentence with each line written without its slots ("next song in").
No room is registered with it: a hub serves many homes, and one home's rooms as a hub-wide list
make the other homes' sentences score lower than no list at all. Alone it therefore misses short
sentences that are mostly a room ("next on office" scores 0.50) and long titles. On a hub the
template engine is asked first and takes the long ones. For a form as short as "next on office" its
score moves around its threshold from one training to the next (0.88 to 0.95 measured), so those
forms are unpublished lines and the skill's fallback claims them. The counts are in
[AUDIT.md](AUDIT.md#parsing).

### Sentences read but not published

One sentence has one owner on a hub. Sentences another skill already publishes word for word
("next song", « joue l'album {album} sur {speaker} ») are not intent lines of this skill. They are
kept in `thalovant_skill_sonos/handed_back/<locale>/<intent>.lines` and read by `lines.OwnLines`
when the owner hands the sentence back and the pipeline gives it to this skill. The short forms
with a room ("next in {speaker}") are kept there too. See
[`handed_back/README.md`](thalovant_skill_sonos/handed_back/README.md).

### Sentences as a speech recognizer wrote them

The skill reads text. A hub's speech recognition wrote three spoken English sentences in words
nobody said, and none was a line of the skill ([the audit](AUDIT.md#version-021)). Since 0.2.2
those three forms are read, in English only:

| Written | Read as | How |
| --- | --- | --- |
| "which sonospeakers do i have", "list my sonospeakers" | "which Sonos speakers do I have", "list my Sonos speakers" | Two lines of `sonos.discovery.intent`; "sonospeakers" is a word of `sonos.discovery.required` and of `SonosKeyword.voc`, so the sentence says "Sonos" and stays with this skill when Music Assistant is online |
| "skipped the song in the office" | "skip the song in the office" | `(skip \| skipped) (this \| the) (song \| track) (on \| in) {speaker}` in `sonos.next.music.intent`; "skipped the song", "skipped the track", "skipped this song" and "skipped this track" in its `.required` |
| "stopped music in the office", "stopped the music in the office" | "stop the music in the office" | `(stop \| stopped) (the \| ) music (on \| in) {speaker}` in `sonos.stop.music.intent`; "stopped music" and "stopped the music" in its `.required` |
| "stopped the music in twenty minutes" | "stop the music in twenty minutes" | `stopped` in the six lines of `sonos.sleep.after.intent` that say "the music". Without them the line above would read a room called "twenty minutes", which its `.blacklist` refuses |
| "skipped the song", "stopped the music" (no room) | "skip the song", "stop the music" | Read, not published (`handed_back/en-US/`) |

The room has to come from a line: a stage that only names the intent hands over no slot, and the
request would go out without a room. That is why the forms with a room are lines and not only
words of a `.required` file.

What keeps a plain stop or skip away holds for these forms: "stopped the movie" (and film,
video, episode, show) is in `sonos.stop.music.blacklist` beside "stop the movie"; a length, a
sleep timer, "forward", "ahead" and the queue are words of the lists whatever the verb
(`test_the_stop_blacklist_holds_for_the_tense_a_recognizer_writes` and the tests beside it in
[`test/test_gate.py`](test/test_gate.py)).

The `.required` lists hold the forms of the lines, not the bare words "stopped" and "skipped":
with the bare words, the prototype stage handed "the music stopped" and "why has the music
stopped" to the skill beside six other skills, and the music was stopped
([the measurement](AUDIT.md#the-forms-of-022-beside-the-other-skills)). A subject before the verb
("I stopped", "who skipped", with you, he, she, it, we and they) and the word "ago" are in the
`.blacklist` lists of stop, next and the timed stop: somebody who stopped the music is not
asking for it (`test_somebody_who_stopped_or_skipped_is_not_asking_for_it`).

A sentence in the past tense that has the form of one of these lines from end to end is a
request: "stopped the music in the office" stops it. No other tense, glued word or language is read
([suggestion 17](SUGGESTIONS.md#17-teach-the-hubs-speech-recognition-sonos-speakers-and-the-imperative)).

## The request

`SonosSkill._ask` hands the request to SkillKit's client of the home router
(`thalovant_skillkit.connector.ConnectorLink.ask`, built in `SonosSkill.initialize` with
`ConnectorLink.for_skill`), which forwards the utterance as `thalovant.connector.request`:

```json
{"request_id": "<32 hex characters>", "connector": "sonos", "verb": "play_media",
 "args": {"target": {"name": "kitchen"}, "media": {"query": "Rumours", "type": "album"}},
 "lang": "en-US"}
```

The context is the utterance's own, with `destination` set to `thalovant.connector.router` and
`request_id` and `session_id` added to the router's `thalovant_connector` stamp. The stamp's
`device` is kept: it is what binds the request to a home.

The link says how the request ended (`Outcome.kind`), and the skill has a line for each
(`SonosSkill.speak_outcome`):

| What happens | `Outcome.kind` | The skill |
| --- | --- | --- |
| a `thalovant.connector.response` from the home | `answer` | says its `speech_key` (`ANSWERS`, `ERROR_CODES`) |
| a `thalovant.connector.response` with `origin: "hub"` | `hub_error` | says the state of the link, see below (`HUB_DIALOGS`, `hub_dialog`) |
| no `thalovant.connector.routed` within 3 s; or the hub's bus client is not connected or cannot send, and then nothing is sent | `unrouted` | says Thalovant cannot reach the home (`hub.unreachable`) |
| `routed`, and no answer within 13.5 s (the router's 12 s, and a margin) | `timeout` | says the bridge did not answer in time (`link.timeout`) |
| four requests of this hub are already waiting: the request is not sent | `busy` | says there are too many requests right now (`error.busy`) |
| the skill is unloaded while the request waits | `closed` | says the bridge did not answer in time (`link.timeout`) |

The last four are the table `UNANSWERED`. An answer is matched on its `request_id`, in its data
and in the router's stamp, and on the turn's session id in that stamp. The first answer wins; a
late or foreign one wakes nobody. The waits and the number four are SkillKit's (`ROUTED_WAIT`,
`ROUTER_DEADLINE`, `ANSWER_MARGIN`, `MAX_IN_FLIGHT`); the skill sets none of them.

The skill passes the link no `validate`: a request is built and checked by `verbs.py` before the
link is asked, and one that does not fit is never handed over.

## What is said

The bridge answers with a key and placeholders. Each key has a row of dialogs, richest first; the
first one whose placeholders the answer can all fill is said (`ANSWERS` in `__init__.py`). Text
from outside (titles, artists, rooms, services) goes through `thalovant_skillkit.safety.speakable`
first (`outside` in `__init__.py`, which also takes out braces); a value that cleans to nothing
counts as absent. A number out of its range is not said. The link's own `Outcome.values()` is
not used: it also takes out round and square brackets, and "Rumours (Deluxe Edition)" is said
and shown as the home wrote it.

| Key | Said with (first that fits) |
| --- | --- |
| `music_playing` | `music.playing.room` {title, player} · `music.playing` {title} · `music.playing.ok` |
| `music_playing_by` | `music.playing.by.room` {title, artist, player} · `music.playing.by` · then as `music_playing` |
| `music_queued_next`, `music_queued_add` | `music.queued.next` {title} · `.plain`; `music.queued.add` {title} · `.plain` |
| `music_favorites` | `music.favorites.room` {player} · `music.favorites` |
| `music_no_favorites` | `music.no_favorites` |
| `music_not_found` | by what was asked: `music.not_found.album`, `.album.artist`, `.artist`, `.playlist`, `.podcast`, `.radio`, `.track`, `.track.artist` {query, artist}; else `music.not_found` {query} · `.plain` |
| `music_failed` | `music.failed` |
| `music_nothing_playing` | `music.nothing_playing` |
| `music_now_playing`, `music_now_playing_by` | `music.now_playing.by.room` · `music.now_playing.by` · `music.now_playing.room` · `music.now_playing`; for "which artist": `music.artist.room` · `music.artist` · `music.artist.unknown` |
| `music_now_paused`, `music_now_paused_by` | `music.now_paused.by` {title, artist} · `music.now_paused` {title} · `.plain` |
| `music_shuffle_on` / `_off`, `music_repeat_off` / `_one` / `_all` | `music.shuffle_on`, `music.shuffle_off`, `music.repeat_off`, `music.repeat_one`, `music.repeat_all` |
| `music_paused`, `music_resumed`, `music_stopped`, `music_next`, `music_previous` | `music.paused`, `music.resumed`, `music.stopped`, `music.next`, `music.previous` |
| `music_muted`, `music_unmuted` | `music.muted.room` {player} · `music.muted`; `music.unmuted` |
| `music_volume_set` / `_up` / `_down` | `music.volume_set` {level 0..100} · `.plain`, and the same for up and down |
| `music_joined`, `music_unjoined` | `music.joined.with` {player, other} · `music.joined`; `music.unjoined.room` {player} · `music.unjoined` |
| `music_targets`, `music_sources` | the names from `items`, joined as the language joins a list: `music.targets` {count, names} or `music.targets.none`; `music.sources` or `music.sources.none`. Only what is available; every item is a room and is said, also the room that leads a group (the home sends it as a `group` under its own name; 0.1.0 left it out); a name that comes twice is said once; 32 at most. |
| `music_player_unavailable` | `music.player_unavailable` {player} · `.plain` |
| `music_provider_not_configured`, `music_provider_unknown` | `music.provider_not_configured` {provider} · `.plain`; `music.provider_unknown` {provider} · `.plain` |
| `sonos_joined_all` | `sonos.joined_all.room` {player} · `sonos.joined_all` |
| `sonos_night_on` / `_off`, `sonos_speech_on` / `_off`, `sonos_tv` | `sonos.<key>.room` {player} · `sonos.<key>` |
| `sonos_speech_level` | `sonos.speech_level.room` {player, level 0..4} · `sonos.speech_level` · then as `sonos_speech_on` |
| `sonos_no_home_theater` | `sonos.no_home_theater` {player} · `.plain` |
| `sonos_speaker_info` | `sonos.speaker_info` {player, model, version} · `sonos.speaker_info.model` · `music.failed` |
| `sonos_which_room` | `sonos.which_room` {count 0..32} · `.plain` |
| `sonos_queue_end` | `sonos.queue_end` |
| `music_transferred` | `music.transferred.room` {player} · `music.transferred` |
| `sonos_sleep_set` | `sonos.sleep_set.room` {player, minutes 1..1439} · `sonos.sleep_set` {minutes} · `.plain`; for one minute `sonos.sleep_set.one.room` · `sonos.sleep_set.one` |
| `sonos_sleep_remaining` | `sonos.sleep_remaining.room` {player, minutes 0..1439} · `sonos.sleep_remaining` · `.plain`; for one minute the `.one` forms, for less than a minute the `.soon` forms |
| `sonos_sleep_cancelled`, `sonos_sleep_none` | `sonos.<key>.room` {player} · `sonos.<key>` |
| `sonos_seek_done` | `done` |
| `sonos_bass_set`, `sonos_treble_set` | `sonos.bass_set.room` {player, level -10..10} · `sonos.bass_set` {level} · `.plain`; below zero the `.minus` forms, which say "minus" and the level without its sign |
| `sonos_loudness_on` / `_off`, `sonos_crossfade_on` / `_off`, `sonos_sub_on` / `_off`, `sonos_surround_on` / `_off`, `sonos_light_on` / `_off`, `sonos_buttons_locked` / `_unlocked`, `sonos_line_in`, `sonos_queue_cleared`, `sonos_queue_empty` | `sonos.<key>.room` {player} · `sonos.<key>` |
| `sonos_next_up` | `sonos.next_up.by.room` {title, artist, player} · `sonos.next_up.by` · `sonos.next_up.room` · `sonos.next_up` {title} · `music.failed` |
| `sonos_battery` | `sonos.battery.room` {player, percent 0..100} · `sonos.battery` {percent} · `music.failed` |
| `sonos_battery_charging` | `sonos.battery_charging.room` {player, percent} · `sonos.battery_charging` {percent} · `.plain` |
| `sonos_not_on_this_source` | by what was asked: after next or previous `sonos.not_on_this_source.skip` {player} · `.skip.plain` ("Bureau is set to a source that has no next or previous song, such as a radio station."); after a jump or a restart `sonos.not_on_this_source.seek` {player} · `.seek.plain`; after "what plays next" `sonos.not_on_this_source.next_up` {player} · `.next_up.plain`; after repeat one or all `sonos.not_on_this_source.repeat` {player} · `.repeat.plain`; after anything else (shuffle, repeat off, crossfade) `sonos.not_on_this_source` {player} · `.plain`. No line says that something is playing: the home answers the same for a room that is stopped with a station loaded |
| `sonos_fixed_volume`, `sonos_no_subwoofer`, `sonos_no_line_in`, `sonos_no_battery` | `sonos.<key>` {player} · `.plain` |
| `sonos_provider_sign_in` | `sonos.provider_sign_in` {provider} · `.plain` |

When the answer leaves `player` out and the sentence named one room, that room is said, except for
`music_player_unavailable`, `music_joined` and `sonos_which_room`. For a sentence that
named two rooms ("move the music from the kitchen to the bedroom") no room is taken from the
sentence: the answer's own `player` is said, or none. A success with a key this
version does not know says `done`. An error without a known key is said by its code:

| `error_code` | Dialog |
| --- | --- |
| `not_found` | as `music_not_found` |
| `player_unavailable` | as `music_player_unavailable` |
| `provider_not_configured`, `provider_unknown` | as the keys of the same name |
| `auth` | as `sonos_provider_sign_in` |
| `permission` | `error.permission` |
| `unreachable` | `bridge.unreachable` (the bridge cannot reach the speakers) |
| `timeout` | `sonos.timeout` |
| `unsupported` | `error.unsupported` |
| `busy` | `error.busy` |
| `server`, `invalid_request`, anything else | `music.failed` |

The router's own errors (`origin: "hub"`), for a request that produced no answer at home:

| `error_code` | Dialog |
| --- | --- |
| `not_linked` | `link.none` |
| `agent_unavailable` | `link.offline`; `link.lost` when the request had been delivered and changes something ("I can't tell if that worked") |
| `timeout` | `link.timeout` |
| `not_available` | `link.not_available` |
| `unsupported` | `link.outdated` (the bridge needs an update) |
| `busy` | `error.busy` |
| `invalid_request`, anything else | `music.failed` |

A reply that is a real success carries `meta.thalovant_claimed: true`; a line that only says why
nothing happened does not.

## Languages

16 locales are shipped: `ca-ES da-DK de-DE en-US es-ES eu-ES fa-IR fr-FR gl-ES it-IT nl-BE nl-NL
pl-PL pt-BR pt-PT uk-UA`. `en-US` and `fr-FR` are written by hand and complete.

The 14 others keep the original skill's translations. No sentence was translated for this
version. What they say, by kind of line:

| Kind | Dialogs | In the 14 locales |
| --- | --- | --- |
| An original translation says it | 30: what started playing (title, artist, room), what is playing, nothing playing, nothing found (by album, artist, playlist, podcast, station, track), room not found, room muted, the room and service lists, service unknown or not set up, service needs a sign-in, speakers not reachable from the bridge, not a valid volume, the general failure | translated |
| Placeholders only | 9: `music.playing`, `music.now_playing`, `music.now_paused` ("{title}"), `music.artist` ("{artist}"), `music.volume_set` / `_up` / `_down` ("{level} %"), `sonos.speaker_info` ("{player}: {model}, {version}"), `sonos.speaker_info.model` | no word to translate |
| The translated general failure line ("Sonos could not complete that request. Please try again.") | 14, none of them an answer key of the home: the link and the hub (`link.none`, `link.offline`, `link.not_available`, `link.outdated`, `link.timeout`, `hub.unreachable`, `sonos.timeout`), an error that comes with a code and no known key (`error.busy`, `error.permission`, `error.unsupported`), and a number this skill did not accept (`error.seek`, `error.sleep`, `error.speech_level`, `error.tone`) | translated, but it does not say what went wrong |
| English | 140: `done`, `link.lost`, `music.paused`, `music.resumed`, `music.stopped`, `music.next`, `music.previous`, `music.shuffle_on`, `music.shuffle_off`, `music.repeat_off`, `music.repeat_one`, `music.repeat_all`, `music.muted`, `music.unmuted`, `music.joined`, `music.joined.with`, `music.unjoined`, `music.unjoined.room`, `music.favorites`, `music.favorites.room`, `music.playing.ok`, `music.queued.next`, `music.queued.next.plain`, `music.queued.add`, `music.queued.add.plain`, `music.now_paused.plain`, `music.artist.unknown`, `music.volume_set.plain`, `music.volume_up.plain`, `music.volume_down.plain`, `sonos.joined_all`, `sonos.joined_all.room`, `sonos.night_on`, `sonos.night_on.room`, `sonos.night_off`, `sonos.night_off.room`, `sonos.speech_on`, `sonos.speech_on.room`, `sonos.speech_off`, `sonos.speech_off.room`, `sonos.speech_level`, `sonos.speech_level.room`, `sonos.tv`, `sonos.tv.room`, `sonos.no_home_theater`, `sonos.which_room`, `music.no_favorites`, `sonos.queue_end`, the plain forms of not found, room unavailable, service unknown, service not set up, sign-in needed, which room and no soundbar (until 0.2.0 these nine said the general failure line), the 4 added in 0.2.1 (what a source refuses after "what plays next" and after repeat), and 81 of the 85 dialogs added in 0.2.0 (sleep timer, bass and treble, loudness, crossfade, subwoofer, surround, status light, buttons, queue, line-in, battery, moving the music, and why a speaker or a source cannot do something) | English, under a `# English: no translation yet` line |

Also in English in the 14 locales: the description in `locale/<lang>/skill.json`.

In practice: in those languages a person hears their own language for what started playing, what
is playing, and the failures that have a translation; and English for the short confirmations
("Paused.", "Shuffle is on.", "Night sound is on for …") and for every other answer of the home,
including why something could not be done ("That speaker has no battery."). Until 0.2.0 nine of
those were said as the general failure line in the person's language, which told nobody that a
room was not found or that a service needed a sign-in. The general line is now kept for a failure
of the link or the hub and for a number this skill refused.

The requests added in 0.2.0 (the 34 intent files from `sonos.repeat.one` to `sonos.battery`)
have no sentence in the 14 locales: nobody who speaks them has written one, and a machine-made
sentence is not published. Their intent files are there and hold two comment lines, one of which
names the slots of the English sentences, because the kit's locale check
(`thalovant-skillkit check`) wants every locale to carry every file of `en-US` with the same
slots. The intent stages register nothing for such a file.

The sentences a person says in the 14 locales are the original skill's, with three mechanical
changes: the `sonos.authenticate` sentences are removed; a volume or mute sentence that names no
room is removed; and each sentence that ends in a room also exists with the word "Sonos" in the
room's place ("pausa la música a sonos"). In Ukrainian "сонос" is accepted beside "sonos", and in
Persian "سونوس".

Room articles are dropped in English and French only. In the other languages a room is sent as
it was said and the bridge matches it. The `.required` and `.blacklist` word lists, and the
measured parsing guarantee, are for English and French only.
