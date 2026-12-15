from __future__ import annotations

from typing import Any

import pytest

from quickbench.quick.service import compiler_capabilities, run_id, validate_options, wrap_benchmark_code


def test_wrap_benchmark_code_adds_noop_harness() -> None:
    result = wrap_benchmark_code("static void BM_Test(benchmark::State& s) {}")
    assert result.startswith("#include <benchmark/benchmark.h>")
    assert "BENCHMARK(QuickBenchNoop)" in result
    assert result.endswith("BENCHMARK_MAIN();\n")


def test_run_id_is_stable_and_option_sensitive() -> None:
    options = {"standard": "c++20", "optimization": "3", "flags": []}
    assert run_id("quick", "code", options) == run_id("quick", "code", options)
    assert run_id("quick", "code", options) != run_id("quick", "code", {**options, "optimization": "2"})


@pytest.mark.parametrize(
    ("options", "compiler", "message"),
    [
        ({"standard": "c++98"}, "gcc-14", "standard"),
        ({"standard": []}, "gcc-14", "standard"),
        ({"optimization": "9"}, "gcc-14", "optimization"),
        ({"samples": 0}, "gcc-14", "Samples"),
        ({"samples": True}, "gcc-14", "Samples"),
        ({"assembly": "yes"}, "gcc-14", "Assembly"),
        ({"compile_trace": "yes"}, "gcc-14", "Compile trace"),
        ({"library": "llvm"}, "gcc-14", "only with Clang"),
        ({"library": {}}, "gcc-14", "standard library"),
        ({"flags": ["-Wl,evil"]}, "gcc-14", "not allowed"),
        (
            {
                "flags": ["--"],
            },
            "gcc-14",
            "not allowed",
        ),
    ],
)
def test_rejects_unsupported_options(options: Any, compiler: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        validate_options(options, compiler)


def test_accepts_valid_options() -> None:
    assert validate_options(
        {"standard": "c++23", "optimization": "2", "flags": ["-march=native"]},
        "clang-21",
    ) == {
        "standard": "c++23",
        "optimization": "2",
        "library": "gnu",
        "flags": ["-march=native"],
        "samples": 3,
        "assembly": False,
        "profile": False,
    }


def test_accepts_opt_in_compile_trace() -> None:
    options = validate_options({"compile_trace": True}, "gcc-14", allow_compile_trace=True)
    assert options["compile_trace"] is True


def test_compile_trace_is_rejected_outside_build_bench() -> None:
    with pytest.raises(ValueError, match="only in Build Bench"):
        validate_options({"compile_trace": True}, "gcc-14")


def test_compiler_capabilities_are_explicit_and_version_sensitive() -> None:
    assert compiler_capabilities("gcc-13")["libraries"] == ["gnu"]
    assert "c++26" not in compiler_capabilities("gcc-13")["standards"]
    assert compiler_capabilities("clang-19")["libraries"] == ["gnu", "llvm"]
    assert "c++26" in compiler_capabilities("clang-19")["standards"]
