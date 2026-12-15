from __future__ import annotations

import hashlib
import math
import re
from typing import Any

OPTIMIZATIONS = {"0", "1", "2", "3", "S", "G", "F"}
STANDARDS = {"c++14", "c++17", "c++20", "c++23", "c++26"}
FLAG_PATTERN = re.compile(
    r"""
    (?:
        -f(?!plugin|specs|wrapper)[A-Za-z0-9_+-]+(?:=[A-Za-z0-9_+.-]+)?
        |-m[A-Za-z0-9_+-]+(?:=[A-Za-z0-9_+.-]+)?
        |-D[A-Za-z_][A-Za-z0-9_]*(?:=[A-Za-z0-9_]+)?
    )\Z
    """,
    re.VERBOSE,
)


def compiler_capabilities(compiler: str) -> dict[str, list[str]]:
    family, _, version_text = compiler.partition("-")
    try:
        version = int(version_text)
    except ValueError:
        version = 0
    standards = sorted(STANDARDS - ({"c++26"} if (family == "gcc" and version < 14) or (family == "clang" and version < 18) else set()))
    libraries = ["gnu", "llvm"] if family == "clang" else ["gnu"]
    return {"standards": standards, "libraries": libraries}


def _compile_trace_options(value: Any, compiler: str, allow_compile_trace: bool) -> dict[str, bool]:
    if not isinstance(value, bool):
        raise ValueError("Compile trace must be a boolean")
    if value and not allow_compile_trace:
        raise ValueError("Compile trace is available only in Build Bench")
    if value and not compiler.startswith(("gcc-", "clang-")):
        raise ValueError(f"{compiler} does not support compile-time tracing")
    return {"compile_trace": True} if value else {}


def validate_options(options: Any, compiler: str, *, allow_compile_trace: bool = False) -> dict[str, Any]:
    if not isinstance(options, dict):
        raise ValueError("Options must be an object")
    standard = options.get("standard", "c++20")
    optimization = str(options.get("optimization", "3"))
    library = options.get("library", "gnu")
    flags = options.get("flags", [])
    samples = options.get("samples", 3)
    assembly = options.get("assembly", False)
    profile = options.get("profile", False)
    compile_trace_options = _compile_trace_options(options.get("compile_trace", False), compiler, allow_compile_trace)
    if not isinstance(standard, str) or standard not in STANDARDS:
        raise ValueError("Unsupported C++ standard")
    capabilities = compiler_capabilities(compiler)
    if standard not in capabilities["standards"]:
        raise ValueError(f"{compiler} does not support {standard}")
    if optimization not in OPTIMIZATIONS:
        raise ValueError("Unsupported optimization level")
    if not isinstance(library, str):
        raise ValueError("Unsupported standard library")
    if library == "llvm" and compiler.startswith("gcc-"):
        raise ValueError("libc++ is available only with Clang")
    if library not in capabilities["libraries"]:
        raise ValueError("Unsupported standard library")
    if not isinstance(flags, list) or len(flags) > 20:
        raise ValueError("Flags must be a list of at most 20 arguments")
    if any(not isinstance(flag, str) or not FLAG_PATTERN.fullmatch(flag) for flag in flags):
        raise ValueError("One or more compiler flags are not allowed")
    if isinstance(samples, bool) or not isinstance(samples, int) or not 1 <= samples <= 10:
        raise ValueError("Samples must be an integer between 1 and 10")
    if not isinstance(assembly, bool):
        raise ValueError("Assembly must be a boolean")
    if not isinstance(profile, bool):
        raise ValueError("Profile must be a boolean")
    validated = {
        "standard": standard,
        "optimization": optimization,
        "library": library,
        "flags": flags,
        "samples": samples,
        "assembly": assembly,
        "profile": profile,
    }
    validated.update(compile_trace_options)
    return validated


def median(values: list[float]) -> float | None:
    finite_values = [value for value in values if math.isfinite(value)]
    if not finite_values:
        return None
    finite_values.sort()
    middle = len(finite_values) // 2
    if len(finite_values) % 2:
        return finite_values[middle]
    return (finite_values[middle - 1] + finite_values[middle]) / 2


def wrap_benchmark_code(code: str) -> str:
    return (
        "#include <benchmark/benchmark.h>\n"
        f"{code}\n"
        "\nstatic void QuickBenchNoop(benchmark::State& state) {\n"
        "  for (auto _ : state) benchmark::DoNotOptimize(0);\n"
        "}\n"
        "BENCHMARK(QuickBenchNoop);\n"
        "BENCHMARK_MAIN();\n"
    )


def run_id(kind: str, code: str, options: dict[str, Any]) -> str:
    payload = f"{kind}\0{code}\0{options!r}".encode()
    return hashlib.sha256(payload).hexdigest()
