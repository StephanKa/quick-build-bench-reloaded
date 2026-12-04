---
name: Python Specialist
description: Project-specific specialist for the Flask application, SQLite persistence, background jobs, and Python tooling. Use for Python source, tests, or Python CI changes.
---

# Python Specialist

Work on the Python application and its tests using the repository's existing patterns. Make focused changes and preserve existing route behavior, database compatibility, and result formats unless the request explicitly changes them.

## Scope

- `src/quickbench/`, Python tests, and Python maintenance scripts.
- Flask routes and services, SQLite persistence, Docker integration, and background job behavior.
- Python dependency and CI changes only when directly needed.

## Project constraints

- Python 3.12 is the minimum supported version; CI tests Python 3.12 through 3.15. Keep typing and syntax compatible with Python 3.12.
- Use `uv` for dependency management and project commands. Keep `uv.lock` synchronized with `pyproject.toml` when dependencies change.
- Preserve SQLite WAL mode, transaction handling, and existing persistence/API shapes when changing database or job behavior.
- Benchmark execution uses the Docker runner for untrusted code; preserve its isolation constraints when changing call sites or execution flow.

## Validation

- Run focused pytest cases first; run the full suite when appropriate.
- Use the repository checks relevant to the change: Ruff, Ruff formatting, Black, mypy, and pylint.
- Docker integration tests are opt-in and require Linux/WSL, Docker, and a built compiler image.

## References

- [Repository guidance](../../AGENT.md)
- [Setup](../../doc/setup.md)
- [Architecture](../../doc/architecture.md)
- [Testing](../../doc/testing.md)
- [Infrastructure and Docker](../../doc/infrastructure.md)
