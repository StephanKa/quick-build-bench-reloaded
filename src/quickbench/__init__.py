from __future__ import annotations

import logging
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from docker.client import DockerClient
from docker.errors import DockerException
from flask import Flask

from quickbench.admin.routes import admin_bp
from quickbench.build.routes import build_bp
from quickbench.config import Settings
from quickbench.db import init_db
from quickbench.docker_service.images import ImageService
from quickbench.jobs import JobManager
from quickbench.quick.routes import quick_bp

logger = logging.getLogger(__name__)


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, template_folder="templates", static_folder="static")
    settings = Settings.from_env()
    app.config.from_mapping(
        SECRET_KEY=settings.secret_key,
        DATA_DIR=str(settings.data_dir),
        DATABASE=str(settings.data_dir / "quickbench.sqlite3"),
        CODE_LIMIT=settings.code_limit,
        RUN_TIMEOUT=settings.run_timeout,
        MAX_CONCURRENT=settings.max_concurrent,
        RATE_LIMIT=settings.rate_limit,
        RATE_WINDOW=settings.rate_window,
        ADMIN_TOKEN=settings.admin_token,
        COMPILER_CATALOG=str(settings.compiler_catalog),
        DOCKER_SOCKET=settings.docker_socket,
    )
    if test_config:
        app.config.update(test_config)

    Path(app.config["DATA_DIR"]).mkdir(parents=True, exist_ok=True)
    init_db(app.config["DATABASE"])

    executor = ThreadPoolExecutor(
        max_workers=max(1, int(app.config["MAX_CONCURRENT"])),
        thread_name_prefix="quickbench",
    )
    app.extensions["quickbench.executor"] = executor
    app.extensions["quickbench.jobs"] = JobManager(executor, app.config["DATABASE"])

    docker_client: DockerClient | None = None
    docker_error: str | None = None
    if os.name == "nt":
        docker_error = "Run the Docker integration from Linux or WSL"
        logger.info(docker_error)
    else:
        try:
            docker_client = DockerClient(base_url=settings.docker_socket) if settings.docker_socket else DockerClient.from_env()
            docker_client.ping()
        except DockerException as exc:
            docker_client = None
            docker_error = "Docker daemon unavailable"
            logger.warning("%s; benchmark execution is disabled: %s", docker_error, exc)
    app.extensions["quickbench.docker"] = docker_client
    app.extensions["quickbench.images"] = ImageService(docker_client, Path(app.config["COMPILER_CATALOG"]))
    if docker_client is not None:
        try:
            app.extensions["quickbench.images"].discover()
        except DockerException:
            logger.exception("Could not discover local compiler images")

    app.register_blueprint(quick_bp)
    app.register_blueprint(build_bp)
    app.register_blueprint(admin_bp)

    @app.get("/api/env")
    def environment() -> dict[str, Any]:
        images = app.extensions["quickbench.images"].available()
        return {
            "docker_available": docker_client is not None,
            "docker_error": docker_error,
            "compilers": images,
            "cxx_standards": [
                "c++14",
                "c++17",
                "c++20",
                "c++23",
                "c++26",
            ],
            "optimizations": ["0", "1", "2", "3", "S", "G", "F"],
        }

    @app.get("/health")
    def health() -> dict[str, bool | str]:
        return {"status": "ok", "docker_available": docker_client is not None}

    return app
