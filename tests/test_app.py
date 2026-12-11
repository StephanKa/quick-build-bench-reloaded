from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any, ClassVar

import pytest
from docker.errors import DockerException
from flask.testing import FlaskClient
from werkzeug.test import TestResponse

from quickbench import create_app
from quickbench.db import get_run, list_runs, save_run
from quickbench.quick.routes import _quick_run_id
from quickbench.quick.service import run_id, validate_options

# Pytest injects the `client` fixture into each test function.
# pylint: disable=redefined-outer-name


class FakeImages:
    catalog: dict[str, dict[str, str]] = {"gcc-14": {}}

    def __init__(self, *_args: Any) -> None:
        self.present: set[str] = set()

    def available(self) -> list[dict[str, Any]]:
        return [
            {"name": "gcc-14", "family": "gcc", "version": "14", "available": True, "standards": ["c++14", "c++17", "c++20", "c++23", "c++26"], "libraries": ["gnu"]},
            {"name": "clang-19", "family": "clang", "version": "19", "available": False, "standards": ["c++14", "c++17", "c++20", "c++23", "c++26"], "libraries": ["gnu", "llvm"]},
        ]

    def contains(self, compiler: str) -> bool:
        return compiler in self.present

    def build(self, compiler: str, on_progress: Any = None) -> dict[str, str]:
        if on_progress:
            on_progress("building compiler image")
        return {"compiler": compiler, "log": "build complete"}


def response_json(response: TestResponse) -> dict[str, Any]:
    data = response.json
    assert isinstance(data, dict)
    return data


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[FlaskClient]:
    class UnavailableDockerClient:
        def __init__(self, *_args: Any, **_kwargs: Any) -> None:
            pass

        @classmethod
        def from_env(cls) -> Any:
            return cls()

        def ping(self) -> None:
            raise DockerException("Docker is disabled in tests")

    monkeypatch.setattr("quickbench.DockerClient", UnavailableDockerClient)
    monkeypatch.setattr("quickbench.ImageService", FakeImages)
    app = create_app(
        {
            "TESTING": True,
            "DATA_DIR": str(tmp_path),
            "DATABASE": str(tmp_path / "test.sqlite3"),
            "ADMIN_TOKEN": "test-token",
        }
    )
    yield app.test_client()
    app.extensions["quickbench.executor"].shutdown(wait=True)


def test_health_and_environment(client: FlaskClient) -> None:
    assert response_json(client.get("/health"))["status"] == "ok"
    env = response_json(client.get("/api/env"))
    assert env["docker_available"] is False
    assert env["compilers"][0]["name"] == "gcc-14"


def test_pages_render(client: FlaskClient) -> None:
    assert b"Compare C++ performance" in client.get("/").data
    assert b"Compare C++ build times" in client.get("/build").data
    assert b"Compiler images" in client.get("/admin").data


def test_quick_request_validation(client: FlaskClient) -> None:
    assert client.post("/api/quick", json={}).status_code == 400
    response = client.post(
        "/api/quick",
        json={"code": "void test() {}", "compiler": "gcc-14"},
    )
    assert response.status_code == 503


def test_quick_job_completes_and_uses_cached_result(client: FlaskClient, monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeRunner:
        calls: ClassVar[int] = 0

        def __init__(self, *_args: Any) -> None:
            pass

        def run_quick(self, compiler: str, _code: str, _options: dict[str, Any]) -> dict[str, Any]:
            type(self).calls += 1
            return {
                "compiler": compiler,
                "context": {},
                "benchmarks": [{"name": "BM_Test", "cpu_time": 10.0}],
                "noop_cpu_time": 2.0,
                "reproducibility": {"compiler": compiler, "compiler_version": "GCC 14.2.0", "image_id": "sha256:test", "options": {}},
                "stdout": "completed",
            }

    monkeypatch.setattr("quickbench.quick.routes.DockerRunner", FakeRunner)
    app = client.application
    app.extensions["quickbench.images"].present.add("gcc-14")
    payload = {
        "code": "static void BM_Test(benchmark::State& s) {}",
        "compiler": "gcc-14",
        "options": {"standard": "c++20", "optimization": "3", "flags": []},
    }

    first = client.post("/api/quick", json=payload)
    assert first.status_code == 202
    for _ in range(100):
        response = client.get(f"/api/jobs/{response_json(first)['job_id']}")
        if response_json(response)["status"] == "done":
            break
        time.sleep(0.01)
    assert response_json(response)["result"]["compiler"] == "gcc-14"
    job_result = response_json(response)["result"]
    run_id = job_result["run_id"]
    share_token = job_result["share_token"]
    assert FakeRunner.calls == 1
    assert len(list_runs(app.config["DATABASE"], "quick")) == 1
    run = response_json(client.get(f"/api/runs/{run_id}"))
    assert "code" not in run
    assert "share_token" not in run
    assert run["result"]["reproducibility"]["image_id"] == "sha256:test"
    shared = client.get(f"/api/shared/{share_token}")
    assert response_json(shared)["code"] == payload["code"]
    assert shared.headers["Cache-Control"] == "no-store"
    share_page = client.get(f"/share/{share_token}")
    assert share_page.status_code == 200
    assert share_page.headers["Cache-Control"] == "no-store"
    exported = client.get(f"/api/shared/{share_token}/export")
    assert exported.status_code == 200
    assert exported.headers["Content-Disposition"].startswith("attachment;")

    cached = client.post("/api/quick", json=payload)
    for _ in range(100):
        response = client.get(f"/api/jobs/{response_json(cached)['job_id']}")
        if response_json(response)["status"] == "done":
            break
        time.sleep(0.01)
    assert response_json(response)["result"]["benchmarks"][0]["name"] == "BM_Test"
    assert FakeRunner.calls == 1


def test_build_job_runs_each_compiler_and_uses_cached_result(client: FlaskClient, monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeRunner:
        calls: ClassVar[list[str]] = []
        trace_options: ClassVar[list[bool]] = []

        def __init__(self, *_args: Any) -> None:
            pass

        def run_build(self, compiler: str, _code: str, options: dict[str, Any]) -> dict[str, Any]:
            type(self).calls.append(compiler)
            type(self).trace_options.append(options["compile_trace"])
            return {
                "compiler": compiler,
                "seconds": 1.25,
                "binary_breakdown": {"object": {"sections": []}, "executable": {"sections": []}},
                "stdout": f"{compiler} output",
            }

    monkeypatch.setattr("quickbench.build.routes.DockerRunner", FakeRunner)
    app = client.application
    app.extensions["quickbench.images"].present.update({"gcc-14", "clang-19"})
    payload = {
        "code": "int calculate() { return 42; }",
        "compilers": ["gcc-14", "clang-19"],
        "options": {"samples": 1, "compile_trace": True},
    }

    submission = client.post("/api/build", json=payload)
    assert submission.status_code == 202
    job_id = response_json(submission)["job_id"]
    for _ in range(500):
        response = client.get(f"/api/jobs/{job_id}")
        if response_json(response)["status"] in {"done", "error"}:
            break
        time.sleep(0.01)
    result = response_json(response)["result"]
    assert [item["compiler"] for item in result["compilers"]] == ["gcc-14", "clang-19"]
    assert result["sample_count"] == 1
    assert result["compilers"][0]["binary_breakdown"]["object"]["sections"] == []
    shared = response_json(client.get(f"/api/shared/{response_json(response)['result']['share_token']}"))
    assert shared["result"]["compilers"][0]["binary_breakdown"]["object"]["sections"] == []
    assert FakeRunner.calls == ["gcc-14", "clang-19"]
    assert FakeRunner.trace_options == [True, True]

    cached = client.post("/api/build", json=payload)
    assert cached.status_code == 202
    for _ in range(500):
        response = client.get(f"/api/jobs/{response_json(cached)['job_id']}")
        if response_json(response)["status"] in {"done", "error"}:
            break
        time.sleep(0.01)
    assert response_json(response)["status"] == "done"
    assert FakeRunner.calls == ["gcc-14", "clang-19"]


def test_build_request_validation_rejects_invalid_compilers_and_options(client: FlaskClient) -> None:
    client.application.extensions["quickbench.images"].present.add("gcc-14")
    invalid_requests = [
        ({"code": "int main() {}", "compilers": []}, 400),
        ({"code": "int main() {}", "compilers": ["gcc-14", "gcc-14"]}, 400),
        ({"code": "int main() {}", "compilers": ["clang-19"]}, 503),
        ({"code": "int main() {}", "compilers": ["gcc-14"], "options": {"samples": 0}}, 400),
    ]

    for payload, expected_status in invalid_requests:
        assert client.post("/api/build", json=payload).status_code == expected_status


def test_build_job_failure_is_reported_by_job_endpoint(client: FlaskClient, monkeypatch: pytest.MonkeyPatch) -> None:
    class FailingRunner:
        def __init__(self, *_args: Any) -> None:
            pass

        def run_build(self, *_args: Any) -> dict[str, Any]:
            raise RuntimeError("link failed")

    monkeypatch.setattr("quickbench.build.routes.DockerRunner", FailingRunner)
    client.application.extensions["quickbench.images"].present.add("gcc-14")
    submission = client.post("/api/build", json={"code": "int main() {}", "compilers": ["gcc-14"]})
    assert submission.status_code == 202

    for _ in range(500):
        response = client.get(f"/api/jobs/{response_json(submission)['job_id']}")
        if response.status_code == 500:
            break
        time.sleep(0.01)
    assert response.status_code == 500
    assert response_json(response)["status"] == "error"
    assert response_json(response)["error"] == "link failed"


def test_quick_job_failure_is_reported_by_job_endpoint(client: FlaskClient, monkeypatch: pytest.MonkeyPatch) -> None:
    class FailingRunner:
        def __init__(self, *_args: Any) -> None:
            pass

        def run_quick(self, *_args: Any) -> dict[str, Any]:
            raise RuntimeError("compiler failed")

    monkeypatch.setattr("quickbench.quick.routes.DockerRunner", FailingRunner)
    client.application.extensions["quickbench.images"].present.add("gcc-14")
    submission = client.post("/api/quick", json={"code": "void test() {}", "compiler": "gcc-14"})
    assert submission.status_code == 202

    for _ in range(500):
        response = client.get(f"/api/jobs/{response_json(submission)['job_id']}")
        if response.status_code == 500:
            break
        time.sleep(0.01)
    assert response.status_code == 500
    assert response_json(response)["status"] == "error"
    assert response_json(response)["error"] == "compiler failed"


def test_history_and_run_detail_do_not_expose_private_fields(client: FlaskClient) -> None:
    database = client.application.config["DATABASE"]
    result = {
        "stdout": "private compiler log",
        "assembly": "private assembly",
        "perf_annotation": "private annotation",
        "perf_disassembly": "private disassembly",
        "benchmarks": [{"name": "BM_Test"}],
        "compilers": [{"compiler": "gcc-14", "stdout": "nested build log"}],
    }
    save_run(database, "private-run", "quick", "private source", {"compiler": "gcc-14"}, result, "private output")

    detail = client.get("/api/runs/private-run")
    history = client.get("/api/runs?kind=quick")
    for response in (detail, history):
        body = response.get_data(as_text=True)
        assert "private source" not in body
        assert "private compiler log" not in body
        assert "private assembly" not in body
        assert "private annotation" not in body
        assert "private disassembly" not in body
        assert "nested build log" not in body
        assert "share_token" not in body


def test_invalid_share_tokens_and_unauthorized_admin_mutations_are_rejected(client: FlaskClient) -> None:
    assert client.get("/api/shared/not-a-token").status_code == 404
    assert client.get("/api/shared/not-a-token/export").status_code == 404
    assert client.get("/share/not-a-token").headers["Cache-Control"] == "no-store"
    assert client.post("/api/admin/images/gcc-14/build").status_code == 403
    assert client.delete("/api/admin/images/gcc-14").status_code == 403


def test_admin_requires_token(client: FlaskClient) -> None:
    assert client.get("/api/admin/images").status_code == 403
    assert client.get("/api/admin/images", headers={"X-Admin-Token": "test-token"}).status_code == 200


@pytest.mark.parametrize("profile", [False, True])
def test_legacy_assembly_cache_is_regenerated_without_invalidating_shared_run(client: FlaskClient, monkeypatch: pytest.MonkeyPatch, profile: bool) -> None:
    class FakeRunner:
        calls: ClassVar[int] = 0

        def __init__(self, *_args: Any) -> None:
            pass

        def run_quick(self, _compiler: str, _code: str, _options: dict[str, Any]) -> dict[str, Any]:
            type(self).calls += 1
            return {"benchmarks": [], "assembly": "assembly with source locations", "perf_disassembly": "binary disassembly"}

    monkeypatch.setattr("quickbench.quick.routes.DockerRunner", FakeRunner)
    app = client.application
    app.extensions["quickbench.images"].present.add("gcc-14")
    code = "static void BM_Test(benchmark::State& s) {}"
    options = validate_options({"assembly": True, "profile": profile}, "gcc-14")
    saved_options = {"compiler": "gcc-14", **options}
    old_id = run_id("quick", code, saved_options)
    save_run(app.config["DATABASE"], old_id, "quick", code, saved_options, {"assembly": "old assembly", "perf_disassembly": "binary disassembly"}, "")
    old_run = get_run(app.config["DATABASE"], old_id)
    assert old_run is not None
    old_token = old_run["share_token"]

    for _ in range(2):
        submission = client.post("/api/quick", json={"code": code, "compiler": "gcc-14", "options": options})
        assert submission.status_code == 202
        for _ in range(100):
            status = response_json(client.get(f"/api/jobs/{response_json(submission)['job_id']}"))
            if status["status"] == "done":
                break
            time.sleep(0.01)
        assert status["status"] == "done"
        assert status["result"]["assembly"] == "assembly with source locations"
        assert status["result"]["run_id"] != old_id
    assert FakeRunner.calls == 1
    assert response_json(client.get(f"/api/shared/{old_token}"))["result"]["assembly"] == "old assembly"


@pytest.mark.parametrize("disassembly", ["", "binary disassembly"])
def test_profiled_assembly_retries_incomplete_cached_results(client: FlaskClient, monkeypatch: pytest.MonkeyPatch, disassembly: str) -> None:
    class FakeRunner:
        calls: ClassVar[int] = 0

        def __init__(self, *_args: Any) -> None:
            pass

        def run_quick(self, _compiler: str, _code: str, _options: dict[str, Any]) -> dict[str, Any]:
            type(self).calls += 1
            return {"benchmarks": [], "perf_disassembly": "binary disassembly"}

    monkeypatch.setattr("quickbench.quick.routes.DockerRunner", FakeRunner)
    app = client.application
    app.extensions["quickbench.images"].present.add("gcc-14")
    code = "static void BM_Test(benchmark::State& s) {}"
    options = validate_options({"assembly": True, "profile": True}, "gcc-14")
    saved_options = {"compiler": "gcc-14", **options}
    save_run(app.config["DATABASE"], _quick_run_id(code, "gcc-14", options), "quick", code, saved_options, {"perf_disassembly": disassembly}, "")

    for _ in range(2):
        submission = client.post("/api/quick", json={"code": code, "compiler": "gcc-14", "options": options})
        assert submission.status_code == 202
        for _ in range(100):
            status = response_json(client.get(f"/api/jobs/{response_json(submission)['job_id']}"))
            if status["status"] == "done":
                break
            time.sleep(0.01)
        assert status["status"] == "done"
        assert status["result"]["perf_disassembly"] == "binary disassembly"
    assert FakeRunner.calls == (0 if disassembly else 1)


def test_admin_build_is_submitted_as_a_job(client: FlaskClient) -> None:
    response = client.post(
        "/api/admin/images/gcc-14/build",
        headers={"X-Admin-Token": "test-token"},
    )
    assert response.status_code == 202
    for _ in range(100):
        status = client.get(f"/api/jobs/{response_json(response)['job_id']}")
        if response_json(status)["status"] == "done":
            break
        time.sleep(0.01)
    assert response_json(status)["result"]["log"] == "build complete"
    assert response_json(status)["progress"] == "building compiler image"


def test_submission_rate_limit_returns_429(client: FlaskClient) -> None:
    client.application.config["RATE_LIMIT"] = 1
    assert client.post("/api/quick", json={}).status_code == 400
    response = client.post("/api/quick", json={})
    assert response.status_code == 429
    assert client.post("/api/build", json={}).status_code == 429
