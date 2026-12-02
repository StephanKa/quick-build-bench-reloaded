# Contributing

Contributions to Quick Bench Reloaded are welcome. For bugs or feature ideas,
open an issue first so the proposed change can be discussed before substantial
work begins.

## Development setup

The application requires Python 3.12 or newer. Install
[uv](https://docs.astral.sh/uv/) and, for Docker-related development, a running
Docker daemon in Linux or WSL. From the repository root, install the development
dependencies:

```sh
uv sync --dev
```

Enable the repository's commit message hook:

```sh
git config --local core.hooksPath .githooks
```

The hook checks the first line of every commit message. Start it with one of
`(feat)`, `(doc)`, `(bugfix)`, or `(CI)`, followed by a space and a non-empty
description, for example `(feat) add a benchmark`. Additional message lines
are allowed. This also applies to merge, revert, and other generated commits;
edit their messages to match. Hooks must be enabled in each clone and can be
bypassed with Git's `--no-verify` option; they do not enforce server-side policy.

The project has no npm dependencies or frontend build step. Node.js is needed
only to run the JavaScript UI test.

## Checks

Run the relevant checks before opening a pull request:

```sh
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run black --check .
uv run mypy
uv run pylint src/quickbench tests scripts
node --test tests/test_quick_ui.js
node --test tests/test_commit_msg_hook.js
```

The Python checks match the CI test job. The unit and API tests do not require
Docker; end-to-end benchmark tests need a Linux/WSL Docker daemon and a built
compiler image. See the project README for local run instructions and compiler
image setup.

## Making a change

- Keep changes focused and follow the existing patterns and formatting.
- Add or update tests for behavior that changes, and update user-facing
  documentation when needed.
- Avoid committing local data, generated files, credentials, or unrelated
  changes.
- Before submitting, review the diff and confirm the checks relevant to your
  change pass.

## Pull requests

Describe the problem and the change, note any user-visible effects, and list the
checks you ran. Include screenshots for meaningful UI changes when helpful.

The benchmark runner executes submitted C++ code in Docker containers. Changes
to the runner, compiler images, or Docker integration should preserve its
resource and isolation safeguards.
