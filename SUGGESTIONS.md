# Suggestions

Proposals for the people who maintain this skill. Each one says what is wrong or missing, what to
do, and what it would change. None is done.

## 1. Test against a real hub, bridge and speaker

- **Problem.** Every test speaks to a simulated router (`test/house.py`). No request of this skill
  has reached a real home bridge or a speaker.
- **Proposal.** Install the pre-release on one hub, link one home with a Sonos connector, and say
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

## 4. Sentences for the queue, repeat one, and the speech level

- **Problem.** The connector has `play_media` with `enqueue: next | add`, `repeat` with `one`, and
  `home_theater` with `level`; the skill has no sentence for them. "Repeat this song", handed back
  by the Music Assistant skill in a home without it, is read as repeat all. "Add Formidable to the
  queue" is handed back to the other skills.
- **Proposal.** Three intents in English and French first (`sonos.queue.add`, `sonos.repeat.one`,
  `sonos.speech.level`), with their rows in `INTENTS`. The 14 other locales need a translator.
- **Impact.** Every verb value of the connector can be said.

## 5. Translate the 46 English lines of the 14 other locales

- **Problem.** The short confirmations ("Paused.", "Night sound is on for …") are English in 14
  locales, and 19 failure lines say only that something failed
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
  13.5 s (`connector.ConnectorLink.ask`).
- **Proposal.** Answer from the response handler instead of waiting in the intent handler, keeping
  the per-request table that already exists.
- **Impact.** Many slow homes at once no longer hold as many threads.

## 8. Let the router say which music system a room belongs to

- **Problem.** In a home with both Music Assistant and Sonos online, the hub cannot know whether
  "the kitchen" is a Sonos room. Today a sentence that starts music or skips a track goes to Music
  Assistant unless "Sonos" is said, and a sentence about a room's volume, pause or grouping goes
  to Sonos; a room only Music Assistant knows is then answered with "no such speaker".
- **Proposal.** The router's stamp could carry, per request, which connector owns the room that
  was said, resolved at home.
- **Impact.** The room decides, for every sentence, and "Sonos" never has to be said.
