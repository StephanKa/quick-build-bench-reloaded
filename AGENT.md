# Agent guide

Quick Bench Reloaded is a Flask application for running C++ runtime and
compile-time benchmarks in Docker containers. Python code lives in
`src/quickbench`; server-rendered pages and browser code are in
`src/quickbench/templates` and `src/quickbench/static`.

## Development

- Python 3.15 is the project default; Python 3.12 is the minimum supported
  version and is tested in CI. The Python tooling targets 3.12 to preserve
  compatibility with that minimum. Use `uv sync --dev` to install the project
  and development dependencies; keep `uv.lock` in sync with `pyproject.toml`.
- Python tests use pytest. Run `uv run pytest`; run the relevant Ruff,
  formatting, mypy, and pylint checks for Python changes.
- JavaScript has no build step or regular npm dependencies. Run its unit tests
  with Node's built-in runner. The browser smoke test additionally needs
  Playwright and Chromium; CI installs them separately.
- Docker integration tests are opt-in locally via `QB_INTEGRATION_COMPILER`
  and require a Linux/WSL Docker daemon plus the selected built image.
- Update the relevant setup, architecture, testing, or infrastructure
  documentation when behavior or developer workflows change.

## Important constraints

- Keep changes focused and preserve existing route, database, and result
  formats unless the task calls for changing them.
- Update the `Unreleased` section of `CHANGELOG.md` for notable user-visible
  changes; routine internal changes do not need a changelog entry.
- The runner executes submitted C++ inside constrained containers. Preserve
  network isolation, read-only root filesystems, non-root execution, resource
  limits, and capability restrictions when changing Docker behavior.
- Do not commit local databases, benchmark results, coverage output, secrets,
  or dependency-install folders such as `node_modules`.

See [Contributing](Contribution.md), [Testing](doc/testing.md), and
[Infrastructure and Docker](doc/infrastructure.md) for detailed workflows.
