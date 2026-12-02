from __future__ import annotations

import json
import logging
from typing import Any

from flask import Blueprint, Response, current_app, jsonify, make_response, render_template, request, url_for

from quickbench.db import get_run, get_shared_run, list_runs, public_result, save_run
from quickbench.docker_service.images import ImageService
from quickbench.docker_service.runner import DockerRunner
from quickbench.quick.service import run_id, validate_options
from quickbench.request_limits import rate_limited

logger = logging.getLogger(__name__)
quick_bp = Blueprint("quick", __name__)


@quick_bp.get("/")
def index() -> str:
    return render_template("quick.html")


def _quick_run_id(code: str, compiler: str, options: dict[str, Any]) -> str:
    cache_options = {"compiler": compiler, **options}
    cache_options["_reproducibility_version"] = 1
    if options["assembly"]:
        cache_options["_assembly_source_mapping_version"] = 1
    return run_id("quick", code, cache_options)


def _run_benchmark(
    database: str,
    client: Any,
    images: ImageService,
    timeout: int,
    compiler: str,
    code: str,
    options: dict[str, Any],
) -> dict[str, Any]:
    runner = DockerRunner(
        client,
        images,
        timeout,
    )
    result = runner.run_quick(compiler, code, options)
    identifier = _quick_run_id(code, compiler, options)
    save_run(
        database,
        identifier,
        "quick",
        code,
        {"compiler": compiler, **options},
        result,
        result.get("stdout", ""),
    )
    saved = get_run(database, identifier)
    return {"run_id": identifier, "share_token": saved["share_token"] if saved else None, **result}


@quick_bp.post("/api/quick")
def submit_quick() -> Response | tuple[Response, int]:
    if rate_limited():
        return jsonify(error="Submission rate limit exceeded; try again shortly"), 429
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Request body must be a JSON object"), 400
    code = payload.get("code")
    compiler = payload.get("compiler")
    if not isinstance(code, str) or not code.strip():
        return jsonify(error="Code is required"), 400
    try:
        code_size = len(code.encode("utf-8"))
    except UnicodeEncodeError:
        return jsonify(error="Code must be valid UTF-8 text"), 400
    if code_size > current_app.config["CODE_LIMIT"]:
        return jsonify(error="Source exceeds the configured code limit"), 413
    if not isinstance(compiler, str):
        return jsonify(error="Compiler is required"), 400
    try:
        options = validate_options(payload.get("options", {}), compiler)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    images = current_app.extensions["quickbench.images"]
    if not images.contains(compiler):
        return jsonify(error=f"Compiler image {compiler} is not available"), 503
    identifier = _quick_run_id(code, compiler, options)
    cached = get_run(current_app.config["DATABASE"], identifier)
    if cached and not (options["assembly"] and options["profile"] and not cached["result"].get("perf_disassembly")):
        job_id = current_app.extensions["quickbench.jobs"].submit(lambda: {"run_id": identifier, "share_token": cached["share_token"], **cached["result"]})
    else:
        job_id = current_app.extensions["quickbench.jobs"].submit(
            _run_benchmark,
            current_app.config["DATABASE"],
            current_app.extensions["quickbench.docker"],
            images,
            int(current_app.config["RUN_TIMEOUT"]),
            compiler,
            code,
            options,
        )
    return jsonify(job_id=job_id), 202


@quick_bp.get("/api/jobs/<job_id>")
def job_status(job_id: str) -> Response | tuple[Response, int]:
    status = current_app.extensions["quickbench.jobs"].status(job_id)
    if status is None:
        return jsonify(error="Job not found"), 404
    if status["status"] == "error":
        logger.error("Benchmark job %s failed: %s", job_id, status["error"])
        return jsonify(status), 500
    return jsonify(status)


@quick_bp.get("/api/runs")
def runs() -> Response | tuple[Response, int]:
    kind = request.args.get("kind", "quick")
    if kind not in {"quick", "build"}:
        return jsonify(error="Invalid run kind"), 400
    return jsonify(runs=list_runs(current_app.config["DATABASE"], kind))


@quick_bp.get("/api/runs/<run_id_value>")
def run_detail(run_id_value: str) -> Response | tuple[Response, int]:
    result = get_run(current_app.config["DATABASE"], run_id_value)
    if result is None:
        return jsonify(error="Run not found"), 404
    result.pop("code", None)
    result.pop("share_token", None)
    result.pop("stdout", None)
    result["result"] = public_result(result["result"])
    return jsonify(result)


@quick_bp.get("/api/shared/<share_token>/export")
def export_shared_run(share_token: str) -> Response | tuple[Response, int]:
    result = get_shared_run(current_app.config["DATABASE"], share_token)
    if result is None:
        return jsonify(error="Shared run not found"), 404
    response = make_response(json.dumps(result, indent=2))
    response.headers["Content-Type"] = "application/json"
    response.headers["Content-Disposition"] = f'attachment; filename="quickbench-{result["id"][:12]}.json"'
    response.headers["Cache-Control"] = "no-store"
    return response


@quick_bp.get("/api/shared/<share_token>")
def shared_run(share_token: str) -> Response | tuple[Response, int]:
    result = get_shared_run(current_app.config["DATABASE"], share_token)
    if result is None:
        return jsonify(error="Shared run not found"), 404
    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response


@quick_bp.get("/share/<share_token>")
def shared_run_page(share_token: str) -> Response:
    response = make_response(render_template("shared_run.html", share_token=share_token, api_url=url_for("quick.shared_run", share_token=share_token)))
    response.headers["Cache-Control"] = "no-store"
    return response
