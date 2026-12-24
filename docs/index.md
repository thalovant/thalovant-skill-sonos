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
- `ConnectorLink.ask` in [`connector.py`](../thalovant_skill_sonos/connector.py): one request, one
  answer, matched on the request id and the turn's session.
- `OwnLines.read` in [`lines.py`](../thalovant_skill_sonos/lines.py): a sentence read against the
  skill's own lines, each slot as it was said.
- [`slots.py`](../thalovant_skill_sonos/slots.py): the one place a said value is changed (a
  room's article, a level, a duration, a signed setting, a service said after "on").
- `SonosSkill.can_answer` and `_kept_away` in `__init__.py`: the fallback claim, and the word
  lists that keep an intent away from a sentence.
- [`test/parsing.py`](../test/parsing.py): the parsing cases, the stages of a hub, and the bench
  that `test/test_parsing.py` and `python test/parsing.py` run.
- [`test/house.py`](../test/house.py): the simulated router the tests speak to.
