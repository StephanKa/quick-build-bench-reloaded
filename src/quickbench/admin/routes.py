from __future__ import annotations

import hmac

from flask import Blueprint, Response, current_app, jsonify, render_template, request

from quickbench.request_limits import rate_limited

admin_bp = Blueprint("admin", __name__)


def _authorized() -> bool:
    token = current_app.config.get("ADMIN_TOKEN")
    provided = request.headers.get("X-Admin-Token", "")
    return bool(token and hmac.compare_digest(token, provided))


@admin_bp.get("/admin")
def index() -> str:
    return render_template("admin.html")


@admin_bp.get("/api/admin/images")
def images_list() -> Response | tuple[Response, int]:
    if not _authorized():
        return jsonify(error="Image administration is disabled or unauthorized"), 403
    return jsonify(compilers=current_app.extensions["quickbench.images"].available())


@admin_bp.post("/api/admin/images/<compiler>/build")
def image_build(compiler: str) -> Response | tuple[Response, int]:
    if not _authorized():
        return jsonify(error="Image administration is disabled or unauthorized"), 403
    if rate_limited():
        return jsonify(error="Submission rate limit exceeded; try again shortly"), 429
    images = current_app.extensions["quickbench.images"]
    if compiler not in images.catalog:
        return jsonify(error="Unknown compiler"), 400
    job_id = current_app.extensions["quickbench.jobs"].submit(images.build, compiler, _report_progress=True)
    return jsonify(job_id=job_id), 202


@admin_bp.delete("/api/admin/images/<compiler>")
def image_remove(compiler: str) -> Response | tuple[Response, int]:
    if not _authorized():
        return jsonify(error="Image administration is disabled or unauthorized"), 403
    try:
        current_app.extensions["quickbench.images"].remove(compiler)
    except (ValueError, RuntimeError) as exc:
        return jsonify(error=str(exc)), 400
    return jsonify(removed=compiler)
