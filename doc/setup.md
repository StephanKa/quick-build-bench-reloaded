# Setup

[Documentation index](README.md)

## Tools

- Python 3.15 is the default; Python 3.12 is the minimum supported version.
  CI tests Python 3.12–3.15.
- [uv](https://docs.astral.sh/uv/getting-started/installation/) for dependency
  management and commands.
- Docker Engine and the Docker Compose plugin, running in Linux or WSL, for
  compiler images and benchmarks.
- Git for cloning and release-related tests.
- Node.js with the built-in `node:test` runner for JavaScript tests; no npm
  packages or frontend build are needed.
- A browser for the UI.

Python unit and API tests do not require Docker. The application can start
without Docker, but cannot execute benchmarks. On Windows, use Linux or WSL
for Docker integration; native Windows image commands are intentionally disabled.

## Install dependencies

From a Linux/WSL shell in the repository root:

```sh
uv sync --dev
```

uv creates `.venv` and resolves the dependencies from `pyproject.toml`.
To select an installed Python explicitly, use `uv sync --python 3.15 --dev`.
Use `uv run` to execute commands in the project environment; activation is not
required.

The application Dockerfile copies `uv.lock` and uses `uv sync --frozen`, so
run `uv sync --dev` before building the image if the lockfile is absent.

## Run locally

Start Docker in Linux/WSL, then build at least one compiler image:

```sh
uv run quickbench images list
uv run quickbench images build gcc-14 clang-19
uv run flask --app quickbench:create_app run --host 127.0.0.1 --port 4000
```

Open <http://127.0.0.1:4000>. Compiler image builds download dependencies and
can take time. For Compose and image administration, see
[Infrastructure and Docker](infrastructure.md).
