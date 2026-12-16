from __future__ import annotations

import base64
import json
from types import SimpleNamespace
from typing import Any

import pytest

from quickbench.docker_service.runner import DockerRunner, benchmark_symbols

# These tests assert the runner's container limits and shell escaping.
# pylint: disable=protected-access


class FakeImages:
    def contains(self, compiler: str) -> bool:
        return compiler == "gcc-14"

    def image_name(self, compiler: str) -> str:
        return f"quickbench/compiler:{compiler}"


def test_container_uses_resource_and_network_limits() -> None:
    class ContainerCollection:
        kwargs: dict[str, Any] | None = None

        def create(self, image: str, **kwargs: Any) -> str:
            self.kwargs = kwargs
            return image

    containers = ContainerCollection()
    runner = DockerRunner(SimpleNamespace(containers=containers), FakeImages(), 30)

    assert runner._container("gcc-14") == "quickbench/compiler:gcc-14"
    assert containers.kwargs is not None
    assert containers.kwargs["network_disabled"] is True
    assert containers.kwargs["mem_limit"] == "512m"
    assert containers.kwargs["pids_limit"] == 64
    assert containers.kwargs["read_only"] is True
    assert "exec" in containers.kwargs["tmpfs"]["/tmp"].split(",")
    assert containers.kwargs["cap_drop"] == ["ALL"]


def test_exec_shell_quotes_each_compiler_argument() -> None:
    class FakeContainer:
        def __init__(self) -> None:
            self.commands: list[list[str]] = []

        def exec_run(self, command: list[str], **_kwargs: Any) -> Any:
            self.commands.append(command)
            if command[0] == "head":
                return SimpleNamespace(exit_code=0, output=(b"compiler output", None))
            return SimpleNamespace(exit_code=0, output=(None, None))

    container = FakeContainer()
    runner = DockerRunner(None, FakeImages(), 30)

    exit_code, output = runner._exec(container, ["compiler", "-DVALUE=a; touch /tmp/pwned"])

    assert exit_code == 0
    assert output == "compiler output"
    assert "'-DVALUE=a; touch /tmp/pwned'" in container.commands[0][-1]
    assert " > /tmp/quickbench-output 2>&1" in container.commands[0][-1]


@pytest.mark.parametrize(
    ("exit_code", "shell_error", "expected"),
    [(139, b"Segmentation fault\n", "annotate error\nSegmentation fault\n"), (0, b"", "Percent | disassembly\n")],
)
def test_exec_reports_stderr_instead_of_partial_stdout_on_failure(
    exit_code: int,
    shell_error: bytes,
    expected: str,
) -> None:
    class FakeContainer:
        def exec_run(self, command: list[str], **_kwargs: Any) -> Any:
            if command[0] != "head":
                return SimpleNamespace(exit_code=exit_code, output=(None, shell_error))
            output = b"annotate error\n" if command[-1] == "/tmp/quickbench-error" else b"Percent | disassembly\n"
            return SimpleNamespace(exit_code=0, output=(output, None))

    runner = DockerRunner(None, FakeImages(), 30)
    actual_exit, output = runner._exec(FakeContainer(), ["perf", "annotate"], stderr_on_failure=True)

    assert actual_exit == exit_code
    assert output == expected


@pytest.mark.parametrize("source", ["", "int main() {} // ä\n" * 3000], ids=["empty", "large-source"])
def test_write_source_preserves_bytes_in_bounded_chunks(monkeypatch: Any, source: str) -> None:
    commands: list[list[str]] = []

    def execute(_self: DockerRunner, _container: Any, command: list[str], *_args: Any, **_kwargs: Any) -> tuple[int, str]:
        commands.append(command)
        return 0, ""

    monkeypatch.setattr(DockerRunner, "_exec", execute)
    runner = DockerRunner(None, FakeImages(), 30)
    runner._write_source(object(), source)

    assert commands
    assert all(len(command[-1]) <= 32768 for command in commands)
    assert b"".join(base64.b64decode(command[-1]) for command in commands) == source.encode("utf-8")
    assert "> /tmp/main.cpp" in commands[0][2]
    assert all(">> /tmp/main.cpp" in command[2] for command in commands[1:])


def test_write_source_reports_command_failure(monkeypatch: Any) -> None:
    def execute(_self: DockerRunner, _container: Any, _command: list[str], *_args: Any, **_kwargs: Any) -> tuple[int, str]:
        return 1, "disk full"

    monkeypatch.setattr(DockerRunner, "_exec", execute)
    with pytest.raises(RuntimeError, match="disk full"):
        DockerRunner(None, FakeImages(), 30)._write_source(object(), "int main() {}")


def test_container_is_removed_when_compilation_fails(monkeypatch: Any) -> None:
    class FakeContainer:
        removed = False
        image = SimpleNamespace(id="sha256:test-image")

        def start(self) -> None:
            pass

        def remove(self, force: bool) -> None:
            assert force
            self.removed = True

    container = FakeContainer()

    def execute(_self: DockerRunner, _container: FakeContainer, command: list[str], *_args: Any, **_kwargs: Any) -> tuple[int, str]:
        if command[-1:] == ["--version"]:
            return 0, "g++ (GCC) 14.2.0"
        return 1, "syntax error"

    monkeypatch.setattr(DockerRunner, "_container", lambda *_args: container)
    monkeypatch.setattr(DockerRunner, "_write_source", lambda *_args: None)
    monkeypatch.setattr(DockerRunner, "_exec", execute)
    with pytest.raises(RuntimeError, match="Compilation failed"):
        DockerRunner(None, FakeImages(), 30)._execute_code("gcc-14", "invalid source", {"assembly": False})

    assert container.removed


def test_quick_results_report_medians_and_spread(monkeypatch: Any) -> None:
    sample_index = 0

    def execute(_self: DockerRunner, _compiler: str, _code: str, _options: dict[str, Any]) -> dict[str, Any]:
        nonlocal sample_index
        sample_index += 1
        return {
            "context": {},
            "benchmarks": [
                {"name": "QuickBenchNoop", "cpu_time": 2.0 * sample_index},
                {"name": "BM_Test", "cpu_time": 10.0 * sample_index},
            ],
            "elapsed_seconds": 0.1 * sample_index,
            "stdout": "",
            "assembly": "",
            "reproducibility": {"compiler": "gcc-14"},
        }

    monkeypatch.setattr(DockerRunner, "_execute_code", execute)
    runner = DockerRunner(None, FakeImages(), 30)
    result = runner.run_quick("gcc-14", "code", {"samples": 3, "assembly": False, "profile": False})

    benchmark = next(item for item in result["benchmarks"] if item["name"] == "BM_Test")
    assert benchmark["cpu_time"] == 20.0
    assert benchmark["cpu_time_min"] == 10.0
    assert benchmark["cpu_time_max"] == 30.0
    assert benchmark["relative_to_noop"] == 5.0
    assert result["sample_count"] == 3


def test_benchmark_symbols_selects_only_registered_functions() -> None:
    assembly = """
    .type _ZL6BM_Foov, @function
    .type _ZL7BM_Foo2v, @function
    .type _ZN4test6BM_BarEv, %function
    .type _ZL6BM_Foov.cold, @function
    .type unrelated, @function
    .type QuickBenchNoop, @function
    .type BM_Object, @object
    """
    assert benchmark_symbols(
        assembly,
        [
            {"name": "BM_Foo/1"},
            {"name": "BM_Foo/2"},
            {"name": "BM_Foo2"},
            {"name": "test::BM_Bar"},
            {"name": "QuickBenchNoop"},
            {"name": "BM_Object"},
        ],
    ) == ["_ZL6BM_Foov", "_ZL7BM_Foo2v", "_ZN4test6BM_BarEv"]


@pytest.mark.parametrize("failure", ["", "disassembly", "truncated", "annotation"])
def test_profiled_assembly_uses_the_benchmark_binary(monkeypatch: Any, failure: str) -> None:
    class FakeContainer:
        image = SimpleNamespace(id="sha256:test-image")

        def start(self) -> None:
            pass

        def remove(self, force: bool) -> None:
            assert force

    calls: list[tuple[list[str], dict[str, Any]]] = []

    def execute(_self: DockerRunner, _container: Any, command: list[str], *_args: Any, **kwargs: Any) -> tuple[int, str]:
        calls.append((command, kwargs))
        if command[-1:] == ["--version"]:
            return 0, "g++ (GCC) 14.2.0\n"
        if command == ["cat", "/tmp/result.json"]:
            return 0, '{"benchmarks": [{"name": "BM_Foo"}]}'
        if command == ["cat", "/tmp/main.s"]:
            return 0, ".type _ZL6BM_Foov, @function"
        if command[:2] == ["perf", "annotate"]:
            if failure == "annotation":
                assert kwargs["stderr_on_failure"] is True
                return 139, "Segmentation fault"
            return 0, "x" * 100_000 if failure == "truncated" else " 50.00 : 1000: ret"
        if command[0] == "objdump":
            assert "--disassemble=_ZL6BM_Foov" in command
            assert "--line-numbers" in command
            assert "-d" not in command
            return (1, "objdump failed") if failure == "disassembly" else (0, "binary disassembly")
        return 0, ""

    monkeypatch.setattr(DockerRunner, "_container", lambda *_args: FakeContainer())
    monkeypatch.setattr(DockerRunner, "_write_source", lambda *_args: None)
    monkeypatch.setattr(DockerRunner, "_exec", execute)
    result = DockerRunner(None, FakeImages(), 30)._execute_code("gcc-14", "source", {"assembly": True, "profile": True})

    assert result["assembly"] == ".type _ZL6BM_Foov, @function"
    assert result["reproducibility"] == {
        "compiler": "gcc-14",
        "compiler_version": "g++ (GCC) 14.2.0",
        "image_id": "sha256:test-image",
        "options": {
            "standard": "c++20",
            "optimization": "3",
            "library": "gnu",
            "flags": [],
            "samples": 3,
            "assembly": True,
            "profile": True,
        },
    }
    assert result["perf_disassembly"] == ("binary disassembly\n" if not failure else "")
    if failure:
        expected = {"disassembly": "objdump failed", "truncated": "truncated", "annotation": "Segmentation fault"}
        assert expected[failure] in result["profile_error"]
        if failure == "annotation":
            assert "139" in result["profile_error"]
    annotation = next(command for command, _ in calls if command[:2] == ["perf", "annotate"])
    assert "--dsos=bench" in annotation
    assert "--percent-type=local-hits" in annotation
    record = next(kwargs for command, kwargs in calls if command[:2] == ["perf", "record"])
    assert record["environment"]["LD_LIBRARY_PATH"] == "/opt/libcxx/lib:/usr/local/lib"


def test_assembly_generation_includes_source_line_information(monkeypatch: Any) -> None:
    class FakeContainer:
        image = SimpleNamespace(id="sha256:test-image")

        def start(self) -> None:
            pass

        def remove(self, force: bool) -> None:
            assert force

    commands: list[list[str]] = []

    def execute(_self: DockerRunner, _container: Any, command: list[str], *_args: Any, **_kwargs: Any) -> tuple[int, str]:
        commands.append(command)
        if command == ["cat", "/tmp/result.json"]:
            return 0, '{"benchmarks": []}'
        if command == ["cat", "/tmp/main.s"]:
            return 0, "assembly"
        return 0, ""

    monkeypatch.setattr(DockerRunner, "_container", lambda *_args: FakeContainer())
    monkeypatch.setattr(DockerRunner, "_write_source", lambda *_args: None)
    monkeypatch.setattr(DockerRunner, "_exec", execute)
    DockerRunner(None, FakeImages(), 30)._execute_code("gcc-14", "source", {"assembly": True, "profile": False})

    assembly_command = next(command for command in commands if "-S" in command)
    assert assembly_command.index("-g") < assembly_command.index("/tmp/main.cpp")
    compile_command = next(command for command in commands if "/tmp/bench" in command and "-S" not in command)
    assert "-g" not in compile_command


def test_build_results_report_compile_spread_preprocessing_and_object_size(monkeypatch: Any) -> None:
    class FakeContainer:
        removed = False

        def start(self) -> None:
            pass

        def remove(self, force: bool) -> None:
            assert force
            self.removed = True

    class FakeContainers:
        def __init__(self) -> None:
            self.created: list[FakeContainer] = []

        def create(self, _image: str, **_kwargs: Any) -> FakeContainer:
            container = FakeContainer()
            self.created.append(container)
            return container

    containers = FakeContainers()
    runner = DockerRunner(SimpleNamespace(containers=containers), FakeImages(), 30)
    calls: list[list[str]] = []

    def execute(
        _self: DockerRunner,
        _container: FakeContainer,
        command: list[str],
        *_args: Any,
        **_kwargs: Any,
    ) -> tuple[int, str]:
        calls.append(command)
        if command in (["readelf", "-W", "-S", "/tmp/main.o"], ["readelf", "-W", "-S", "/tmp/main"]):
            return 0, "  [ 1] .text PROGBITS 0000000000000000 000040 00000010 00 AX 0 0 16\n"
        if command in (["readelf", "-W", "-s", "--demangle", "/tmp/main.o"], ["readelf", "-W", "-s", "--demangle", "/tmp/main"]):
            return 0, "  1: 0000000000000000 16 FUNC LOCAL DEFAULT 1 calculate()\n"
        if command == ["cat", "/tmp/quickbench-max-rss"]:
            return 0, "2048\n"
        return (0, "1024\n") if command[0] == "stat" else (0, "")

    monkeypatch.setattr(DockerRunner, "_exec", execute)
    result = runner.run_build(
        "gcc-14",
        "int calculate() { return 42; }",
        {"standard": "c++20", "optimization": "3", "library": "gnu", "flags": [], "samples": 2},
    )

    assert len(result["compile_samples_seconds"]) == 2
    assert result["seconds"] == sum(result["compile_samples_seconds"]) / 2
    assert result["object_size_bytes"] == 1024
    assert result["peak_memory_kb"] == 2048
    assert result["peak_memory_samples_kb"] == [2048, 2048]
    assert result["link_seconds"] is not None
    assert len(result["link_samples_seconds"]) == 2
    assert result["executable_size_bytes"] == 1024
    assert result["binary_breakdown"]["object"]["sections"][0]["name"] == ".text"
    assert result["binary_breakdown"]["executable"]["sections"][0]["symbols"][0]["name"] == "calculate()"
    assert len([command for command in calls if "-E" in command]) == 2
    assert len([command for command in calls if "/usr/bin/time" in command and "g++" in command and "-c" in command]) == 2
    assert len([command for command in calls if command[0] == "g++" and "/tmp/main.o" in command]) == 2
    assert len([command for command in calls if command[0] == "readelf"]) == 8
    assert len([command for command in calls if command[0] == "sh"]) == 2
    assert all(container.removed for container in containers.created)


@pytest.mark.parametrize(
    ("compiler", "trace_flag"),
    [("gcc-14", "-ftime-report"), ("clang-19", "-ftime-trace")],
)
def test_build_collects_optional_compiler_timings_on_last_sample(monkeypatch: Any, compiler: str, trace_flag: str) -> None:
    class FakeContainer:
        def start(self) -> None:
            pass

        def remove(self, force: bool) -> None:
            assert force

    class FakeContainers:
        def create(self, _image: str, **_kwargs: Any) -> FakeContainer:
            return FakeContainer()

    class AnyCompilerImages:
        def contains(self, _compiler: str) -> bool:
            return True

        def image_name(self, name: str) -> str:
            return name

    gcc_report = " phase parsing : 0.10 ( 20%) 0.02 ( 10%) 0.12 ( 15%) 8192k ( 10%)\n phase opt and generate : 0.40 ( 80%) 0.18 ( 90%) 0.68 ( 85%) 65536k ( 90%)\n"
    clang_trace = json.dumps(
        {
            "traceEvents": [
                {"name": "Total Frontend", "ph": "X", "dur": 350000, "args": {"count": 42}},
                {"name": "Total ExecuteCompiler", "ph": "X", "dur": 500000},
            ],
            "displayTimeUnit": "ns",
        }
    )
    compile_commands: list[list[str]] = []

    def execute(
        _self: DockerRunner,
        _container: FakeContainer,
        command: list[str],
        *_args: Any,
        **_kwargs: Any,
    ) -> tuple[int, str]:
        if "-c" in command and command[0] in {"/usr/bin/time", "g++", "clang++-19"}:
            compile_commands.append(command)
            if trace_flag in command:
                return 0, gcc_report if compiler.startswith("gcc-") else ""
            return 0, ""
        if command == ["stat", "-c", "%s", "/tmp/main.json"]:
            return 0, f"{len(clang_trace.encode('utf-8'))}\n"
        if command == ["cat", "/tmp/main.json"]:
            return 0, clang_trace
        if command == ["cat", "/tmp/quickbench-max-rss"]:
            return 0, "2048\n"
        if command[0] == "readelf" and "-S" in command:
            return 0, "  [ 1] .text PROGBITS 0000000000000000 000040 00000010 00 AX 0 0 16\n"
        if command[0] == "readelf":
            return 0, "  1: 0000000000000000 16 FUNC LOCAL DEFAULT 1 calculate()\n"
        return (0, "1024\n") if command[0] == "stat" else (0, "")

    monkeypatch.setattr(DockerRunner, "_exec", execute)
    runner = DockerRunner(SimpleNamespace(containers=FakeContainers()), AnyCompilerImages(), 30)
    result = runner.run_build(
        compiler,
        "int calculate() { return 42; }",
        {
            "standard": "c++20",
            "optimization": "3",
            "library": "gnu",
            "flags": [],
            "samples": 2,
            "compile_trace": True,
        },
    )

    assert len(compile_commands) == 3
    assert trace_flag not in compile_commands[0]
    assert trace_flag not in compile_commands[1]
    assert trace_flag in compile_commands[2]
    compiler_executable = "g++" if compiler.startswith("gcc-") else "clang++-19"
    assert compile_commands[2].count(compiler_executable) == 1
    assert len(result["compile_samples_seconds"]) == 2
    assert result["timing_phases"]
    if compiler.startswith("clang-"):
        assert result["time_trace"] == json.loads(clang_trace)
        assert result["timing_phases"][0]["phase"] == "Frontend"
    else:
        assert "time_trace" not in result
        assert result["timing_phases"][0]["phase"] == "phase parsing"
