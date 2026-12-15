from __future__ import annotations

import logging
from typing import Any

from flask import Blueprint, Response, current_app, jsonify, render_template, request

from quickbench.db import get_run, save_run
from quickbench.docker_service.images import ImageService
from quickbench.docker_service.runner import DockerRunner
from quickbench.quick.service import run_id, validate_options
from quickbench.request_limits import rate_limited

logger = logging.getLogger(__name__)
build_bp = Blueprint("build", __name__)


@build_bp.before_request
def limit_build_submissions() -> Response | tuple[Response, int] | None:
    if request.method == "POST" and rate_limited():
        return jsonify(error="Submission rate limit exceeded; try again shortly"), 429
    return None


@build_bp.get("/build")
def index() -> str:
    return render_template("build.html")


def _run_build(
    database: str,
    client: Any,
    images: ImageService,
    timeout: int,
    compiler_names: list[str],
    code: str,
    options: dict[str, Any],
) -> dict[str, Any]:
    runner = DockerRunner(
        client,
        images,
        timeout,
    )
    results = [runner.run_build(name, code, options) for name in compiler_names]
    identifier = run_id("build", code, {"compilers": compiler_names, "_metrics_version": 2, **options})
    result = {"compilers": results, "sample_count": options["samples"]}
    save_run(
        database,
        identifier,
        "build",
        code,
        {"compilers": compiler_names, **options},
        result,
        "\n".join(item["stdout"] for item in results),
    )
    saved = get_run(database, identifier)
    return {"run_id": identifier, "share_token": saved["share_token"] if saved else None, **result}


@build_bp.post("/api/build")
def submit_build() -> Response | tuple[Response, int]:
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Request body must be a JSON object"), 400
    code = payload.get("code")
    compilers = payload.get("compilers")
    if not isinstance(code, str) or not code.strip():
        return jsonify(error="Code is required"), 400
    try:
        code_size = len(code.encode("utf-8"))
    except UnicodeEncodeError:
        return jsonify(error="Code must be valid UTF-8 text"), 400
    if code_size > current_app.config["CODE_LIMIT"]:
        return jsonify(error="Source exceeds the configured code limit"), 413
    if not isinstance(compilers, list) or not 1 <= len(compilers) <= 8:
        return jsonify(error="Select between one and eight compilers"), 400
    if any(not isinstance(name, str) for name in compilers):
        return jsonify(error="Compiler names must be strings"), 400
    if len(set(compilers)) != len(compilers):
        return jsonify(error="Duplicate compilers are not allowed"), 400
    images = current_app.extensions["quickbench.images"]
    if any(not images.contains(name) for name in compilers):
        return jsonify(error="All selected compiler images must be available"), 503
    options_payload = payload.get("options", {})
    try:
        for name in compilers:
            validate_options(options_payload, name, allow_compile_trace=True)
        options = validate_options(options_payload, compilers[0], allow_compile_trace=True)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    identifier = run_id("build", code, {"compilers": compilers, "_metrics_version": 2, **options})
    cached = get_run(current_app.config["DATABASE"], identifier)
    if cached:
        job_id = current_app.extensions["quickbench.jobs"].submit(lambda: {"run_id": identifier, "share_token": cached["share_token"], **cached["result"]})
    else:
        job_id = current_app.extensions["quickbench.jobs"].submit(
            _run_build,
            current_app.config["DATABASE"],
            current_app.extensions["quickbench.docker"],
            images,
            int(current_app.config["RUN_TIMEOUT"]),
            compilers,
            code,
            options,
        )
    return jsonify(job_id=job_id), 202
