# Maintenance report

## 2026-12-26: the hub's wait during a skill update is gone on image v1.36.2

- Documents only (`AUDIT.md`, "Versions 0.2.2 and 0.3.0"). No code or test changed.
- Why: the audit said a question to another skill waits 10.5 s while the hub reloads this one. That was the
  hub's wait, and hub image v1.36.2 removes it.
- Measured on Daily Desk on 2026-12-26: this skill updated live from 0.2.2 to 0.3.0 (the reload took 17.8 s)
  while "what time is it" was asked about once a second: 62 questions, all answered, median 0.39 s, 0.89 s at
  most. One hub, one timed update. Hubs on an older image still have the wait.
- Verification: no test run, since no code changed; the numbers are the timing script's output.

**Transparency report.** AI model: Claude Fable 5.2 (`claude-fable-5-2`), Claude Code. Actions: ran the
timing script against the hub and wrote this entry and the audit sentence. Oversight: a maintainer made the
two version changes on the hub; no human review of the text before the pull request.

## 2026-12-25: 0.3.0 released, and what a hub showed

- **Why:** the documents still said 0.3.0 was not released and that 0.2.2 and 0.3.0 had not been on a hub.
- **What:** documents only. `AUDIT.md` has a section for the hub runs of 0.2.2 and 0.3.0 and says what they did not cover; `README.md`, `QUICK_FACTS.md` and `CHANGELOG.md` say the same. No code, sentence or test changed.
- **The release:** tag `v0.3.0` on the merge of pull request #6, wheel on the GitHub release, published to the Thalovant marketplace on the stable channel. One hub carries the skill; it was moved from 0.2.2 by a live update.
- **Verification:** on that hub, 29 typed questions in two sets, all right (15 of 15 and 14 of 14), with the times in `AUDIT.md`. The load log had no error. Nothing was spoken to 0.3.0.
- **Not covered:** Spotify by artist and grouping were not asked again; more than one request at a time was not tried.
- **Transparency Report:** AI model Claude Fable 5.2 (`claude-fable-5-2`) in Claude Code. It merged, tagged and published the release, ran the questions through the hub and wrote these lines. A person asked for the release and started the update on the hub. No human line-by-line review.

## 2026-12-25: version 0.3.0, the client of the home router is SkillKit's

Needs a hub on image v1.36.0 or newer: the hub image pins SkillKit by hash (0.46.1 from v1.36.0, 0.43.1 before), so on an older image this version's install is refused and 0.2.2 stays the version to pin.

### What changed

| Area | Change | Why |
| --- | --- | --- |
| Client of the home router | `thalovant_skill_sonos/connector.py` is deleted. `SonosSkill.initialize` builds `thalovant_skillkit.connector.ConnectorLink.for_skill(self)` and keeps it as `SonosSkill.home`; `SonosSkill._ask` hands it each request. `SonosSkill.shutdown` and `SonosSkill.link` are gone: `for_skill` closes the link when the skill is unloaded | thalovant-skillkit 0.46.0 has the one client for every connector skill. Three skills had each written it |
| What stays in the skill | `verbs.CONNECTOR` (the connector id, `"sonos"`), beside the closed verb set that was already in `verbs.py`. `UNANSWERED` (how a request without an answer ended, to its dialog) and `hub_dialog` (the router's own answer, to its dialog) in `__init__.py`, beside `ANSWERS`, `ERROR_CODES` and `HUB_DIALOGS` | The kit ships no sentences and knows no connector's verbs |
| `SonosSkill.speak_outcome` | Reads `Outcome.kind`: `answer`, `hub_error`, and the four of `UNANSWERED` | The kit tells a router error, a full link and a closed link apart from an answer and a timeout |
| Dependency | `thalovant-skillkit>=0.46.0` in `pyproject.toml` (runtime and the `test` extra) and in `.github/workflows/ci.yml` (the `skillkit` input of the shared skill CI) | `thalovant_skillkit.connector` is new in 0.46.0 |
| Tests | [`test/house.py`](test/house.py): the hand-made router is replaced by SkillKit's `testing.FakeRouter` (`home_router`). [`test/test_connector.py`](test/test_connector.py): rewritten, 45 cases: the request, the link the skill builds, every way a request ends and its line. [`test/test_households.py`](test/test_households.py): ten homes are asked four at a time. [`test/test_gate.py`](test/test_gate.py): two tests for the review remarks below. `test/test_dialogs.py`, `test/test_contract.py`: the kinds and the version | |
| Version | `0.3.0` (`thalovant_skill_sonos/version.py`, the only place; `pyproject.toml` reads it) | A new minimum for the dependency, and a cap that is new |

### How each outcome is said, before and after

| What happens | 0.2.2 (the skill's client) | 0.3.0 (`Outcome.kind`) | Dialog, in both |
| --- | --- | --- | --- |
| The home answers: a success, an answer to a question, an error of its own | `answer` | `answer` | by `speech_key` or `error_code` (`ANSWERS`, `ERROR_CODES`), with the answer's placeholders through the skill's cleaner |
| The router answers `not_linked` | `answer` with `hub_error` | `hub_error` | `link.none` |
| The router answers `agent_unavailable`, the request had not left, or it only reads | `answer` with `hub_error` | `hub_error` | `link.offline` |
| The router answers `agent_unavailable`, the request had left and changes something | `answer` with `hub_error`, `delivered` | `hub_error`, `delivered` | `link.lost` |
| The router answers `busy` | `answer` with `hub_error` | `hub_error` | `error.busy` |
| The router answers `not_available` | `answer` with `hub_error` | `hub_error` | `link.not_available` |
| The router answers `invalid_request` | `answer` with `hub_error` | `hub_error` | `music.failed` |
| The router answers `unsupported` | `answer` with `hub_error` | `hub_error` | `link.outdated` |
| The router answers `timeout` | `answer` with `hub_error` | `hub_error` | `link.timeout` |
| The router answers a code the skill has no line for, or something that is no error | `answer`, `origin: "hub"` | `hub_error` (`other`) | `music.failed` |
| Nothing says `routed` within 3 s | `unrouted` | `unrouted` | `hub.unreachable` |
| `routed`, and no answer within 13.5 s | `timeout` | `timeout` | `link.timeout` |
| The skill is unloaded while the request waits | `timeout` | `closed` | `link.timeout` |
| The stamp says the home's Sonos link is offline | no request | no request | `link.offline` |
| The stamp names no Sonos link | no request | no request | none: the sentence is handed back |

Where SkillKit's client does something else than the skill's did:

| | 0.2.2 | 0.3.0 | Can a person notice? |
| --- | --- | --- | --- |
| Waits | 3 s for `routed`, then 13.5 s | the same numbers | No |
| Requests waiting at once | no limit | four; the fifth is `busy`, not sent, and hears `error.busy` | Yes, when five sentences for Sonos wait on one hub at the same moment: the fifth person hears "Too many requests right now. Try again in a moment." Before, the fifth was sent; on a hub whose handler pool has five threads, none was then left to deliver an answer |
| A bus client that is not connected | the handler waited up to 10 s for the connection, then 3 s, then `hub.unreachable` | nothing is sent; `hub.unreachable` at once | Hardly: the line is the same, and it goes out through the same bus. A request that would have left after a short reconnection is no longer sent |
| A bus that cannot send | the error left the handler: no line of the skill's | `unrouted`: `hub.unreachable` | Only if the bus can send again a moment later |
| Which answer counts | the stamp names the session, and the request id if it names one | the stamp names the session and the request id | No: the router writes both on everything it sends |
| A request id | 32 hexadecimal characters (`uuid4`) | 32 hexadecimal characters (`secrets`) | No |
| A hub answer with a code of a home (`not_found`) and a second reading of the sentence | asked a second time | not asked again; `music.failed` | No: the router has no such answer |
| Cleaning a title, an artist, a room | the skill's `outside` | the skill's `outside`: `Outcome.values()` is not used | No. `Outcome.values()` would also take out `( ) [ ] \|` and change "Rumours (Deluxe Edition)" |

### Decisions

- **The cap of four is the kit's and is kept.** A larger number would move the point at which
  the answers have no thread left ([known issue 6](AUDIT.md#known-issues),
  [suggestion 7](SUGGESTIONS.md#7-do-not-block-a-handler-thread-while-a-home-answers)).
- **A closed link is said as a timeout**, as before. The kit's reference suggests saying
  nothing; that would be a change in what a person hears
  ([suggestion 22](SUGGESTIONS.md#22-say-nothing-when-the-skill-is-unloaded-in-the-middle-of-a-request)).
- **A hub answer that is no error is a plain failure**, as before (`hub_dialog`): the kit reads
  the code of any answer with `origin: "hub"`.
- **No `validate` is passed to the link.** `verbs.py` builds and checks every request before the
  link is asked.
- **The link is built before the fallback and the intents are registered**, so that no sentence
  can arrive before it. The skill's own client was made on first use.
- **The two remarks CodeRabbit left on pull request 5.** A room literally named "Ago" is skipped
  and stopped by its name again ([known issue 18](AUDIT.md#known-issues): a time word that
  directly follows the room's preposition is the room's name; a time keeps the word before it,
  so the statements stay away). "Skipped the song on the music player"
  ([known issue 19](AUDIT.md#known-issues)) is by design and now said where the unpublished
  lines are described.

### Verification

The whole suite was run once on the final Python files, in one pytest process, on Python 3.12
with thalovant-skillkit 0.46.0 from PyPI and the current releases of the rest: 4,226 passed in
433 s, none failed, none skipped. That is 58 more tests than 0.2.2 has: 24 in
`test/test_connector.py` (45 now), 32 in `test/test_dialogs.py` (every kind of `UNANSWERED` in
every locale), 3 in `test/test_gate.py`, one fewer in `test/test_households.py` (the module that
was deleted is no longer read for tables that grow).

Before that run, `test/test_connector.py`, `test/test_households.py` and `test/test_gate.py`
were run alone: 388 passed in 5 s. A first run of the first two files alone had one failure:
`test_nothing_about_a_home_stays_on_the_skill` depended on an earlier test file having read the
French word lists. It now leaves that cache of locale files out, as it left the others out.

`ruff check .`, and `ruff check --select E9,F63,F7,F82 .` as `test.yml` runs it, are clean.
`thalovant-skillkit check --no-fleet` and `--fleet-only` passed (12 notes, none about a sentence
of this change: no sentence changed). The wheel and the source archive build as `0.3.0`, require
`thalovant-skillkit>=0.46.0`, hold no `connector.py` and pass `check-artifacts`.

Not run for 0.3.0: the whole suite on Python 3.11 and 3.14 (the checks of the pull request run
it on 3.11, 3.12 and 3.14); anything on a hub's package versions (a hub's image carries
thalovant-skillkit 0.43.1, which this version cannot be installed with); the parsing bench
`python test/parsing.py` and the measurement beside the other skills (no sentence and no word
list changed; `test/test_parsing.py`, which sends every English and French sentence through hub
order, is part of the suite and passed); `check_installed.py` on the built wheel; `twine check`.

Not verified: 0.3.0 on a hub. It cannot be installed on one until the hub image carries
thalovant-skillkit 0.46.0. SkillKit's client met SkillKit's `FakeRouter` here, never the real
router, a real bus client or a bridge ([AUDIT.md](AUDIT.md#not-proven)).

### After the review of the pull request

CodeRabbit left two remarks on #6, both right, both taken. [QUICK_FACTS.md](QUICK_FACTS.md) said 0.3.0 was "on the stable channel"; it is not tagged and not released, and the line now says so. [REFERENCE.md](REFERENCE.md), [AUDIT.md](AUDIT.md) (known issue 6) and [SUGGESTIONS.md](SUGGESTIONS.md) (7) gave 13.5 s as the longest wait of a handler; that is only the wait for the answer after `routed`. One request waits up to 3 s for `routed` and then 13.5 s (`ROUTED_WAIT`, `ROUTER_DEADLINE + ANSWER_MARGIN` in `thalovant_skillkit.connector`): 16.5 s, and a sentence that is asked for twice makes two requests, 33 s. The same was true of 0.2.2's own client; only the documents were wrong. Corrected at the same time: QUICK_FACTS and AUDIT said 0.2.2 had never been on a hub; it was loaded by a production hub on 2026-12-25 and asked 12 typed and 6 spoken questions, all answered right. Those were documents only.

Then the two remarks of pull request 5, which this pull request had first left with a written reason. The first is fixed in the code: `TIME_WORDS` and `SonosSkill._rooms_named_like_a_time_left_out` in [`__init__.py`](thalovant_skill_sonos/__init__.py), with 10 tests in [`test/test_gate.py`](test/test_gate.py) (4 sentences to a room called Ago that are now sent, 6 that say when and are still handed back; the 4 fail without the change). The second is not a fault of the code: "skipped the song on the music player" is read by the same published line that reads "skip the song on the music player", the words name no room, and the other skills are asked first for both. What was wrong was the sentence that said past-tense forms without a room are never read from a published line; [`handed_back/README.md`](thalovant_skill_sonos/handed_back/README.md) now says what happens.

And one remark of pull request 2, on a test: `test_a_failed_pypi_job_does_not_stop_the_other_publications` in [`test/test_contract.py`](test/test_contract.py) marked a job's `if:` in the same entry as its `needs:`, so a publication written `if: false` before `needs: build` passed. The two are now kept apart (`_needs_and_conditions`), and a test writes the keys in both orders. The other remark of that pull request (QUICK_FACTS said 0.1.0 was "on the stable channel" before it was published) is the same line as the first remark above.

Run for these changes: the whole suite once on Python 3.12 with SkillKit 0.46.0, before the last test was added: 4,235 passed in 479 s; then `test/test_contract.py` alone: 10 passed. `ruff check .` is clean.

### Transparency report

- **AI model**: Claude Fable 5.2 (`claude-fable-5-2`, Anthropic), working as a coding agent.
- **Actions taken**: read SkillKit 0.46.0's client, its reference and its test doubles; deleted
  the skill's client and moved the skill to SkillKit's; wrote `UNANSWERED`, `hub_dialog` and
  `SonosSkill._ask`; compared the two clients line by line and the two cleaners on 42 sample
  values; read the two open remarks of pull request 5 and checked each against the code and the
  tests; rewrote and added tests; wrote these documents; ran the tests on one laptop.
- **Oversight**: asked for by the coordinating agent session. This change is a pull request a
  person reviews. No speaker, bridge or hub was used. Nothing was merged, tagged, released or
  deployed by the agent.

## 2026-12-25: checks run from the shared skill CI

- **Why:** this repository's test, intent and package workflows were copies of what every skill runs, and every merge ran again on `main` the checks its pull request had just passed on the same files.
- **What:** `.github/workflows/ci.yml` calls `skill-ci.yml` in `thalovant/.github` with the same Python versions, install and test commands. `test.yml`, `intents.yml`, `artifacts.yml`, `runtime.yml` and `.github/scripts/ci_scope.py` are removed. `release.yml` is unchanged.
- **Pin (same day):** `ci.yml` names the shared workflow by full commit, with the comment `# main`, as the supply-chain check requires. A change to the shared file reaches this skill only when that line moves.
- **Verification:** the pull request's own run: lint, the intent and package checks, and the suite on each Python version.
- **Not covered:** no release was cut. The release workflow installs and tests on its own, as before.
- **Transparency Report:** AI model Claude Fable 5.2 (`claude-fable-5-2`) in Claude Code. No human line-by-line review.

## 2026-12-24: version 0.2.2, three sentences as a hub's speech recognition wrote them

### What changed

| Area | Change | Why |
| --- | --- | --- |
| Sentences, English | `sonos.discovery.intent`: two lines with "sonospeakers". `sonos.next.music.intent`: "skipped" beside "skip" in the line with a room. `sonos.stop.music.intent`: "stopped" beside "stop" in the line with a room | On a hub with 0.2.1, three spoken questions were written "which sonospeakers do I have", "skipped the song in the office" and "stopped music in the office", and none reached a Sonos request ([AUDIT.md](AUDIT.md#version-021)) |
| Sentences, English | `sonos.sleep.after.intent`: "stopped" beside "stop" in the six lines that say "the music" | With "stopped" in the stop line alone, "stopped the music in twenty minutes" read as a room called "twenty minutes", which the stop intent's blacklist refuses: the sentence was handed back, where 0.2.1 at least named the sleep timer |
| The word "Sonos" | `en-US/vocab/SonosKeyword.voc` holds "sonospeakers" | `SonosSkill.names_sonos` was false for the glued word: with Music Assistant online, the question was asked of the core and handed back when another skill would take it |
| Word lists | `.required`: "sonospeakers"; "stopped music", "stopped the music"; "skipped the song", "skipped the track", "skipped this song", "skipped this track" | A published line must hold a phrase of its intent's list, or the stages drop the intent (`test_every_line_of_an_intent_holds_one_of_its_required_words`) |
| Word lists | `sonos.stop.music.blacklist`: "stopped the movie" and the nine phrases like it. The blacklists of stop, next and the timed stop: "ago", and "I stopped" / "I skipped" with you, he, she, it, we, they and who | The blacklist named its verb: "stopped the movie in the kitchen", handed over by a stage, was sent as a stop in the kitchen. And a statement is not a request ([the measurement](AUDIT.md#the-forms-of-022-beside-the-other-skills)) |
| Read, not published | `handed_back/en-US/`: "stopped (the) music", "skipped this / the song / track" | The same tense without a room |
| Tests | `test/parsing.py`: 6 cases of `HARD`, the first three in the hub's words. [`test/test_gate.py`](test/test_gate.py): `HEARD`, `NOT_A_STOP`, `STATEMENTS` and 11 tests (96 cases). [`test/test_lines.py`](test/test_lines.py): 7 sentences read back, and `test_a_tense_only_a_recognizer_writes_is_in_the_english_lines_and_no_other`. `test/test_contract.py`: the version | |
| Version | `0.2.2` | |

No Python file of the package changed except `version.py`.

### Decisions

- **The forms with a room are published lines.** A stage that only names the intent hands over
  no slot, and the request would leave without its room; the room has to be read from a line.
  And the template engine, which has the published lines, is the first intent stage of a hub:
  on the hub another skill had answered "which sonospeakers do I have".
- **The forms without a room are read, not published.** "Stop the music" and "skip this song"
  are another skill's sentences. A published "stopped the music" would be asked before that
  skill; an unpublished one is read when a stage hands the sentence over or when no skill's
  intent matched it. Measured beside six other skills: with Music Assistant online they go
  where they went with 0.2.1.
- **The timed stop got the same tense.** It is the one sentence of another intent the new stop
  line would have taken and lost.
- **The required lists hold phrases, not the bare past tense.** The first lists of this change
  held "stopped" and "skipped". Measured beside six other skills, eight of ten statements then
  stopped or skipped the music in a home with Sonos ("the music stopped", "who stopped the
  music", "I skipped the song"). With the forms of the lines as phrases, and a subject or "ago"
  as a blacklisted phrase, none of thirteen did.
- **The word lists, not the code.** `SonosSkill._kept_away` and `lines.OwnLines` are unchanged:
  every rule of this change is a line of a locale file, which the stages read too.

Not done, and why:

- **No other language.** Nobody has seen what a recognizer writes for a French sentence, and
  none was made up (`test_a_tense_only_a_recognizer_writes_is_in_the_english_lines_and_no_other`).
- **No other verb or tense** ("paused", "skips"): three forms were seen, three are read.
- **The recognizer itself**, where the fault is
  ([suggestion 17](SUGGESTIONS.md#17-teach-the-hubs-speech-recognition-sonos-speakers-and-the-imperative)).
- **The present tense in another role** ("who can stop the music" stops it): older than this
  change, measured now, recorded as [known issue 17](AUDIT.md#known-issues).
- **No French bench, no whole measurement beside the other skills**: no French sentence
  changed; beside the other skills, 43 sentences about this change were measured and nothing
  else.

### Verification

The whole suite was run once on the final files, on Python 3.12 with the current releases:
4,168 passed in 554 s, none skipped (104 more tests than 0.2.1). Before that:

- the new tests with the vocabulary word, the "stopped the movie" phrases, the timed stop and
  the unpublished lines taken out again: 15 failed, as they should;
- `python test/parsing.py --per-intent --langs en-US` on Python 3.14 with a hub's package
  versions: all 3,810 generated English sentences, the 78 read but not published and the 63
  hard ones right in hub order ([the table](AUDIT.md#parsing)). That run had the lines of 0.2.2
  and its first word lists; the lists were narrowed after it and the bench was not run again;
- 43 English sentences beside six other skills in three kinds of home, 27 of them also with
  the lines of 0.2.1, three times as the word lists changed
  ([the table](AUDIT.md#the-forms-of-022-beside-the-other-skills)).

`ruff check .`, `thalovant-skillkit check --no-fleet` and `--fleet-only` passed; the wheel and
the source archive build as `0.2.2` and pass `check-artifacts`. The pull request's checks run
the whole suite on Python 3.11, 3.12 and 3.14.

Not run for 0.2.2: the French parsing bench (no French sentence changed), the whole
measurement beside the other skills, `check_installed.py` on the built wheel, and `twine
check`.

Not verified: 0.2.2 on a hub. No clip was spoken to it, no hub loaded it, and no speaker
skipped or stopped because of it ([AUDIT.md](AUDIT.md#not-proven)).

### Transparency report

- **AI model**: Claude Fable 5.2 (`claude-fable-5-2`, Anthropic), working as a coding agent.
- **Actions taken**: checked the first edits of six locale files against how the skill and the
  stages read them, and changed them (phrases in the required lists); added the timed stop,
  the blacklist phrases, the word in `SonosKeyword.voc` and the unpublished lines; wrote the
  tests and these documents; ran the tests, the English parsing bench and the measurement
  beside six other skills on one laptop.
- **Oversight**: asked for by the coordinating agent session, which gave the three sentences as
  the hub wrote them, the counts of the run on the hub (measured there by Thalovant) and the
  first edits of the six locale files. This change is a pull request a person reviews. No
  speaker, bridge or hub was used. Nothing was merged, tagged or published by the agent.

## 2026-12-24: version 0.2.1, a quiet load and source lines that hold for a stopped room

### What changed

| Area | Change | Why |
| --- | --- | --- |
| Loading | `SonosSkill.initialize` registers an intent for the languages of the hub that have a sentence for it: `_langs_with` finds and reads the file as the core does, `_only` narrows `native_langs` on the registering thread for one registration. `registered_line` is written once at info level | On a hub with eleven languages 0.2.0 wrote 274 warnings and 70 errors at each load: one per intent file that holds comments only, one per file of a language without a locale |
| Answers | The six lines of `sonos_not_on_this_source` name the source the room is set to and no longer say that something is playing; `NOT_ON_SOURCE` has a line for "what plays next" and one for repeat (4 new dialogs per locale) | A room that was stopped with a radio station loaded answered "What is playing in Office does not allow that." |
| Other locales | The 10 source lines are the English ones under the marker, as the 6 were: 140 English lines per locale | The rule those locales already follow |
| Tests | `test/test_loading.py`: the skill in a real core with English, French, German and Hindi, the log read; `test_no_line_about_a_source_says_that_something_is_playing` and 19 cases of `test_what_the_source_refuses_is_said_by_what_was_asked` in `test/test_dialogs.py` | |
| Version | `0.2.1` | |

### Decisions

- **The language list is narrowed in the skill, not in the kit or the core.** The hubs run a kit
  that has no hook for it. The core's `register_intent_file` reads `native_langs` once per call;
  an overridden property gives it the languages that have the file while that call runs, on that
  thread only. The alternative, calling the core's `register_template` per language, would copy
  what the core does around it (blacklists, required words, word lists) and drift from it.
- **The core's own reader decides whether a file has a sentence** (`ResourceFile`,
  `read_resource_file`, taken from the module that registers). If a later core keeps them
  elsewhere, `_langs_with` returns nothing to filter by and every file is registered for every
  language, as before: a noisy log, not a skill that fails to load.
- **No logger is silenced.** A warning the core writes about a file that has sentences is still
  written.
- **Repeat off, shuffle and crossfade keep the general line.** "A source that can't be repeated"
  is not what was asked by "turn off repeat".

Not done, and why:

- **No sentence in Hindi or in the 14 other locales** for what 0.2.0 added: nobody who speaks
  them wrote one ([suggestions 4 and 16](SUGGESTIONS.md)).
- **The comment-only files stay**: the kit's locale check wants them
  ([suggestion 10](SUGGESTIONS.md#10-let-a-locale-leave-an-intent-out)).
- **No answer "nothing is playing" for a stopped room**: the home decides the key
  ([suggestion 15](SUGGESTIONS.md#15-answer-nothing-is-playing-when-a-stopped-room-is-asked-what-plays-next)).
- **No measurement beside the other skills was repeated**: no sentence changed.

### Verification

The whole suite was run once, on Python 3.12 with the current releases: 4,063 passed and 1
failed in 599 s. The failure was a new test of `test/test_loading.py`, not the skill: it read
the languages of the session's shared skill, which depend on the tests that ran before it. The
test now gives its own languages. After that correction the whole suite was not run again; these
were:

- `test/test_gate.py` then `test/test_loading.py`, the order in which the test had failed, on
  Python 3.12 with the current releases: 250 passed;
- `test/test_loading.py` alone on Python 3.14 with a hub's package versions: 15 passed in 70 s;
- `test/test_dialogs.py`, `test/test_loading.py` and `test/test_contract.py` on
  thalovant-skillkit 0.41.0, the lowest version allowed: 3,248 passed.

`ruff check .`, `thalovant-skillkit check --no-fleet` and `--fleet-only` passed; the wheel and
the source archive build as `0.2.1` and pass `check-artifacts`; the wheel, installed alone,
passed its 792 tests. The pull request's checks run the whole suite, 4,064 tests, on Python
3.11, 3.12 and 3.14.

Not run for 0.2.1: the parsing bench on a hub's package versions (no sentence changed) and
`twine check`. Not verified: 0.2.1 on a hub, and the lines in a
real household ([AUDIT.md](AUDIT.md#not-proven)).

### Transparency report

- **AI model**: Claude Fable 5.2 (Anthropic), working as a coding agent.
- **Actions taken**: wrote the change to `initialize`, the dialogs in English and French, the
  tests and these documents; copied the English lines into the 14 other locales with a script;
  ran the tests named above on one laptop.
- **Oversight**: asked for by the coordinating agent session, which measured both faults on a
  hub with 0.2.0 and gave the counts; this change is a pull request a person reviews. No
  speaker, bridge or hub was used. Nothing was tagged or published by the agent.

## 2026-12-24: version 0.2.0, the second round of requests

### What changed

| Area | Change | Why |
| --- | --- | --- |
| Requests | `verbs.py` builds the 11 verbs connector specification 0.9.0 added (`sleep_timer`, `sleep_timer_status`, `transfer`, `seek`, `tone`, `sound_option`, `device_option`, `queue_next_up`, `queue_clear`, `line_in`, `battery`) and `play_media` with `enqueue`; their limits are copied from the specification | The specification defines them; the skill could not ask for them |
| Sentences | 34 intent files in English and French, each with its `.required` list and 18 with a `.blacklist`; 6 more files per language of lines read but not published, for the sentences the Music Assistant skill publishes | A request nobody can say is no feature |
| Answers | 85 dialogs in English and French; `ANSWERS` has a row for each of the 31 new keys; `FORMS` picks the dialog for one minute, less than a minute, and a level below zero; `NOT_ON_SOURCE` picks the line for what a source refused by what was asked (next or previous, a jump) | "1 minutes" and "minus -3" are not said. In a real household, 0.1.0 answered "skip the song in the office" on a radio station with "Your Sonos can't do that." |
| Answers, other locales | Nine answer lines of 0.1.0 that the 14 other locales said as their general failure line are now the English line, like the answers of 0.2.0 | So that no answer key of the home says only "could not do that": a room not found and a service that needs a sign-in are different things to hear |
| Room list | `SonosSkill._speak_list` says every available item of `targets`, whatever its `kind` | In a real household the room that led a group was left out: the home lists it as a `group` under its own name |
| Other locales | 34 intent files with comments only, 52 word-list files with one comment, 85 dialogs (81 in English, 4 as the general failure line), per locale | The kit's locale check wants the same files everywhere; no sentence was machine-made |
| Who answers | `Intent.needs_room`, `Intent.needs_music`: a sentence that names neither a room nor Sonos and that another skill owns without one is handed back | "Turn off the light", "what is the battery level", "skip forward 30 seconds" |
| Who answers | `SonosSkill._wanted_elsewhere`: with Music Assistant online, the core is asked whether another skill would take the sentence before it is handed back | 0.1.0 handed 45 English and 199 French test sentences to nobody |
| Parsing | `slots.NOT_ROOMS`, `slots.ROOM_WORDS`: the music or its player is not a room; `slots.whole`, `slots.minutes`, `slots.seconds`; a minus written onto a figure is kept (`lines._BEFORE`, `slots.as_said`) | Measured: "mute the music player" asked for a room "music player"; "set the bass to -5" set it to 5 |
| Word lists | `sonos.group.blacklist` holds "list", "shopping", "calendar" and their French words; round-1 lists hold the words of the new intents | Measured: "add milk to the shopping list" was sent as two rooms to group |
| Tests | `test/parsing.py` fills durations, levels and queue titles and checks the number in the request; `test/test_pipeline.py` has a second skill on the core and three tests of the question, and checks the language sent with a request; `test/house.py` has a fake core that answers it; `test/test_dialogs.py` checks that no answer key is said as a general failure in any locale | |
| CI | `test.yml`: 900 s per test (was 400) and 45 minutes per job (was 30) | The longest test sends 5,002 French sentences through a real core: 185 s on a laptop |
| Version | `0.2.0` | |

### Decisions taken from a measurement

Each of these was a number or a wrong request first. The measurements are in
[AUDIT.md](AUDIT.md#beside-the-other-skills-of-a-hub).

| Measured | Decision |
| --- | --- |
| 0.1.0, with Music Assistant online, handed 45 English and 199 French test sentences to nobody | Ask the core who would take the sentence before handing it back (`_wanted_elsewhere`) |
| With the skills' fallbacks among the stages asked, the Home skill's fallback claimed "turn on repeat mode" and "turn on / off shuffle mode" (6 English sentences), took them and answered "Home Assistant is taking too long" | `PROBE_STAGES` holds the intent stages only |
| « avance de 30 secondes dans la chanson », with a media server online, was handed to the Media skill | A jump forward or back is `sonos_only` once it names a room, Sonos or the music |
| "add milk to the shopping list" was sent as two rooms to group | `sonos.group.blacklist` holds "list", "shopping", "calendar", "reminder" and their French words |
| "set the bass to -5 in the living room" set it to 5 | The sign written onto a figure is kept (`lines._BEFORE`, `slots.as_said`) |
| "mute the music player", « baisse le son de la musique »: a room called "music player" was asked for (9 English, 15 French sentences of the Music Assistant skill) | `slots.NOT_ROOMS`: a closed list of words for the music and what plays it. "tv" is not in it: a room can be called TV |
| « coupe la musique dans une heure dans la cuisine » said the error line | Lines with the length before the room in `sonos.sleep.after` |
| « mets une minuterie de sommeil d'une demi-heure », beside the Timer skill, started a kitchen timer: no line held the shortened « d'une » and the Timer skill's prototype was nearer | The two shortened forms are lines of their own; `slots.worded_minutes` reads their length |
| The French sleep-timer file stood for 2,016 sentences | Fewer verbs and prepositions per line: 1,260. Still the largest file |
| In a real household "skip the song in the office" on a radio station said "Your Sonos can't do that." | A line per answer key in every locale, and by what was asked for `sonos_not_on_this_source` |
| In a real household the list of rooms left one out | Every item of `targets` is said |
| The whole suite went from two minutes to nine with 8,769 generated sentences | In the suite a stage asked alone gets one generated sentence in four (`ALONE_EVERY`); the hub's order gets all of them. `python test/parsing.py` runs everything |

Not done, and why:

- **No sentence for the new requests in the 14 other locales.** Nobody who speaks them wrote one.
- **No table of room words** (« bureau » for "Office"). The hub does not know a home's rooms.
- **"All rooms" is still sent as a room.** Left out of `NOT_ROOMS` on purpose: without a room the
  home would stop one room and say it is done. The connector has no request for every room
  ([suggestion 11](SUGGESTIONS.md#11-a-request-for-every-room-at-once)).
- **A room said with "speaker" after it by another skill's sentence** ("mute the kitchen
  speaker" is a line; "the Zoé Bérubé speaker" from a handed-back sentence is sent whole): 2
  English sentences of the Music Assistant skill. A room can be called "Kitchen Speaker".
- **"Go back 10 seconds on the Living Room", « avance de 30 secondes dans la cuisine », with a
  media server online** go to the Media skill, whose own intent matches first; nothing here can
  take them back.
- **French with every link online was not measured again**, nor the other skills' sentences on
  the last state of the code: the run was stopped to release the version
  ([suggestion 12](SUGGESTIONS.md#12-measure-french-beside-the-other-skills-with-all-links-online)).
- **The number of sentences per intent file was not cut further**
  ([suggestion 13](SUGGESTIONS.md#13-fewer-sentences-per-intent-file)).

### Verification

The whole suite, 4,024 tests, passed on Python 3.12 with the current releases in 539 s. Without
`test/test_parsing.py` it passed on thalovant-skillkit 0.41.0, the lowest version allowed (4,000
tests, 90 s). `ruff check .`, `thalovant-skillkit check --no-fleet` and `--fleet-only` passed; the
wheel and the source archive build as `0.2.0` and pass `check-artifacts`; the wheel, installed
alone, passed its 792 tests. The parsing bench ran on
a hub's package versions and stage order: every one of 3,767 English and 5,002 French generated
sentences sent the right request ([AUDIT.md](AUDIT.md#parsing)). The README's 48 English and 15
French examples were sent through that core and each sent the request the README says.

Not run for 0.2.0: `pytest` on a hub's package versions (only the parsing bench and the README's
examples ran there), Python 3.11 and 3.14 (the pull request's checks run them), the parsing tests
on thalovant-skillkit 0.41.0, `twine check`. The runs are in
[AUDIT.md](AUDIT.md#what-was-run).

Not verified: 0.2.0 on a real hub, with a real bridge or a real speaker
([AUDIT.md](AUDIT.md#not-proven)).

### Transparency report

- **AI model**: Claude Fable 5.2 (Anthropic), working as a coding agent.
- **Actions taken**: wrote the requests, the English and French sentences and dialogs, the gate,
  the question to the core, the tests and these documents; generated the comment-only files of
  the 14 other locales with a script; ran the tests and the measurements named above on one
  laptop. No sentence in a language other than English and French was written.
- **Oversight**: asked for by the coordinating agent session, which gave the list of requests and
  the traps to measure; this change is a pull request a person reviews. No speaker, bridge or hub
  was used. Nothing was tagged or published by the agent.

## 2026-12-24: version 0.1.0, the first release

### What changed

| Area | Change | Why |
| --- | --- | --- |
| Version | `0.1.0a1` became `0.1.0` in `thalovant_skill_sonos/version.py`; `test_the_identity_is_the_one_the_hub_expects` follows | Production hubs install from the stable channel. The release workflow publishes a pre-release to the alpha channel, where the hub this skill is meant for would not find it |
| Docs | `README.md`, `CHANGELOG.md`, `QUICK_FACTS.md`, `AUDIT.md`, `SUGGESTIONS.md` say 0.1.0 is the first release and what it was proven against | The number changed; what is proven did not |
| Release workflow | No job changed. A comment and `test_a_failed_pypi_job_does_not_stop_the_other_publications` record that `github-release` and `marketplace` need `build` only | A failure of the `pypi` job must not keep the wheel from the marketplace |

No code of the skill changed. 0.1.0 is 0.1.0a1 with another number: proven against a simulated
router and the real intent stages of a hub, not yet on a real hub, with a real bridge or a real
speaker ([AUDIT.md](AUDIT.md#not-proven)). 0.1.0a1 was never tagged or published.

### Verification

The whole suite, 2,535 tests (one more than before: the release workflow's job order), passed on
Python 3.12 with the current releases. `ruff check .` and `thalovant-skillkit check` passed; the
wheel and the source archive build as `0.1.0` and pass `check-artifacts`. The runs on Python 3.11
and 3.14 are the pull request's checks; the runs on a hub's package versions and on
thalovant-skillkit 0.41.0 were not repeated for a change of number
([AUDIT.md](AUDIT.md#what-was-run)).

`release.yml` was read, not run: `pypi`, `github-release` and `marketplace` each have
`needs: build` and no condition on another job. Not verified: anything on a real hub.

### Transparency report

- **AI model**: Claude Fable 5.2 (Anthropic), working as a coding agent.
- **Actions taken**: changed the version and the documents named above, added one test and one
  comment about the release workflow, ran the tests.
- **Oversight**: asked for by the coordinating agent session after it reviewed and merged the
  first pull request; this change is a pull request a person reviews. Nothing was tagged or
  published by the agent.

## 2026-12-24: version 0.1.0a1, the fork becomes a Thalovant connector skill

### What changed

The repository was forked from
[smartgic/skill-sonos-controller](https://github.com/smartgic/skill-sonos-controller) 0.3.0 and
rebuilt on branch `feat/sonos-connector`. Nothing is tagged or published.

| Area | Change | Why |
| --- | --- | --- |
| Package | `skill_sonos_controller` became `thalovant_skill_sonos`; distribution `thalovant-skill-sonos`; skill id `thalovant-skill-sonos.thalovant`; `pyproject.toml` only | The fork and the original can be installed side by side and are told apart |
| Speakers | SoCo, discovery, `controller.py`, `auth.py`, `constants.py`, `exceptions.py`, both `settingsmeta.json`, `docker/` removed | A shared hub is not on a home's network and has no setting that could belong to one home |
| Requests | `connector.py` (client of the hub's home router), `verbs.py` (one request per intent), the `INTENTS` and `ANSWERS` tables in `__init__.py` | Every sentence becomes one request of the `sonos` connector, answered by the home's bridge |
| Who answers | `SonosSkill._ours`, `pass_on`, the fallback at priority 91 | One skill answers a sentence on a hub that also runs the Music Assistant, Media, Home and Volume skills |
| Parsing | `lines.py` (a sentence read against the skill's own lines), `slots.py` (the one place a value is changed), `.required` and `.blacklist` word lists in English and French | Values as they were said, whichever intent stage matched; an intent kept away from a sentence that only looks like one of its own |
| Sentences | Intent lines another skill of the fleet publishes word for word moved to `handed_back/`; each line that ends in a room also exists with "Sonos" in the room's place; `sonos.authenticate` removed | The fleet check refuses a sentence with two owners |
| Languages | English and French rewritten; the 14 other locales regenerated from the original's translations | [What each locale says](REFERENCE.md#languages) |
| Tests | `test/` rewritten: gate, verbs, dialogs, connector, ten homes at once, lines, slots, contract, a real OpenVoiceOS pipeline, the parsing bench | [AUDIT.md](AUDIT.md) |
| CI | `test.yml`, `intents.yml`, `artifacts.yml`, `release.yml` (tag only) | [`.github/CI.md`](.github/CI.md) |
| Docs | `README.md` rewritten; `REFERENCE.md`, `CHANGELOG.md`, `QUICK_FACTS.md`, `FAQ.md`, `AUDIT.md`, `SUGGESTIONS.md`, `docs/index.md`, this file | |

### Decisions taken from a measurement

- **The skill reads every sentence itself.** The template engine hands slots in lower case; the
  prototype stage hands few. Letter for letter, 504 of 1,207 English requests were right from the
  stage's slots, 1,207 after ([the table](AUDIT.md#parsing)).
- **No room list is registered with any stage.** Rooms belong to a home, the stages to a hub. The
  template engine, asked first on a hub, reads a room from the line; three short forms are
  unpublished lines the fallback claims ([the scores](AUDIT.md#rooms-no-stage-was-told-about)).
- **With Music Assistant online, this skill keeps the room sentences Music Assistant has no line
  for.** Handing every sentence back left 258 of 643 English sentences without any answer,
  and 127 answered by the Volume, Home or Media skill; with the rule, 45 and 12
  ([the counts](AUDIT.md#beside-the-other-skills-of-a-hub)).
- **Word lists per intent in English and French.** On a hub with five skills, sentences two other
  skills handed back reached this skill as the prototype stage's later guess
  ("turn off the lamps" as "turn off shuffle").

### Verification

The whole suite, 2,534 tests, passed on Python 3.11, 3.12 and 3.14 with the current releases, on
Python 3.14 with the package versions of a Thalovant hub, and on Python 3.12 with
thalovant-skillkit 0.41.0, the lowest version allowed. `ruff check .`, `thalovant-skillkit check`
and `check-artifacts` passed; the built wheel, installed alone, passed its 418 tests. The runs,
versions and times are in [AUDIT.md](AUDIT.md#what-was-run); the parsing and coexistence
measurements in [AUDIT.md](AUDIT.md#parsing) and
[AUDIT.md](AUDIT.md#beside-the-other-skills-of-a-hub).

Not verified: anything on a real hub, with a real bridge or a real speaker
([AUDIT.md](AUDIT.md#not-proven)).

### Transparency report

- **AI model**: Claude Fable 5.2 (Anthropic), working as a coding agent.
- **Actions taken**: wrote the package (`__init__.py`, `connector.py`, `verbs.py`, `lines.py`,
  `slots.py`), the English and French locale files, the tests, the CI workflows and every document
  of this change; generated the 14 other locales with a script from the original's translations,
  without translating anything; ran the tests and the measurements quoted in `AUDIT.md`.
- **Oversight**: the work was directed by a coordinating agent session that passed on the product
  owner's requirements. No person reviewed the code or the documents before the pull request was
  opened. Nothing was merged, tagged, released or deployed. No test ran against a real hub, bridge
  or speaker.
