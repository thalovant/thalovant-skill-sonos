# Keeping CI useful and affordable

This skill's checks run in the workflow every Thalovant skill shares, called from `.github/workflows/ci.yml`. How it works and how to change it: <https://github.com/thalovant/.github/blob/main/docs/ci.md>.

- A new run cancels the older run for the same pull request or branch. Release jobs are separate.
- A push that lands a pull request whose run already passed on exactly the same files skips its checks.
- Pip and uv downloads are cached by OS, architecture, Python, dependency files and workflow configuration. Every run still installs dependencies; no virtual environment or test result is cached.
- Prose-only edits (README.md, REFERENCE.md, CHANGELOG.md, docs/*.md) skip installs and tests inside the jobs, so every check still reports a result. The package is still built, since the README ships in it.
- Every job has a time limit.

To request all checks, use the workflow's manual trigger, or include a code, test, resource or workflow change.
