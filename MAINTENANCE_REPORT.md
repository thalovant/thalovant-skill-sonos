# Maintenance report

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
