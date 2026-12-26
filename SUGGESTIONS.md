# Suggestions

Proposals for the people who maintain this skill. Each one says what is wrong or missing, what to
do, and what it would change. None is done.

## 1. Test against a real hub, bridge and speaker

- **Problem.** Every test speaks to a simulated router (`test/house.py`). Version 0.1.0 was asked
  25 questions in one real household, which found three things no test had
  ([the audit](AUDIT.md#asked-of-a-real-household)). No request 0.2.0 added has reached a real
  home bridge or a speaker.
- **Proposal.** Install the release on one hub, link one home with a Sonos connector, and say
  one sentence per row of [the table](REFERENCE.md#sentences-and-requests) to one speaker. Record
  what the bridge answered beside each row.
- **Impact.** Finds what a simulated router cannot: a key the bridge names differently, a room the
  bridge does not match as said, how long an answer really takes.

## 2. Hand a sentence back in the letters it was said in, in the kit

- **Problem.** When another skill hands a sentence back, the copy that reaches this skill is in
  lower case: SkillKit's `hand_back` replays the wording the intent stage matched, not the one in
  `utterances`. On a hub that also runs the Music Assistant, Media and Volume skills, 33 of 1,262
  English test sentences and 50 of 1,351 French ones reach this skill that way in a home with
  Sonos only; 18 and 29 of them hold a capital letter and are sent as "rumours". The bridge still finds them; the answer is
  spoken the same; a screen shows the lower-case title.
- **Proposal.** `thalovant_skillkit.handback.hand_back` replays `utterances[0]` when it holds the
  same words. This skill already does so for what it hands back itself (`SonosSkill.pass_on`).
- **Impact.** Values as said for every skill that receives a handed-back sentence.

## 3. A sentence for "pause the kitchen"

- **Problem.** "Pause Bureau de Zoé", "pause the kitchen" and "shuffle on in the kitchen" are no
  line of the skill and no stage matches them (prototype scores 0.49, 0.57 and 0.65, under the
  hub's 0.8). A line "pause {speaker}" would also take "pause the video" and "pause the timer" in
  a home with Sonos. Only the forms with "in" or "on" before the room are read today ("pause in
  the kitchen"), as unpublished lines.
- **Proposal.** Add the short forms once the bridge can answer "no such room" fast enough for the
  skill to hand the sentence on instead of saying so, or once the router tells the skill the
  home's room names for the one request.
- **Impact.** The shortest way to say it works.

## 4. Sentences in the 14 other locales for what 0.2.0 added

- **Problem.** The sleep timer, the jump in a track, bass and treble, loudness, crossfade, the
  subwoofer, the surround speakers, the status light, the buttons, the queue, the line-in, the
  battery, moving the music, repeat one and the speech level can be said in English and French
  only. In the 14 other locales their 34 intent files hold no sentence
  ([why](REFERENCE.md#languages)).
- **Proposal.** A person who speaks the language writes the sentences, with the slots the file's
  second comment line names, and the word "Sonos" form of each line that ends in a room. A
  `.required` list comes with them (suggestion 6): the gate that keeps "turn off the light" away
  works on the request, but the word list is what keeps a stage's far guess away.
- **Impact.** The same requests in every language the skill ships.

## 5. Translate the 140 English lines of the 14 other locales

- **Problem.** The short confirmations ("Paused.", "Night sound is on for …") and every answer
  0.2.0 added are English in 14 locales, and 14 failure lines say only that something failed
  ([the list](REFERENCE.md#languages)).
- **Proposal.** A person who speaks the language replaces the line under each
  `# English: no translation yet` comment. `thalovant-skillkit check` then checks the placeholders.
- **Impact.** The 14 locales say everything in their language.

## 6. Keyword and blacklist lists for the 14 other locales

- **Problem.** Only English and French have the `.required` and `.blacklist` lists that keep a
  stage's far guess away ("turn the lamps off" read as "turn off shuffle"). The other locales take
  what a stage gives them.
- **Proposal.** Per locale and intent, list the words that appear in that intent's own lines, as
  in `locale/en-US/intents/*.required`; `test_every_line_of_an_intent_holds_one_of_its_required_words`
  shows how to check that no line loses its intent.
- **Impact.** The same protection in every language. Needs a speaker of each language to choose
  the words.

## 7. Do not block a handler thread while a home answers

- **Problem.** One sentence occupies one handler thread of the hub until its home answers, up to
  16.5 s for one request (3 s for `routed`, then 13.5 s for the answer:
  `thalovant_skillkit.connector.ConnectorLink.ask`) and 33 s for a sentence asked for twice. Since 0.3.0 four at most wait at
  once on a hub, and a fifth is told to try again
  ([known issue 6](AUDIT.md#known-issues)). The four places are shared by every home of the hub.
- **Proposal.** First count it: the link writes one log line per request with how it ended and
  how long it took, so a hub's log says how often `busy` is the link's own. If it is reached,
  answer from the response handler instead of waiting in the intent handler. That is a change to
  SkillKit's client, where the table of requests is; a larger number here would only move the
  point at which the answers have no thread left.
- **Impact.** Many slow homes at once no longer hold threads, and no home is told to try again
  because of other homes.

## 8. Let the router say which music system a room belongs to

- **Problem.** In a home with both Music Assistant and Sonos online, the hub cannot know whether
  "the kitchen" is a Sonos room. Today a sentence that starts music or skips a track goes to Music
  Assistant unless "Sonos" is said, and a sentence about a room's volume, pause or grouping goes
  to Sonos; a room only Music Assistant knows is then answered with "no such speaker".
- **Proposal.** The router's stamp could carry, per request, which connector owns the room that
  was said, resolved at home.
- **Impact.** The room decides, for every sentence, and "Sonos" never has to be said.

## 9. Put "who else would take this sentence?" in the kit

- **Problem.** A handed-back sentence has no second chance. This skill now asks the core first
  (`SonosSkill._wanted_elsewhere`, [how](REFERENCE.md#asking-who-else-would-answer)), with its own
  code: the session of its own, the stages to ask, the wait, the rest after a silence. Every
  skill that shares sentences with another one has the same question.
- **Proposal.** `thalovant_skillkit.handback` offers it (`would_be_taken(message)`), and
  `hand_back` can be told to ask before it replays. The kit can then also learn the answer the
  question cannot give today: a skill that matches and then hands back itself.
- **Impact.** One tested implementation; no skill hands a sentence to nobody.

## 10. Let a locale leave an intent out

- **Problem.** The kit's locale check wants every locale to carry every file of `en-US`, with the
  same slots. A request that has sentences in two languages therefore needs 14 files that hold
  only comments, per intent (476 here). Until 0.2.1 the core wrote one warning per such file and
  loaded language when the skill started; the skill now leaves those languages out of the
  registration itself (`SonosSkill._langs_with`), which every skill with such files would have
  to repeat.
- **Proposal.** `supported.json` names, per locale, the intents it has; the check compares slots
  only for those.
- **Impact.** No empty files, no code per skill to keep the log quiet, and a reader of a locale
  folder sees what the language can say.

## 11. A request for every room at once

- **Problem.** "Stop the music in all rooms", « arrête la musique dans toutes les pièces » are sent
  with a room called "all rooms"; the home answers that it has no such speaker. Refusing the
  words in the skill would only change which line says no.
- **Proposal.** The connector's `target` gets a value for every room (the specification decides
  its name); the skill then sends it for "all rooms", "everywhere", « toutes les pièces »,
  « partout ».
- **Impact.** One of the most common ways to say "stop" works.

## 12. Measure French beside the other skills with all links online

- **Problem.** For 0.2.0 the measurement beside the six other skills was finished in English and
  for a Sonos-only home in French. The French run with every link online was stopped to release
  the version, so the 199 French sentences 0.1.0 handed to nobody were not counted again
  ([AUDIT.md](AUDIT.md#beside-the-other-skills-of-a-hub)).
- **Proposal.** Run the measurement again for French with all online, and the other skills'
  sentences in both languages on the released code. Record the numbers in the audit.
- **Impact.** Says whether French has sentences left without an answer, and which.

## 13. Fewer sentences per intent file

- **Problem.** The English intent lines of 0.2.0 stand for 3,767 sentences and the French ones
  for 5,002 (0.1.0: 1,207 and 1,259). The French sleep-timer file alone stands for 1,260: three
  verbs, two articles, three names for the timer, two prepositions, and each form again with
  "Sonos". The template engine is trained on every one of them at each start of the skill, and
  the suite sends each through a real core. How long a hub takes to load the skill was not
  measured. In the test core of [`test/test_loading.py`](test/test_loading.py), with this skill
  alone and four languages, the template engine said it had compiled every language 62 to 69 s
  after the start, on a laptop that ran nothing else heavy.
- **Proposal.** Measure the load time on a hub. If it matters, keep one wording per line where
  the template engine reads the others anyway, and check with `python test/parsing.py` that
  every hard case still ends right.
- **Impact.** A shorter start of the skill and a shorter test run.

## 14. Rooms said with "speaker" by another skill's sentence, and a jump with a media server online

- **Problem.** Two small leftovers of the measurement: a room handed back as "the Zoé Bérubé
  speaker" is sent whole (2 English sentences of the Music Assistant skill), and "go back 10
  seconds on the Living Room" or « avance de 30 secondes dans la cuisine » with a media server
  online goes to the Media skill, whose own intent matches first.
- **Proposal.** For the first, drop a trailing "speaker" only when the home answers that no room
  has that name (the second request the skill already knows how to send). For the second, the
  Media skill would hand back a jump that names a room it has no screen in.
- **Impact.** A handful of sentences.

## 15. Answer "nothing is playing" when a stopped room is asked what plays next

- **Problem.** A room that is stopped with a radio station loaded answers "what is playing next"
  with `sonos_not_on_this_source`, as it does while the station plays. Since 0.2.1 the skill says
  "Office is set to a source that has no list of what comes next, such as a radio station.",
  which is true in both states, but a person who hears silence expects "nothing is playing".
- **Proposal.** In the home bridge, `queue_next_up` on a room that is not playing answers
  `music_nothing_playing`, a key the connector already has and this skill already says. Nothing
  changes here.
- **Impact.** The shorter and more expected answer for a stopped room.

## 16. Sentences in Hindi

- **Problem.** A hub that runs Hindi has no sentence of this skill in it: there is no `hi-IN`
  locale. The hub's log says so once at load ("none for hi-IN"). A person who speaks Hindi to
  that hub cannot ask for anything of this skill.
- **Proposal.** A person who speaks Hindi writes the locale: the 69 intent files, the dialogs,
  the word "Sonos" and the word lists (suggestions 4 to 6 say what each needs). The locale then
  goes into `supported.json`.
- **Impact.** One more language of the hubs.

## 17. Teach the hub's speech recognition "Sonos speakers" and the imperative

- **Problem.** On a hub with 0.2.1, three spoken questions were written differently from what
  was said: "which sonospeakers do I have", "skipped the song in the office", "stopped music in
  the office" ([the audit](AUDIT.md#version-021)). 0.2.2 reads those three forms. That is a
  patch in the wrong place: the next form the recognizer writes is again a sentence of no
  skill, in any language, and every skill of the hub would need lists of its own. A line in the
  past tense also turns a statement into a request ("stopped the music in the office").
- **Proposal.** Fix it where the words are written. Give the recognizer of the hubs "Sonos" as
  a known word, and a bias towards the imperative at the start of a sentence said to a device:
  nobody tells a speaker what they did. Or put it right in one place after the recognizer and
  before the intent stages, for every skill. Then take "skipped", "stopped" and "sonospeakers"
  out of this skill
  (`sonos.next.music.*`, `sonos.stop.music.*`, `sonos.sleep.after.intent`,
  `sonos.discovery.*`, `SonosKeyword.voc`, `handed_back/en-US/`).
- **Impact.** Spoken sentences that reach their skill as they were said, in every language and
  for every skill; three patches fewer here.

## 18. Count what the recognizer writes, per skill sentence

- **Problem.** The three forms of 0.2.2 came from one evening and two voices: 15 spoken clips,
  9 of which reached the speakers. Nothing says how often a sentence of this skill is written
  wrong, or which ones.
- **Proposal.** Speak every row of [the table](REFERENCE.md#sentences-and-requests) to a hub
  with several voices, keep what the recognizer wrote beside what was said, and count. The
  bench that plays the clips is not in this repository.
- **Impact.** Says whether three forms are the whole problem or the first three, before
  anybody writes a fourth.

## 19. Read a transport verb only where a request has it

- **Problem.** A sentence a stage hands to the skill, and that is not one of its lines, is taken
  when it holds a word of the intent's `.required` list. The list cannot say where the word
  stands. Beside six other skills, in a home with Sonos only, "who can stop the music" stopped
  the music, "I will stop the music in the office" stopped it without the room, and "did you
  skip the song" skipped one ([the audit](AUDIT.md#the-forms-of-022-beside-the-other-skills)).
  0.2.2 keeps the past tense away with a list of subjects ("I stopped", "who skipped"); a list
  like that for the present tense would never end.
- **Proposal.** For the transport intents (stop, pause, resume, next, previous), take a
  sentence that is not one of the skill's lines only when its verb comes first, after an
  optional "please" or "can you" (`SonosSkill._kept_away`). Measure it beside the other skills
  before and after, with the statements of the audit.
- **Impact.** A question or a statement about the music no longer stops or skips it. Some
  paraphrases a stage matched rightly would be handed back; the measurement says how many.

## 20. Let a word list leave a room's name alone

- **Problem.** A phrase of an intent's `.blacklist` keeps the intent away wherever it stands in
  the sentence. Since 0.3.0 the skill itself leaves a room named "Ago" alone (`TIME_WORDS`:
  a time word directly after the room's preposition is a name), but the intent stages read the
  same lists and still refuse the sentence, so it reaches the skill only through its fallback,
  after every published intent of the hub ([known issue 18](AUDIT.md#known-issues)).
- **Proposal.** In the intent specification the stages follow, let a blacklist phrase be marked
  as "not inside a slot", and have the stages and `_kept_away` test such a phrase on the
  sentence without its slot values. Mark the time words ("ago") and leave the others ("movie")
  as they are. Measure beside the other skills with the statements of the audit before and
  after.
- **Impact.** A room named like a time word is reached as fast as any other. Nothing changes for
  a sentence that says when something happened.

## 21. One cleaner for the words of a home

- **Problem.** A title, an artist or a room from the home is cleaned by the skill's own
  `outside` (`thalovant_skillkit.safety.speakable`, and braces out). SkillKit's client offers
  `Outcome.values()`, which uses `outside_text.dialog_safe` and also takes out `( ) [ ] |`:
  "Rumours (Deluxe Edition)" becomes "Rumours Deluxe Edition". The skill does not use it, so
  that 0.3.0 says and shows what 0.2.2 did. Its lines are filled by `str.format`, which gives
  those marks no meaning.
- **Proposal.** Decide it once in SkillKit for every connector skill: either `Outcome.values()`
  keeps brackets for a skill whose lines are filled that way, or the skills agree that a title
  is said without them. Then use `Outcome.values()` here and delete `outside`.
- **Impact.** One cleaner for the fleet. If brackets go, titles read slightly differently on a
  screen; a voice says them the same.

## 22. Say nothing when the skill is unloaded in the middle of a request

- **Problem.** A request that is waiting when the skill is unloaded ends as `closed`, and the
  skill says "Your Thalovant home bridge didn't answer in time", as it did before SkillKit told
  this case apart from a timeout (`UNANSWERED` in `__init__.py`). The bridge may have answered
  in time: the hub stopped listening. SkillKit's reference suggests saying nothing.
- **Proposal.** Decide whether silence or a line of its own ("I was restarted, so I can't tell
  if that worked") is better for somebody who is waiting, and change `UNANSWERED[CLOSED]`.
- **Impact.** One sentence during a hub's update, for whoever asked in that second.
