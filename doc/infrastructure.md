# Infrastructure and Docker

[Documentation index](README.md)

## Deployment layout

```mermaid
flowchart LR
    Browser -->|HTTP :4000| Web["Flask / Gunicorn container"]
    Web -->|"/data"| Volume["Named volume: quickbench-data<br/>SQLite"]
    Web -->|Docker socket| Daemon["Host Docker daemon"]
    Daemon --> Images["Compiler images<br/>GCC / Clang"]
    Daemon --> Runner["Temporary benchmark containers"]
    Images -.-> Runner
```

- Compose builds the application image and runs Gunicorn with one worker and
  four threads. The image uses Python 3.13 and uv.
- The named volume stores the SQLite database and persists across ordinary
  `docker compose down` and restarts.
- Compiler images and temporary benchmark containers belong to the host Docker
  daemon, not the application container. Building the web image does not build
  compiler images.
- CI builds the application, GCC, and Clang images separately.

## Compose

From Linux or WSL, with Docker running:

```sh
uv sync --dev
docker compose up --build -d
docker compose ps
docker compose logs -f quickbench
```

Open <http://127.0.0.1:4000> and check <http://127.0.0.1:4000/health>.
Health reports whether Docker is available as well as application status.
To stop the service while retaining its database:

```sh
docker compose down
```

Set `QB_PORT` before starting Compose to change the published host port.
Compose publishes on all host interfaces by default; restrict network access
appropriately.

## Docker without Compose

On Linux/WSL, build and run the same application image directly:

```sh
uv sync --dev
docker build -t quickbench-app .
docker run -d --name quickbench -p 127.0.0.1:4000:4000 \
  -e QB_DATA_DIR=/data -e QB_DOCKER_SOCKET=unix:///var/run/docker.sock \
  -v quickbench-data:/data -v /var/run/docker.sock:/var/run/docker.sock \
  quickbench-app
docker logs -f quickbench
```

This binds the port to localhost. Stop and remove the container with
`docker stop quickbench` and `docker rm quickbench`; the named volume remains.
This volume is separate from Compose's project-prefixed volume. Use
`-e QB_ADMIN_TOKEN` and other environment options when needed.

## Compiler images

The catalogue is [`compilers.toml`](../compilers.toml). The CLI uses the
Docker SDK environment configuration and builds tagged, labelled images on
the Docker daemon:

```sh
uv run quickbench images list
uv run quickbench images build gcc-14 clang-19
uv run quickbench images remove gcc-14
```

Run these commands from Linux/WSL against the same daemon used by the app.
Image builds require network access; some catalogue versions may not yet be
available upstream. After building images externally while the app is running,
restart the app so it rediscovers them:

```sh
docker compose restart quickbench
```

Alternatively, set `QB_ADMIN_TOKEN` before starting the app and use the
**Admin** page to build or remove images. The admin API requires the token in
the `X-Admin-Token` header; leaving the variable unset disables it.
For a standalone container use `docker restart quickbench`; for a local Flask
process, stop and start it again.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `QB_PORT` | `4000` | Compose host port |
| `QB_DATA_DIR` | `data` under the project root | Local database directory; Compose sets `/data` |
| `QB_DOCKER_SOCKET` | Docker SDK environment default | App Docker endpoint; Compose sets the Unix socket |
| `QB_COMPILER_CATALOG` | `compilers.toml` in the project root | App and CLI catalogue path |
| `QB_CODE_LIMIT` | `20000` | Maximum source size in bytes |
| `QB_TIMEOUT` | `30` | Per compile/run command timeout in seconds |
| `QB_MAX_CONCURRENT` | `1` | Maximum concurrent jobs per app process |
| `QB_RATE_LIMIT` | `10` | Submissions per client IP per window |
| `QB_RATE_WINDOW` | `60` | Rate-limit window in seconds |
| `QB_ADMIN_TOKEN` | unset | Enables protected image administration |
| `QB_SECRET_KEY` | `local-development-only` | Flask secret key |

Compose passes the limits and admin token listed in `compose.yaml` and sets
its own data directory and socket. Other application variables, including
`QB_COMPILER_CATALOG` and `QB_SECRET_KEY`, require a Compose override to reach
the container. The image CLI uses Docker SDK environment settings rather than
`QB_DOCKER_SOCKET`.

## Safety and data

- Mounting the Docker socket effectively grants the app host-root privileges.
  Run only on a trusted host and network; do not expose the socket.
- Benchmark containers have no network, a read-only root filesystem, a
  writable `/tmp`, resource limits, and a non-root user. Capabilities are
  dropped except `PERFMON`, used for optional profiling. These safeguards do
  not make the Docker socket safe to expose.
- Share links reveal submitted source and full results to anyone with the
  link. Use a trusted authenticating reverse proxy before sharing outside a
  private network.
- Rate limiting uses the direct client IP, not forwarded headers; configure
  proxy trust and authentication at the edge.
- SQLite stores submitted source, results, jobs, and rate-limit data. Back up
  the database consistently, including its WAL state, and protect the backup.
