"""Shared fixtures: private OVOS paths for the whole run, and one live skill on a fake bus."""
from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from thalovant_skillkit.testing_ovos import isolated_xdg


def pytest_configure(config: pytest.Config) -> None:
    """Give the run its own XDG paths before any OVOS module is imported.

    The cache of downloaded models stays where it is: the sentence encoder of `test_parsing.py`
    is fetched once per machine, not once per run.
    """
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    os.environ.setdefault("HF_HOME", str(cache / "huggingface"))
    environment = isolated_xdg()
    environment.__enter__()
    config.add_cleanup(lambda: environment.__exit__(None, None, None))


@pytest.fixture(scope="session")
def _live() -> Iterator[object]:
    """One skill for the session: building it registers 35 intent files in 16 languages."""
    from house import House

    with House.open() as house:
        yield house


@pytest.fixture
def house(_live: object) -> Iterator[object]:
    """The live skill with a fresh fake router and nothing recorded yet."""
    _live.reset()
    yield _live
    _live.reset()
