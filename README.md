# Quick Bench Reloaded

[![CI and quality gate](https://github.com/StephanKa/quick-build-bench-reloaded/actions/workflows/ci.yml/badge.svg)](https://github.com/StephanKa/quick-build-bench-reloaded/actions/workflows/ci.yml)

A single-repository, Flask-based C++ benchmark suite with Quick Bench and Build
Bench modes. Python dependencies are managed by [uv](https://docs.astral.sh/uv/);
there is no npm or Node build step. The UI uses server-rendered templates,
vendored CodeMirror 5 for C++ editing, and local JavaScript/CSS.

See the [documentation index](doc/README.md) for setup, architecture,
infrastructure, and testing guides.

## Features

- Compare C++ benchmarks with Quick Bench or compare compile-time metrics with
  Build Bench.
- Discover and manage compiler images; view build logs while images are being
  built.
- Repeat runs to compare medians and spread. Build Bench also reports
  preprocessing time and object-file size, with per-section and contained
  function/data-object breakdowns for object files and executables.
- Browse cached run history and compare results, with charts normalized to each
  run's fastest user benchmark.
- Inspect compiler-generated assembly and optionally request best-effort Linux
  `perf` annotations.
- Export results as JSON or share them with an unlisted link.
- Use light or dark themes, benchmark progress indicators, and C++ syntax
  highlighting for language, standard-library, and Google Benchmark symbols.

Quick Bench charts exclude the internal `QuickBenchNoop` harness benchmark;
raw JSON exports retain harness measurements for diagnostics.

## Run locally (Linux or WSL)

Docker must be installed and running in the **Linux/WSL environment**. The app
executes user-provided C++ in short-lived, resource-limited containers; the
benchmark images are separate from the Flask app image.

```sh
uv sync --dev
uv run quickbench images list
uv run quickbench images build gcc-14 clang-19
uv run flask --app quickbench:create_app run --host 127.0.0.1 --port 4000
```

The project defaults to Python 3.15 via `.python-version`. Python 3.12 remains
the minimum supported version and is tested in CI.

Open <http://127.0.0.1:4000>. To enable protected image administration, set
`QB_ADMIN_TOKEN` before starting the app. Do not expose the Docker socket or
admin endpoint to untrusted users.

## Run with Compose

Run these commands from WSL/Linux (not Windows PowerShell):

```sh
uv sync --dev
export QB_ADMIN_TOKEN='choose-a-long-random-value'
docker compose up --build
```

Compose mounts the Linux Docker socket into the web container. This effectively
grants host-root privileges to the app process. Keep it on a trusted local
network and leave `QB_ADMIN_TOKEN` unset unless image administration is needed.
Unlisted run links reveal the submitted source and results to anyone who can
reach the instance and has the link. Add authentication at a trusted reverse
proxy before sharing runs beyond a private network.
History endpoints omit source code, compiler logs, assembly, and the share
token; full results and JSON export are available only through the unlisted
token URL.

## Compiler images

The compiler catalogue is in `compilers.toml`. Build images individually:

```sh
uv run quickbench images build gcc-14
uv run quickbench images build clang-19
uv run quickbench images list
```

GCC images use upstream `gcc` toolchain images; Clang images use apt.llvm.org.
Both install Google Benchmark and run containers with no network, a read-only
root filesystem, CPU/memory/PID limits, and dropped Linux capabilities. Image
builds require network access. The newest catalogued GCC/Clang releases may not
be published for every base distribution yet; check build output and adjust
`compilers.toml` as needed.

## Configuration

| Variable | Default | Description |
|---|---:|---|
| `QB_PORT` | `4000` | Published Compose port |
| `QB_DATA_DIR` | `./data` | SQLite database directory |
| `QB_DOCKER_SOCKET` | Docker SDK default | Docker endpoint |
| `QB_CODE_LIMIT` | `20000` | Maximum source bytes |
| `QB_TIMEOUT` | `30` | Per compile/run command timeout in seconds |
| `QB_MAX_CONCURRENT` | `1` | Maximum benchmark jobs at once |
| `QB_RATE_LIMIT` | `10` | Benchmark and image-build submissions allowed per client IP |
| `QB_RATE_WINDOW` | `60` | Rate-limit window in seconds |
| `QB_ADMIN_TOKEN` | unset | Required to enable image build/remove APIs |

## Tests and checks

```sh
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run black --check .
uv run mypy
uv run pylint src/quickbench tests scripts
uv run python scripts/vendor.py
node --test tests/test_quick_ui.js tests/test_commit_msg_hook.js
```

The JavaScript tests use Node's built-in test runner; no npm dependencies or
frontend build step are required.

Run sample counts are configurable from 1 to 10 (default 3). Build Bench reports
the median compile time, individual sample times, median preprocessing time,
object-file size, peak compiler RSS, link time, and linked executable size.
Quick Bench records compiler version, image identifier, and normalized options
for reproducibility. It shows sample distributions, supports filtering/sorting
benchmarks, and compares selected saved runs against the latest run using
absolute CPU times and percentage changes.
Quick Bench can show up to 100 KB of compiler-generated
assembly; its Assembly tab compares benchmark functions side by side and links
assembly lines to source lines. If perf sampling is unavailable, the normal
benchmark result and compiler assembly remain available.

Job status and progress are stored in SQLite so all web workers can poll them.
Jobs left queued or running for over an hour are marked failed; queued work is
not automatically resumed. Rate limiting uses the request's direct client IP,
not forwarded headers, so configure proxy trust/authentication at the edge.

The unit/API tests do not require Docker. End-to-end benchmark tests require a
Linux/WSL Docker daemon and a built compiler image.
