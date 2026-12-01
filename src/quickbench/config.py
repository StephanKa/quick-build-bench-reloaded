from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    compiler_catalog: Path
    docker_socket: str | None
    code_limit: int
    run_timeout: int
    max_concurrent: int
    rate_limit: int
    rate_window: int
    admin_token: str | None
    secret_key: str

    @classmethod
    def from_env(cls) -> Settings:
        socket = os.environ.get("QB_DOCKER_SOCKET")
        return cls(
            data_dir=Path(os.environ.get("QB_DATA_DIR", PROJECT_ROOT / "data")),
            compiler_catalog=Path(os.environ.get("QB_COMPILER_CATALOG", PROJECT_ROOT / "compilers.toml")),
            docker_socket=socket,
            code_limit=max(1, int(os.environ.get("QB_CODE_LIMIT", "20000"))),
            run_timeout=max(1, int(os.environ.get("QB_TIMEOUT", "30"))),
            max_concurrent=max(1, int(os.environ.get("QB_MAX_CONCURRENT", "1"))),
            rate_limit=max(1, int(os.environ.get("QB_RATE_LIMIT", "10"))),
            rate_window=max(1, int(os.environ.get("QB_RATE_WINDOW", "60"))),
            admin_token=os.environ.get("QB_ADMIN_TOKEN") or None,
            secret_key=os.environ.get("QB_SECRET_KEY", "local-development-only"),
        )
