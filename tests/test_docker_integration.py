from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from docker.client import DockerClient

from quickbench.docker_service.images import ImageService
from quickbench.docker_service.runner import DockerRunner

COMPILER = os.environ.get("QB_INTEGRATION_COMPILER")
pytestmark = pytest.mark.skipif(not COMPILER, reason="Set QB_INTEGRATION_COMPILER to run Docker integration tests")


@pytest.fixture(name="runtime", scope="module")
def compiler_runtime() -> Iterator[tuple[DockerClient, ImageService, DockerRunner]]:
    client = DockerClient.from_env()
    try:
        images = ImageService(client, Path("compilers.toml"))
        images.discover()
        assert COMPILER is not None
        assert images.contains(COMPILER), f"Required compiler image is not available: {COMPILER}"
        yield client, images, DockerRunner(client, images, timeout=60)
    finally:
        client.close()


def _run_container_ids(client: DockerClient) -> set[str]:
    return {container.id for container in client.containers.list(all=True, filters={"label": "org.quickbench.run=true"})}


def test_real_compiler_runs_quick_benchmark_and_cleans_up(runtime: Any) -> None:
    client, _images, runner = runtime
    before = _run_container_ids(client)
    result = runner.run_quick(
        COMPILER,
        "static void BM_Smoke(benchmark::State& state) { for (auto _ : state) benchmark::DoNotOptimize(42); }\nBENCHMARK(BM_Smoke);",
        {"standard": "c++17", "optimization": "2", "samples": 1, "assembly": False, "profile": False},
    )

    assert result["sample_count"] == 1
    assert any(item["name"] == "BM_Smoke" and item["cpu_time"] > 0 for item in result["benchmarks"])
    assert result["reproducibility"]["compiler"] == COMPILER
    assert _run_container_ids(client) == before


def test_real_compiler_build_bench_reports_metrics_and_cleans_up(runtime: Any) -> None:
    client, _images, runner = runtime
    before = _run_container_ids(client)
    result = runner.run_build(
        COMPILER,
        "int calculate() { return 42; }",
        {"standard": "c++17", "optimization": "2", "library": "gnu", "flags": [], "samples": 1},
    )

    assert result["compile_samples_seconds"]
    assert result["seconds"] >= 0
    assert result["object_size_bytes"] > 0
    assert result["peak_memory_kb"] > 0
    assert _run_container_ids(client) == before
