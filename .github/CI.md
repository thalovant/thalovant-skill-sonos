# What CI runs

| Workflow | When | What it does |
| --- | --- | --- |
| `test.yml` | pull request, push to `main`, by hand | Lint (syntax and undefined names), then the whole suite on Python 3.11, 3.12 and 3.14, in one pytest process. `test/test_pipeline.py` and `test/test_parsing.py` start a real OVOS core with the intent stages of a Thalovant hub; the second downloads the hubs' sentence encoder (7 MB, Hugging Face) and skips the prototype-stage tests when it cannot. |
| `intents.yml` | pull request, push to `main` | `thalovant-skillkit check`: the locale contract, then every published sentence against the other skills of the fleet. A sentence another skill already publishes fails the job. |
| `artifacts.yml` | pull request, push to `main` | Builds the wheel and the source archive and checks that both carry the locale tree and `handed_back/`. |
| `release.yml` | a `v*` tag, or by hand for an existing tag | Builds, tests the installed wheel, publishes to PyPI and to the Thalovant marketplace. Never on a pull request or a branch push. |

- `test.yml` gives a test 900 s and a job 45 minutes. The suite takes about nine minutes on a
  laptop; its longest test sends 5,002 French sentences through a real core (185 s there).
- A new run cancels an older run of the same pull request or branch. A release is never cancelled.
- In `release.yml` the three publications (PyPI, the GitHub release, the marketplace) each wait for
  the build and nothing else: one that fails does not stop or fail the two others. The run as a
  whole is then shown as failed.
- Pip and uv downloads are cached; dependencies are still resolved and installed on every run.
- A change that touches only `README.md`, `REFERENCE.md`, `CHANGELOG.md` or `docs/*.md` skips the
  install and the tests inside `test.yml` and `intents.yml` (`.github/scripts/ci_scope.py`), so the
  check names still report. The package job runs for every change: the README is package metadata.
- The classifier warnings of `intents.yml` ("reads as another skill's") do not fail the job. They
  are expected for a skill the fleet's classifier was not trained with yet; see `AUDIT.md`.
