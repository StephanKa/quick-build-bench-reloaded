from __future__ import annotations

import base64
import json
import re
import shlex
import statistics
import time
from typing import Any, Protocol

from quickbench.docker_service.binary_analysis import parse_elf_breakdown
from quickbench.docker_service.compile_analysis import parse_clang_time_trace, parse_gcc_time_report
from quickbench.quick.service import median, validate_options, wrap_benchmark_code

MAX_LOG_BYTES = 100_000
MAX_BINARY_ANALYSIS_BYTES = 10_000_000
MAX_COMPILE_TRACE_BYTES = 2_000_000
MAX_COMPILE_REPORT_BYTES = 200_000
OPTIMIZATION_FLAGS = {
    "0": "-O0",
    "1": "-O1",
    "2": "-O2",
    "3": "-O3",
    "S": "-Os",
    "G": "-Og",
    "F": "-Ofast",
}


def benchmark_symbols(assembly: str, benchmarks: list[dict[str, Any]]) -> list[str]:
    names = dict.fromkeys(entry["name"].split("/")[0] for entry in benchmarks if entry["name"] != "QuickBenchNoop")
    encoded_names = {name: "".join(f"{len(part.encode('utf-8'))}{part}" for part in name.split("::")) for name in names}
    symbols: dict[str, str] = {}
    for symbol in re.findall(r"^\s*\.type\s+([^,\s]+)\s*,\s*[@%]function\b", assembly, re.MULTILINE):
        for name, encoded in encoded_names.items():
            if symbol == name or (symbol.startswith("_Z") and encoded in symbol):
                symbols.setdefault(name, symbol)
                break
    return list(symbols.values())


class ImageProvider(Protocol):
    def contains(self, compiler: str) -> bool: ...

    def image_name(self, compiler: str) -> str: ...


class DockerRunner:
    def __init__(self, client: Any, images: ImageProvider, timeout: int) -> None:
        self.client = client
        self.images = images
        self.timeout = timeout

    def _container(self, compiler: str) -> Any:
        if self.client is None:
            raise RuntimeError("Docker daemon is unavailable")
        if not self.images.contains(compiler):
            raise RuntimeError(f"Compiler image {compiler} is not available")
        return self.client.containers.create(
            self.images.image_name(compiler),
            command=["sleep", str(6 * self.timeout + 30)],
            working_dir="/tmp",
            user="1000:1000",
            network_disabled=True,
            mem_limit="512m",
            nano_cpus=500_000_000,
            pids_limit=64,
            read_only=True,
            tmpfs={"/tmp": "rw,exec,nosuid,nodev,size=128m,mode=1777"},
            cap_drop=["ALL"],
            # Makes Docker's default seccomp profile allow perf_event_open.
            cap_add=["PERFMON"],
            security_opt=["no-new-privileges:true"],
            labels={"org.quickbench.run": "true"},
            detach=True,
        )

    def _exec(
        self,
        container: Any,
        command: list[str],
        timeout: int | None = None,
        environment: dict[str, str] | None = None,
        max_output: int = MAX_LOG_BYTES,
        stderr_on_failure: bool = False,
    ) -> tuple[int, str]:
        stderr_redirect = "2> /tmp/quickbench-error" if stderr_on_failure else "2>&1"
        shell_command = f"{shlex.join(command)} > /tmp/quickbench-output {stderr_redirect}"
        timed = [
            "timeout",
            "--signal=KILL",
            f"{timeout or self.timeout}s",
            "/bin/sh",
            "-c",
            shell_command,
        ]
        result = container.exec_run(timed, demux=True, environment=environment)
        output_file = "/tmp/quickbench-error" if stderr_on_failure and result.exit_code else "/tmp/quickbench-output"
        captured = container.exec_run(["head", "-c", str(max_output), output_file], demux=True)
        stdout, stderr = captured.output if captured.output else (None, None)
        text = (stdout or b"").decode("utf-8", errors="replace")
        error = (stderr or b"").decode("utf-8", errors="replace")
        if stderr_on_failure and result.exit_code and result.output:
            error += (result.output[1] or b"").decode("utf-8", errors="replace")
        return result.exit_code, (text + error)

    def _write_source(self, container: Any, source: str) -> None:
        encoded = base64.b64encode(source.encode("utf-8")).decode("ascii")
        for offset in range(0, max(1, len(encoded)), 32768):
            redirect = ">" if offset == 0 else ">>"
            command = [
                "sh",
                "-c",
                f'umask 077; printf %s "$1" | base64 -d {redirect} /tmp/main.cpp',
                "quickbench",
                encoded[offset : offset + 32768],
            ]
            exit_code, output = self._exec(container, command)
            if exit_code:
                raise RuntimeError(f"Could not copy source into compiler container (exit {exit_code}):\n{output}")

    def _analyze_elf(self, container: Any, path: str, file_size_bytes: int) -> dict[str, Any]:
        section_exit, section_output = self._exec(
            container,
            ["readelf", "-W", "-S", path],
            max_output=MAX_BINARY_ANALYSIS_BYTES,
        )
        if section_exit:
            raise RuntimeError(f"Could not read ELF sections from {path} (exit {section_exit}):\n{section_output}")
        if len(section_output.encode("utf-8")) >= MAX_BINARY_ANALYSIS_BYTES:
            raise RuntimeError(f"ELF section output exceeded the {MAX_BINARY_ANALYSIS_BYTES}-byte analysis limit")

        symbol_exit, symbol_output = self._exec(
            container,
            ["readelf", "-W", "-s", "--demangle", path],
            max_output=MAX_BINARY_ANALYSIS_BYTES,
        )
        if symbol_exit:
            raise RuntimeError(f"Could not read ELF symbols from {path} (exit {symbol_exit}):\n{symbol_output}")
        if len(symbol_output.encode("utf-8")) >= MAX_BINARY_ANALYSIS_BYTES:
            raise RuntimeError(f"ELF symbol output exceeded the {MAX_BINARY_ANALYSIS_BYTES}-byte analysis limit")

        try:
            return parse_elf_breakdown(section_output, symbol_output, file_size_bytes=file_size_bytes)
        except ValueError as exc:
            raise RuntimeError(f"Could not parse ELF breakdown for {path}: {exc}") from exc

    def _execute_code(self, compiler: str, code: str, options: dict[str, Any]) -> dict[str, Any]:
        opts = validate_options(options, compiler)
        container = self._container(compiler)
        started = time.perf_counter()
        logs = ""
        try:
            container.start()
            self._write_source(container, code)
            image = getattr(container, "image", None)
            image_id = getattr(image, "id", None)
            if not isinstance(image_id, str) or not image_id:
                raise RuntimeError("Could not determine the compiler image identifier")
            compiler_executable = f"clang++-{compiler.split('-')[1]}" if compiler.startswith("clang-") else "g++"
            version_exit, compiler_version = self._exec(container, [compiler_executable, "--version"], max_output=2000)
            if version_exit:
                raise RuntimeError(f"Could not determine compiler version (exit {version_exit}):\n{compiler_version}")
            compile_command = [
                compiler_executable,
                f"-std={opts['standard']}",
                OPTIMIZATION_FLAGS[opts["optimization"]],
                *(["-g"] if opts["profile"] else []),
                *(["-stdlib=libc++", "-L/opt/libcxx/lib"] if opts["library"] == "llvm" else []),
                *opts["flags"],
                "/tmp/main.cpp",
                "-o",
                "/tmp/bench",
                "-lbenchmark",
                "-lpthread",
            ]
            if opts["library"] == "llvm":
                compile_command.insert(compile_command.index("/tmp/main.cpp"), "-I/opt/libcxx/include")
            exit_code, logs = self._exec(container, compile_command)
            if exit_code:
                raise RuntimeError(f"Compilation failed (exit {exit_code}):\n{logs}")
            assembly = ""
            if opts["assembly"]:
                assembly_command = [
                    *compile_command[: compile_command.index("/tmp/main.cpp")],
                    *(["-g"] if not opts["profile"] else []),
                    "/tmp/main.cpp",
                    "-S",
                    "-o",
                    "/tmp/main.s",
                ]
                assembly_exit, assembly_logs = self._exec(container, assembly_command)
                if assembly_exit:
                    raise RuntimeError(f"Assembly generation failed (exit {assembly_exit}):\n{assembly_logs}")
                assembly_exit, assembly = self._exec(container, ["cat", "/tmp/main.s"], max_output=MAX_LOG_BYTES)
                if assembly_exit:
                    raise RuntimeError(f"Could not read compiler assembly:\n{assembly}")
            exit_code, output = self._exec(
                container,
                [
                    "/tmp/bench",
                    "--benchmark_out=/tmp/result.json",
                    "--benchmark_out_format=json",
                ],
                environment={"LD_LIBRARY_PATH": "/opt/libcxx/lib:/usr/local/lib"},
            )
            logs += output
            if exit_code:
                raise RuntimeError(f"Benchmark failed (exit {exit_code}):\n{output}")
            json_exit, json_output = self._exec(
                container,
                ["cat", "/tmp/result.json"],
                max_output=2_000_000,
            )
            if json_exit:
                raise RuntimeError(f"Could not read benchmark results:\n{json_output}")
            try:
                raw = json.loads(json_output)
            except json.JSONDecodeError as exc:
                raise RuntimeError(f"Compiler image returned invalid benchmark JSON:\n{json_output}") from exc
            perf_annotation = ""
            perf_disassembly = ""
            profile_error = ""
            if opts["profile"]:
                profile_exit, profile_output = self._exec(
                    container,
                    ["perf", "record", "-g", "-o", "/tmp/perf.data", "--", "/tmp/bench", "--benchmark_min_time=0.1"],
                    timeout=min(self.timeout, 5),
                    environment={"LD_LIBRARY_PATH": "/opt/libcxx/lib:/usr/local/lib"},
                )
                if profile_exit:
                    profile_error = profile_output or "perf record failed; host perf permissions may be unavailable"
                else:
                    annotation_exit, perf_annotation = self._exec(
                        container,
                        [
                            "perf",
                            "annotate",
                            "--stdio",
                            *(["--stdio-color=never", "--no-source", "--no-demangle", "--percent-type=local-hits", "--dsos=bench"] if opts["assembly"] else []),
                            "-i",
                            "/tmp/perf.data",
                        ],
                        max_output=MAX_LOG_BYTES,
                        stderr_on_failure=True,
                    )
                    if annotation_exit:
                        profile_error = f"perf annotate failed (exit {annotation_exit})"
                        if perf_annotation.strip():
                            profile_error += f": {perf_annotation.strip()}"
                        perf_annotation = ""
                    elif opts["assembly"] and len(perf_annotation.encode("utf-8")) >= MAX_LOG_BYTES:
                        profile_error = "Perf annotation may be truncated; instruction annotations are unavailable."
                    elif opts["assembly"]:
                        symbols = benchmark_symbols(assembly, raw.get("benchmarks", []))
                        if not symbols:
                            profile_error = "No benchmark symbols found for perf disassembly; instruction annotations are unavailable."
                        for symbol in symbols:
                            remaining = 2_000_000 - len(perf_disassembly.encode("utf-8"))
                            disassembly_exit, disassembly = self._exec(
                                container,
                                [
                                    "objdump",
                                    f"--disassemble={symbol}",
                                    "--line-numbers",
                                    "--no-show-raw-insn",
                                    "--disassemble-zeroes",
                                    "/tmp/bench",
                                ],
                                max_output=remaining,
                            )
                            if disassembly_exit:
                                profile_error = f"Could not disassemble the profiled binary:\n{disassembly}"
                            elif len(disassembly.encode("utf-8")) >= remaining:
                                profile_error = "Perf disassembly may be truncated; instruction annotations are unavailable."
                            if profile_error:
                                perf_disassembly = ""
                                break
                            perf_disassembly += disassembly + "\n"
            return {
                "context": raw.get("context", {}),
                "benchmarks": raw.get("benchmarks", []),
                "elapsed_seconds": time.perf_counter() - started,
                "stdout": logs[-MAX_LOG_BYTES:],
                "assembly": assembly,
                "perf_annotation": perf_annotation,
                "perf_disassembly": perf_disassembly,
                "profile_error": profile_error,
                "reproducibility": {
                    "compiler": compiler,
                    "compiler_version": compiler_version.strip(),
                    "image_id": image_id,
                    "options": opts,
                },
            }
        finally:
            container.remove(force=True)

    def run_quick(self, compiler: str, code: str, options: dict[str, Any]) -> dict[str, Any]:
        wrapped = wrap_benchmark_code(code)
        samples = []
        for sample_index in range(options["samples"]):
            sample_options = {
                **options,
                "assembly": options["assembly"] and sample_index == options["samples"] - 1,
                "profile": options["profile"] and sample_index == options["samples"] - 1,
            }
            samples.append(self._execute_code(compiler, wrapped, sample_options))
        raw = samples[-1]
        rows_by_name: dict[str, list[dict[str, Any]]] = {}
        for sample in samples:
            for benchmark in sample["benchmarks"]:
                rows_by_name.setdefault(benchmark["name"], []).append(benchmark)
        benchmarks = []
        for _name, rows in rows_by_name.items():
            benchmark = dict(rows[-1])
            cpu_times = [float(row["cpu_time"]) for row in rows if isinstance(row.get("cpu_time"), (int, float))]
            real_times = [float(row["real_time"]) for row in rows if isinstance(row.get("real_time"), (int, float))]
            benchmark["cpu_time"] = median(cpu_times)
            benchmark["real_time"] = median(real_times)
            benchmark["cpu_time_samples"] = cpu_times
            benchmark["cpu_time_min"] = min(cpu_times) if cpu_times else None
            benchmark["cpu_time_max"] = max(cpu_times) if cpu_times else None
            benchmark["cpu_time_stdev"] = statistics.pstdev(cpu_times) if len(cpu_times) > 1 else 0.0
            benchmarks.append(benchmark)
        noop = next((item.get("cpu_time") for item in benchmarks if item.get("name") == "QuickBenchNoop"), None)
        for benchmark in benchmarks:
            if noop and benchmark.get("cpu_time") is not None:
                benchmark["relative_to_noop"] = benchmark["cpu_time"] / noop
        raw["benchmarks"] = benchmarks
        raw["sample_count"] = len(samples)
        raw["noop_cpu_time"] = noop
        raw["sample_elapsed_seconds"] = [sample["elapsed_seconds"] for sample in samples]
        raw["compiler"] = compiler
        raw["reproducibility"] = samples[-1]["reproducibility"]
        raw["stdout"] = "\n".join(sample["stdout"] for sample in samples)[-MAX_LOG_BYTES:]
        return raw

    def run_build(self, compiler: str, code: str, options: dict[str, Any]) -> dict[str, Any]:
        opts = validate_options(options, compiler, allow_compile_trace=True)
        source = f"{code}\nint main() {{ return 0; }}\n"
        compiler_executable = f"clang++-{compiler.split('-')[1]}" if compiler.startswith("clang-") else "g++"
        common = [
            compiler_executable,
            f"-std={opts['standard']}",
            OPTIMIZATION_FLAGS[opts["optimization"]],
            *(["-stdlib=libc++", "-L/opt/libcxx/lib", "-I/opt/libcxx/include"] if opts["library"] == "llvm" else []),
            *opts["flags"],
        ]
        compile_seconds = []
        preprocess_seconds = []
        object_sizes = []
        peak_memory_kb_samples = []
        link_seconds_samples = []
        executable_sizes = []
        binary_breakdown: dict[str, Any] = {}
        timing_phases: list[dict[str, Any]] | None = None
        time_trace: dict[str, Any] | None = None
        output = ""
        for _ in range(opts["samples"]):
            container = self._container(compiler)
            try:
                container.start()
                self._write_source(container, source)
                preprocess_started = time.perf_counter()
                exit_code, output = self._exec(
                    container,
                    [*common, "-E", "/tmp/main.cpp", "-o", "/tmp/preprocessed.ii"],
                    environment={"LD_LIBRARY_PATH": "/opt/libcxx/lib:/usr/local/lib"},
                )
                preprocess_seconds.append(time.perf_counter() - preprocess_started)
                if exit_code:
                    raise RuntimeError(f"Preprocessing failed (exit {exit_code}):\n{output}")
                compile_started = time.perf_counter()
                exit_code, output = self._exec(
                    container,
                    [
                        "/usr/bin/time",
                        "-f",
                        "%M",
                        "-o",
                        "/tmp/quickbench-max-rss",
                        *common,
                        "-c",
                        "/tmp/main.cpp",
                        "-o",
                        "/tmp/main.o",
                    ],
                    environment={"LD_LIBRARY_PATH": "/opt/libcxx/lib:/usr/local/lib"},
                )
                compile_seconds.append(time.perf_counter() - compile_started)
                if exit_code:
                    raise RuntimeError(f"Compilation failed (exit {exit_code}):\n{output}")
                memory_exit, memory_output = self._exec(container, ["cat", "/tmp/quickbench-max-rss"])
                if memory_exit:
                    raise RuntimeError(f"Could not read peak compiler memory:\n{memory_output}")
                try:
                    peak_memory_kb_samples.append(int(memory_output.strip()))
                except ValueError as exc:
                    raise RuntimeError(f"Compiler returned invalid peak memory: {memory_output!r}") from exc
                size_exit, size_output = self._exec(container, ["stat", "-c", "%s", "/tmp/main.o"])
                if size_exit:
                    raise RuntimeError(f"Could not read object-file size:\n{size_output}")
                object_sizes.append(int(size_output.strip()))
                link_started = time.perf_counter()
                link_exit, link_output = self._exec(
                    container,
                    [*common, "/tmp/main.o", "-o", "/tmp/main"],
                    environment={"LD_LIBRARY_PATH": "/opt/libcxx/lib:/usr/local/lib"},
                )
                link_seconds_samples.append(time.perf_counter() - link_started)
                if link_exit:
                    raise RuntimeError(f"Linking failed (exit {link_exit}):\n{link_output}")
                executable_exit, executable_output = self._exec(container, ["stat", "-c", "%s", "/tmp/main"])
                if executable_exit:
                    raise RuntimeError(f"Could not read executable size:\n{executable_output}")
                executable_sizes.append(int(executable_output.strip()))
                binary_breakdown = {
                    "object": self._analyze_elf(container, "/tmp/main.o", object_sizes[-1]),
                    "executable": self._analyze_elf(container, "/tmp/main", executable_sizes[-1]),
                }
            finally:
                container.remove(force=True)
        if opts.get("compile_trace", False):
            trace_container = self._container(compiler)
            try:
                trace_container.start()
                self._write_source(trace_container, source)
                if compiler.startswith("clang-"):
                    trace_flag = "-ftime-trace"
                elif compiler.startswith("gcc-"):
                    trace_flag = "-ftime-report"
                else:
                    raise RuntimeError(f"Compiler {compiler} does not support compile-time tracing")
                trace_exit, trace_output = self._exec(
                    trace_container,
                    [compiler_executable, *common, trace_flag, "-c", "/tmp/main.cpp", "-o", "/tmp/main.o"],
                    environment={"LD_LIBRARY_PATH": "/opt/libcxx/lib:/usr/local/lib"},
                    max_output=MAX_COMPILE_REPORT_BYTES if trace_flag == "-ftime-report" else MAX_LOG_BYTES,
                )
                if trace_exit:
                    raise RuntimeError(f"Compile-time trace collection failed (exit {trace_exit}):\n{trace_output}")
                if trace_flag == "-ftime-report":
                    try:
                        timing_phases = parse_gcc_time_report(trace_output)
                    except ValueError as exc:
                        raise RuntimeError(f"Could not parse GCC -ftime-report output: {exc}") from exc
                else:
                    trace_size_exit, trace_size_output = self._exec(trace_container, ["stat", "-c", "%s", "/tmp/main.json"])
                    if trace_size_exit:
                        raise RuntimeError(f"Could not read Clang time-trace size:\n{trace_size_output}")
                    try:
                        trace_size = int(trace_size_output.strip())
                    except ValueError as exc:
                        raise RuntimeError(f"Clang returned an invalid time-trace size: {trace_size_output!r}") from exc
                    if trace_size > MAX_COMPILE_TRACE_BYTES:
                        raise RuntimeError(f"Clang time trace exceeds the {MAX_COMPILE_TRACE_BYTES}-byte limit")
                    trace_exit, trace_output = self._exec(
                        trace_container,
                        ["cat", "/tmp/main.json"],
                        max_output=MAX_COMPILE_TRACE_BYTES,
                    )
                    if trace_exit:
                        raise RuntimeError(f"Could not read Clang time trace:\n{trace_output}")
                    if len(trace_output.encode("utf-8")) != trace_size:
                        raise RuntimeError("Clang time trace was truncated while reading it")
                    try:
                        time_trace, timing_phases = parse_clang_time_trace(trace_output)
                    except ValueError as exc:
                        raise RuntimeError(f"Could not parse Clang -ftime-trace output: {exc}") from exc
            finally:
                trace_container.remove(force=True)
        result: dict[str, Any] = {
            "compiler": compiler,
            "seconds": median(compile_seconds),
            "compile_samples_seconds": compile_seconds,
            "compile_min_seconds": min(compile_seconds),
            "compile_max_seconds": max(compile_seconds),
            "compile_stdev_seconds": statistics.pstdev(compile_seconds) if len(compile_seconds) > 1 else 0.0,
            "preprocess_seconds": median(preprocess_seconds),
            "object_size_bytes": int(median([float(size) for size in object_sizes]) or 0),
            "peak_memory_kb": int(median([float(size) for size in peak_memory_kb_samples]) or 0),
            "peak_memory_samples_kb": peak_memory_kb_samples,
            "link_seconds": median(link_seconds_samples),
            "link_samples_seconds": link_seconds_samples,
            "executable_size_bytes": int(median([float(size) for size in executable_sizes]) or 0),
            "binary_breakdown": binary_breakdown,
            "stdout": output,
        }
        if timing_phases is not None:
            result["timing_phases"] = timing_phases
        if time_trace is not None:
            result["time_trace"] = time_trace
        return result
