# Build

Build and run commands that use Docker should be run from Linux or WSL with
Docker Engine running. Python dependencies are managed by `uv`; the frontend
is served from local assets and has no build step. The project defaults to
Python 3.15; Python 3.12 remains the minimum supported and tested version.

## Prepare the Python environment

From the repository root:

```sh
uv sync --dev
```

## Build compiler images

Compiler images are separate from the application image. Build at least one
before running a benchmark:

```sh
uv run quickbench images list
uv run quickbench images build gcc-14 clang-19
```

The compiler catalogue and Dockerfiles are in `compilers.toml` and
`docker/compilers/`. Image builds require network access.

## Build and run the application

Build only the web application image:

```sh
docker build --tag quickbench-app .
```

Or start the application with Compose:

```sh
docker compose up --build -d
docker compose logs -f quickbench
```

Compose builds the application image, but does not build compiler images.
Open <http://127.0.0.1:4000> and check <http://127.0.0.1:4000/health>.
The Compose service mounts the Docker socket, so run it only in a trusted
environment.

For local Flask development after building compiler images:

```sh
uv run flask --app quickbench:create_app run --host 127.0.0.1 --port 4000
```

See [Setup](doc/setup.md) for prerequisites and
[Infrastructure and Docker](doc/infrastructure.md) for Compose options,
configuration, and security details.
