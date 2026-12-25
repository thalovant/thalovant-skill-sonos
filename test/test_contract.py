"""The locale tree, entry point and package data, checked the way every Thalovant skill checks
them (`thalovant-skillkit check`), plus what this repository promises about itself."""
from __future__ import annotations

import ast
import json
import tomllib
from pathlib import Path

import pytest
from thalovant_skillkit.checks import check_all

import thalovant_skill_sonos
from thalovant_skill_sonos import INTENTS

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "thalovant_skill_sonos"


def test_the_skill_keeps_its_contracts() -> None:
    problems = check_all(ROOT)
    assert not problems, "\n".join(problems)


def test_the_identity_is_the_one_the_hub_expects() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["name"] == "thalovant-skill-sonos"
    assert project["license"] == "BSD-3-Clause"
    assert project["authors"] == [{"name": "Thalovant", "email": "support@thalovant.com"}]
    assert project["entry-points"]["opm.skill"] == {
        "thalovant-skill-sonos.thalovant": "thalovant_skill_sonos:SonosSkill"}
    assert thalovant_skill_sonos.__version__ == "0.3.0"
    assert json.loads((ROOT / "skill.json").read_text())["skill_id"] == "thalovant-skill-sonos.thalovant"
    assert (ROOT / "skill.json").read_text() == (PACKAGE / "skill.json").read_text()


def _needs_and_conditions(workflow: str) -> tuple[dict[str, str], set[str]]:
    """What each job of a workflow waits for (`needs:`), and the jobs that carry a condition of
    their own (`if:`), whichever of the two keys is written first."""
    needs: dict[str, str] = {}
    conditions: set[str] = set()
    job, in_jobs = "", False
    for line in workflow.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line.startswith(" "):
            in_jobs = line.strip() == "jobs:"
        elif in_jobs and line.startswith("  ") and not line.startswith("   ") and line.rstrip().endswith(":"):
            job = line.strip().rstrip(":")
        elif in_jobs and job and line.startswith("    needs:"):
            needs[job] = line.split(":", 1)[1].strip()
        elif in_jobs and job and line.startswith("    if:"):
            conditions.add(job)
    return needs, conditions


def test_a_failed_pypi_job_does_not_stop_the_other_publications() -> None:
    """In the release workflow the marketplace and the GitHub release wait for the build only,
    and no publication carries a condition of its own.

    A job that `needs` another is skipped when that one fails. PyPI is one of three places the
    wheel goes; the hubs install from the marketplace.
    """
    needs, conditions = _needs_and_conditions(
        (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8"))
    assert needs == {"pypi": "build", "github-release": "build", "marketplace": "build"}
    assert conditions == set()


@pytest.mark.parametrize("keys", [("    if: false", "    needs: build"), ("    needs: build", "    if: false")])
def test_a_publication_that_is_switched_off_is_seen_whatever_the_order_of_its_keys(keys) -> None:
    """Found by CodeRabbit on pull request 2: with `if:` written before `needs:`, the mark of
    the condition was overwritten by the dependency, and a publication switched off passed."""
    workflow = "\n".join(("jobs:", "  build:", "    runs-on: ubuntu-latest", "  marketplace:", *keys,
                          "    runs-on: ubuntu-latest"))
    assert _needs_and_conditions(workflow) == ({"marketplace": "build"}, {"marketplace"})


def test_the_only_runtime_dependency_is_the_kit() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert [need.split(">")[0] for need in project["dependencies"]] == ["thalovant-skillkit"]


def test_no_module_reaches_a_speaker_or_a_network() -> None:
    """No Sonos library, no socket, no HTTP client: the hub never talks to a home network."""
    refused = {"soco", "socket", "requests", "urllib", "http", "httpx", "aiohttp", "websocket",
               "websockets", "ssl", "subprocess"}
    for path in PACKAGE.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                assert node.level == 0, f"{path.name}: relative import"
                names = [node.module or ""]
            for name in names:
                assert name.split(".")[0] not in refused, f"{path.name} imports {name}"


def test_no_household_setting_is_declared() -> None:
    """A hub serves many households: a skill setting would be one value for all of them."""
    assert not list(ROOT.rglob("settingsmeta.*"))
    source = (PACKAGE / "__init__.py").read_text(encoding="utf-8")
    assert "self.settings" not in source


def test_every_intent_file_exists_in_every_locale_and_nothing_else_does() -> None:
    locales = json.loads((PACKAGE / "locale" / "supported.json").read_text())["locales"]
    assert len(locales) == 16
    for locale in locales:
        found = {path.name for path in (PACKAGE / "locale" / locale / "intents").glob("*.intent")}
        assert found == set(INTENTS), locale


def test_every_public_function_has_a_docstring_and_types() -> None:
    for path in PACKAGE.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                assert ast.get_docstring(node), f"{path.name}:{node.lineno} {node.name}"
            if isinstance(node, ast.FunctionDef) and node.name != "<lambda>":
                assert node.returns is not None, f"{path.name}:{node.lineno} {node.name}"
