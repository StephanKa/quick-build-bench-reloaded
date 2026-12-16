# Agent guide

Quick Bench Reloaded is a Flask application with server-rendered Jinja pages,
browser JavaScript, and a Docker-isolated C++ benchmark runner. Python lives in
`src/quickbench`; templates and browser assets live under `src/quickbench`.

## Development

- Python 3.12 is the minimum supported version; Python 3.15 is the default.
  Use `uv sync --dev`, `uv run ...`, and keep `uv.lock` synchronized with
  `pyproject.toml`.
- Python checks: `uv run pytest`, `uv run ruff check .`,
  `uv run ruff format --check .`, `uv run black --check .`,
  `uv run mypy`, and `uv run pylint src/quickbench tests scripts`.
- JavaScript has no build step or regular npm dependencies. Run
  `node --test tests/test_quick_ui.js tests/test_commit_msg_hook.js`.
  Browser smoke tests use Playwright and Chromium through
  `node scripts/generate_screenshots.js <output-directory>`.
- Docker integration tests are opt-in via `QB_INTEGRATION_COMPILER` and need
  Linux/WSL, Docker, and the selected built compiler image.
- Update relevant documentation and `CHANGELOG.md`'s Unreleased section for
  notable user-visible changes.

## Task routing

| Work | Start here |
|---|---|
| Clarify and plan a feature | Product Owner agent; `feature-plan` skill |
| Implement Flask, SQLite, or background-job behavior | Coder; Python Specialist |
| Change Python tooling, dependencies, CI, or developer workflows | Toolsmith |
| Implement browser behavior | Coder; JavaScript Specialist for browser JS or tests |
| Change templates or styles | Coder; Accessibility & UI Reviewer |
| Change a Flask route end-to-end | `flask-route-change` skill |
| Fix a regression | `bug-fix-regression` skill |
| Test ownership and test failures | Tester |
| Run checks | Verify |
| Security-sensitive change | Security Review |
| Docker/compiler runner work | Docker Specialist |
| Review code or docs | Reviewer; Docs Writer or doc-review skill |
| Assess release readiness | `release-readiness` skill |

Skills are procedures. Agent adapters in `.github/agents/` refer to detailed
role prompts in `.ai/agents/`, except the standalone Docker Specialist. Read
relevant [instructions](.github/instructions/) before making changes.

## Important constraints

- Keep changes focused. Preserve route/API payloads, SQLite schema and WAL
  behavior, result formats, and established UI contracts unless explicitly
  authorized to change them.
- Do not add a frontend framework, build step, or dependency without a
  concrete approved requirement. CodeMirror is vendored; do not edit it unless
  explicitly requested.
- The runner executes untrusted submitted C++ in constrained containers.
  Preserve network isolation, read-only root filesystems, non-root execution,
  resource limits, and capability restrictions.
- The commit hook accepts `(feat)`, `(doc)`, `(bugfix)`, or `(CI)` followed by
  a description. This is not Conventional Commits.
- Do not commit local databases, benchmark results, coverage output, secrets,
  or dependency-install folders such as `node_modules`.

See [Contributing](Contribution.md), [Testing](doc/testing.md), and
[Infrastructure and Docker](doc/infrastructure.md).
