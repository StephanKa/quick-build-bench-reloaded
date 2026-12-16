---
description: "Use for Python source, tests, and scripts."
applyTo: ["**/*.py"]
---

# Python

- Support Python 3.12 syntax and runtime; use the repository's configured typing and formatting conventions (Ruff/Black, 180 columns, typed definitions).
- Use `uv` for project commands and dependency changes; update `uv.lock` with `pyproject.toml`.
- Preserve Flask blueprint/service boundaries, SQLite transaction and WAL behavior, persistence/API shapes, and background-job semantics.
- Keep submitted-code execution within the Docker runner's existing isolation boundary.
- Add focused pytest coverage for behavior changes; do not weaken existing assertions.
- Relevant checks: pytest, Ruff check/format, Black, mypy, and pylint as documented in `AGENTS.md`.
