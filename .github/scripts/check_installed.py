"""Run the behavior tests against the built wheel, installed in a clean environment outside the checkout.

The source and locale contracts are checked against both archives by `thalovant-skillkit
check-artifacts`; this proves the installed files are enough for the skill to load and answer.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
wheel = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory(prefix="sonos-wheel-") as directory:
    work = Path(directory)
    env = work / "venv"
    subprocess.run([sys.executable, "-m", "venv", str(env)], check=True)
    python = env / "bin/python"
    subprocess.run([str(python), "-m", "pip", "install", "--pre", f"{wheel}[test]", "pytest-timeout"],
                   check=True, cwd=work)
    subprocess.run([
        str(python), "-c",
        "import thalovant_skill_sonos as skill; "
        "from importlib.metadata import distribution; "
        "d = distribution('thalovant-skill-sonos'); "
        "assert d.metadata['Requires-Python'] == '>=3.11'; "
        "assert any(e.load() is skill.SonosSkill for e in d.entry_points if e.group == 'opm.skill'); "
        "assert 'site-packages' in skill.__file__, skill.__file__",
    ], check=True, cwd=work)
    tests = work / "test"
    tests.mkdir()
    for name in ("conftest.py", "house.py", "parsing.py", "test_connector.py", "test_gate.py",
                 "test_verbs.py", "test_households.py", "test_lines.py", "test_slots.py",
                 "test_pipeline.py"):
        shutil.copy2(root / "test" / name, tests / name)
    subprocess.run([str(python), "-m", "pytest", "-q", "--timeout=120", str(tests)], check=True, cwd=work)
