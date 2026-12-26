# Sonos

Voice control of a home's Sonos speakers from a Thalovant hub. The skill does not reach a speaker:
it asks the home that spoke through the hub's home router, and the home's bridge acts. For direct
control on the same network, use the original skill,
[smartgic/skill-sonos-controller](https://github.com/smartgic/skill-sonos-controller).

- [What it needs, what to say, how to install](../README.md)
- [Who answers a sentence, the requests, what is said, the languages](../REFERENCE.md)
- [Common questions](../FAQ.md)
- [Known limits and what was verified](../AUDIT.md)
- [Changes](../CHANGELOG.md) and [quick facts](../QUICK_FACTS.md)
- [What CI runs](../.github/CI.md)
- [Maintenance report](../MAINTENANCE_REPORT.md) and [suggestions](../SUGGESTIONS.md)
- [Sentences read but not published](../thalovant_skill_sonos/handed_back/README.md)
- [License](../LICENSE)

## Where things are in the code

- `SonosSkill._ours` in [`__init__.py`](../thalovant_skill_sonos/__init__.py): the order in which
  the skill decides to answer, hand back or say that the home is offline.
- `SonosSkill._wanted_elsewhere` in the same file: the question to the core, "would another skill
  take this sentence?", asked before a sentence is handed back because Music Assistant is online.
- `INTENTS` and `ANSWERS` in the same file: the two tables everything else follows.
- `SonosSkill._ask` and `speak_outcome` in `__init__.py`: one request handed to SkillKit's client
  of the home router (`thalovant_skillkit.connector.ConnectorLink`, which matches the answer on
  the request id and the turn's session), and the line for each way it can end (`ANSWERS`,
  `HUB_DIALOGS`, `UNANSWERED`). The skill has no client of its own.
- `OwnLines.read` in [`lines.py`](../thalovant_skill_sonos/lines.py): a sentence read against the
  skill's own lines, each slot as it was said.
- [`slots.py`](../thalovant_skill_sonos/slots.py): the one place a said value is changed (a
  room's article, a level, a duration, a signed setting, a service said after "on").
- `SonosSkill.can_answer` and `_kept_away` in `__init__.py`: the fallback claim, and the word
  lists that keep an intent away from a sentence.
- [`test/parsing.py`](../test/parsing.py): the parsing cases, the stages of a hub, and the bench
  that `test/test_parsing.py` and `python test/parsing.py` run.
- `SonosSkill.initialize`, `_langs_with` and `_only` in `__init__.py`: an intent is registered
  for the languages of the hub that have a sentence for it, and `registered_line` is the one
  line the hub's log gets about it. [`test/test_loading.py`](../test/test_loading.py) loads the
  skill in a real core with a language that lacks sentences and one that has no locale.
- [`test/house.py`](../test/house.py): the hub of the tests, with SkillKit's `FakeRouter` as the
  simulated router. [`test/test_connector.py`](../test/test_connector.py) and
  [`test/test_households.py`](../test/test_households.py) ask through it.
