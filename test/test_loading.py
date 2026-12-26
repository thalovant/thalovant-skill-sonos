"""What the skill writes in a hub's log when it loads, and what it registers.

A hub runs more languages than the skill has sentences for: a language whose intent file holds
comments only (German, for what 0.2.0 added), and a language the skill has no locale for
(Hindi). On a real hub 0.2.0 wrote 274 warnings and 70 errors at load for those. Here the skill
is loaded in a real OVOS core with such a set of languages and the log is read.
"""
from __future__ import annotations

import logging
import threading
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest import mock

import pytest

ovoscope = pytest.importorskip("ovoscope")

from house import SKILL_ID, answer, home_router  # noqa: E402
from test_pipeline import PIPELINE, matched, utterance  # noqa: E402
from thalovant_skillkit.testing import FakeRouter  # noqa: E402
from thalovant_skillkit.testing_ovos import capture_turn, managed_minicroft  # noqa: E402

import thalovant_skill_sonos  # noqa: E402
from thalovant_skill_sonos import INTENTS, SonosSkill, registered_line  # noqa: E402

pytestmark = pytest.mark.skipif(not ovoscope.is_pipeline_available(PIPELINE),
                                reason="needs the Padatious, Adapt, stop, converse and fallback stages")
#: The hub's languages in this test: two with every sentence, one with the sentences of 0.1.0
#: only, one the skill has no locale for.
SECONDARY = ["fr-FR", "de-DE", "hi-IN"]
#: The intent files of 0.1.0, which German has sentences for.
ROUND_ONE = 35


def written(record: logging.LogRecord) -> str:
    """The line a log record stands for."""
    try:
        return record.getMessage()
    except (TypeError, ValueError):
        return str(record.msg)


class Loaded:
    """A running core, every line logged while it started, and the skill in it."""

    def __init__(self, croft: Any, logged: list[tuple[int, str, str]]) -> None:
        """Keep the core and what was logged (level, logger, line) while the skill loaded."""
        self.croft = croft
        self.logged = logged

    @property
    def skill(self) -> SonosSkill:
        """The skill instance the core loaded."""
        return self.croft.plugin_skills[SKILL_ID].instance

    def lines(self, *words: str) -> list[str]:
        """The logged lines that hold every one of `words`, whichever logger wrote them."""
        return [line for _, _, line in self.logged if all(word in line for word in words)]


@pytest.fixture(scope="module")
def loaded() -> Iterator[Loaded]:
    logged: list[tuple[int, str, str]] = []
    handle = logging.Logger.handle

    def keep(logger: logging.Logger, record: logging.LogRecord) -> None:
        logged.append((record.levelno, logger.name, written(record)))
        handle(logger, record)

    # OVOS loggers do not propagate, so no handler on the root logger would see them.
    with mock.patch.object(logging.Logger, "handle", keep), \
            managed_minicroft([SKILL_ID], extra_skills={SKILL_ID: SonosSkill}, default_pipeline=PIPELINE,
                              pipeline_config={"ready_gate": {"skills_required": False}},
                              lang="en-US", secondary_langs=SECONDARY, max_wait=180) as running:
        yield Loaded(running, list(logged))


@pytest.fixture
def router(loaded: Loaded) -> Iterator[FakeRouter]:
    made = home_router(loaded.croft.bus)
    yield made
    made.close()


def test_the_hub_runs_the_four_languages(loaded: Loaded) -> None:
    assert sorted(lang.lower() for lang in loaded.skill.native_langs) == ["de-de", "en-us", "fr-fr", "hi-in"]


def test_a_language_without_sentences_writes_no_warning(loaded: Loaded) -> None:
    assert loaded.lines("no valid samples") == []


def test_a_language_without_a_locale_writes_no_error(loaded: Loaded) -> None:
    assert loaded.lines("Unable to find") == []


def test_the_skill_itself_writes_nothing_above_info(loaded: Loaded) -> None:
    assert [line for level, logger, line in loaded.logged
            if level >= logging.WARNING and logger in (SKILL_ID, "thalovant_skill_sonos")] == []


def test_one_line_says_which_languages_have_sentences(loaded: Loaded) -> None:
    lines = loaded.lines("sentences registered")
    assert lines == [f"sonos: sentences registered for de-DE ({ROUND_ONE} of {len(INTENTS)} intents), "
                     f"en-US ({len(INTENTS)} of {len(INTENTS)}), fr-FR ({len(INTENTS)} of {len(INTENTS)}); "
                     "none for hi-IN"]


def test_every_handler_is_registered_once(loaded: Loaded) -> None:
    names = [name.removesuffix(".intent") for name in INTENTS]
    assert sorted(loaded.skill._intent_handlers) == sorted(names)
    for name in names:
        assert len(loaded.croft.bus.ee.listeners(f"{SKILL_ID}:{name}")) == 1, name


@pytest.mark.parametrize(("lang", "text", "intent", "args"), [
    ("en-US", "turn up the volume in the kitchen", "sonos.volume.up",
     {"target": {"name": "kitchen"}, "value": 10, "mode": "relative"}),
    ("fr-FR", "mets la musique en pause dans la cuisine", "sonos.pause.music",
     {"target": {"name": "cuisine"}, "value": "pause"}),
    ("de-DE", "pausiere musik auf sonos", "sonos.pause.music", {"value": "pause"}),
    # A sentence of 0.2.0, which German has no line for, in the two languages that have one.
    ("en-US", "set a sleep timer for 30 minutes in the kitchen", "sonos.sleep.set",
     {"target": {"name": "kitchen"}, "minutes": 30}),
    ("fr-FR", "mets une minuterie de sommeil de 45 minutes dans la cuisine", "sonos.sleep.set",
     {"target": {"name": "cuisine"}, "minutes": 45}),
])
def test_a_sentence_still_matches_in_each_language_that_has_it(
        loaded: Loaded, router: FakeRouter, lang: str, text: str, intent: str, args: dict) -> None:
    router.default = answer("music_paused", player="Cuisine")
    turn = capture_turn(loaded.croft, utterance(text, lang, f"loading-{lang}-{intent}"), timeout=20)
    assert [name.removesuffix(".intent").split(":")[-1] for name in matched(turn)] == [intent]
    request = router.last().data
    assert request["args"] == args and request["lang"] == lang


# -- the same, piece by piece, on the skill of the other suites (16 languages, a fake bus) ------

def test_the_line_names_each_language_with_its_count_and_those_without() -> None:
    assert registered_line({"fr-FR": 69, "hi-IN": 0, "en-US": 69, "de-DE": 35, "ta-IN": 0}, 69) == (
        "sonos: sentences registered for de-DE (35 of 69 intents), en-US (69 of 69), fr-FR (69 of 69); "
        "none for hi-IN, ta-IN")
    assert registered_line({"en-US": 69}, 69) == "sonos: sentences registered for en-US (69 of 69 intents)"
    assert registered_line({"hi-IN": 0}, 69) == (
        "sonos: sentences registered for no language of this hub; none for hi-IN")


def test_a_language_has_an_intent_when_its_file_holds_a_sentence(house) -> None:
    """German has the sentences of 0.1.0 only, and a language without a locale has none. The
    languages are given here: those of the session's skill depend on what ran before."""
    with house.skill._only(["de-DE", "en-US", "fr-FR", "hi-IN"]):
        assert house.skill._langs_with("intent", "sonos.pause.music.intent") == ["de-DE", "en-US", "fr-FR"]
        assert house.skill._langs_with("intent", "sonos.sleep.set.intent") == ["en-US", "fr-FR"]
        assert house.skill._langs_with("entity", "service") == ["de-DE", "en-US", "fr-FR"]
        assert house.skill._langs_with("intent", "sonos.no.such.intent") == []


def test_the_shorter_list_is_seen_by_the_registering_thread_only(house) -> None:
    every = sorted(house.skill.native_langs)
    elsewhere: list[list[str]] = []
    with house.skill._only(["fr-FR"]):
        assert house.skill.native_langs == ["fr-FR"]
        other = threading.Thread(target=lambda: elsewhere.append(sorted(house.skill.native_langs)))
        other.start()
        other.join()
    assert elsewhere == [every]
    assert sorted(house.skill.native_langs) == every


def test_without_the_cores_reader_nothing_is_left_out(house, monkeypatch) -> None:
    """Another version of the core may keep its reader elsewhere: the skill then registers every
    file for every language, as the core does by itself, rather than fail to load."""
    assert house.skill._langs_with("intent", "sonos.pause.music.intent")
    monkeypatch.setattr(thalovant_skill_sonos, "_core", SimpleNamespace())
    assert house.skill._langs_with("intent", "sonos.pause.music.intent") is None
