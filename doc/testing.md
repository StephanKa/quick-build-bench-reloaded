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
- Docker integration tests are skipped unless `QB_INTEGRATION_COMPILER` names
  an available image. They run real Quick Bench and Build Bench examples and
  verify containers are cleaned up:

  ```sh
  uv run quickbench images build gcc-14
  QB_INTEGRATION_COMPILER=gcc-14 uv run pytest tests/test_docker_integration.py
  ```

- The Playwright browser smoke test is separate because it needs Chromium and
  the optional `playwright` npm package. It runs against a local Flask server
  and stubs benchmark API responses:

  ```sh
  npm install --no-save --no-package-lock playwright
  npx playwright install chromium
  uv run flask --app quickbench:create_app run --host 127.0.0.1 --port 4000
  node --test tests/test_browser_smoke.js
  ```
- Run a focused Python test with, for example,
  `uv run pytest tests/test_runner.py`; append `-k expression` to select cases.

## Presentation screenshots

After installing the Python dependencies, Playwright, and Chromium above, run:

```sh
node scripts/generate_screenshots.js
```

This starts a temporary Flask server on a free loopback port with a separate
temporary database, runs the browser tests, and writes four screenshots to
`doc/images`. It stops the server and removes its temporary database afterward.
An optional argument selects another output directory. The screenshots cover
Quick Bench statistics, Build Bench metrics, assembly/source highlighting, and
perf instruction percentages. API responses are simulated, so Docker and
compiler images are not required.

To capture against an existing server instead, set `QB_BASE_URL` to its URL and
`QB_PRESENTATION_SCREENSHOTS` to the desired directory, then run
`node --test tests/test_browser_smoke.js`. With no screenshot variable, the
browser tests do not write images.

See the [presentation](presentation.md) for the generated examples.

On pushes and pull requests, CI's `browser-test` job runs the same generator
and uploads the PNGs as the `ui-screenshots` artifact, retained for 14 days.
Download it from the workflow run's **Artifacts** section. Uploads are also
attempted after failures so any completed screenshots remain available.
This captures the current UI for inspection; it does not compare images or
fail on visual differences.

## Lint and type checks

These are the Python checks run by CI:

```sh
uv run ruff check .
uv run ruff format --check .
uv run black --check .
uv run mypy
uv run pylint src/quickbench tests scripts
```

CI tests Python 3.12–3.15, with Python 3.15 as the default. It runs the Node
and Playwright browser tests, and separately builds the application and
compiler images.
GCC 14 and Clang 19 image jobs also execute the Docker integration tests against
their built images. The default Python version job reports line coverage and
uploads XML and HTML reports as the `python-coverage` artifact.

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
