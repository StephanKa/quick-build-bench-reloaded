# Testing

[Documentation index](README.md)

## Automated tests

Install development dependencies first:

```sh
uv sync --dev
uv run pytest
node --test tests/test_quick_ui.js tests/test_commit_msg_hook.js
```

- Python tests cover the Flask API, database, services, Docker runner, and
  release checker. Docker interactions are mocked; a daemon is not required.
- JavaScript tests use Node's built-in runner and need no npm dependencies.
  The commit-hook test also uses Git.
- Run a focused Python test with, for example,
  `uv run pytest tests/test_runner.py`; append `-k expression` to select cases.

## Lint and type checks

These are the Python checks run by CI:

```sh
uv run ruff check .
uv run ruff format --check .
uv run black --check .
uv run mypy
uv run pylint src/quickbench tests scripts
```

CI runs the Python checks on Python 3.12 and 3.13 and separately builds the
application and compiler images. The Node tests above are local checks, not
steps in the current CI workflow.

## Manual end-to-end smoke test

This is not part of the automated test suite. Use Linux/WSL with a running
Docker daemon:

1. Follow [local setup](setup.md#run-locally) or
   [Compose setup](infrastructure.md#compose), and build at least one
   compiler image on the app's daemon.
2. Open `/health` and confirm `docker_available` is `true`.
3. Open `/`, select an available compiler, and run the default Quick Bench
   example. Confirm a result and history entry appear.
4. Open `/build`, select an available compiler, and run the default Build
   Bench example. Confirm compile-time results appear.
5. Optionally open a share link and download JSON; treat both as sensitive
   because they contain source and results.

If an image was built after app startup, restart the app to rediscover it.
Image build output and app logs are the first places to check on failure.
