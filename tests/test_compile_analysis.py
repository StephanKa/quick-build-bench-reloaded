from __future__ import annotations

import json

import pytest

from quickbench.docker_service.compile_analysis import parse_clang_time_trace, parse_gcc_time_report


def test_parse_gcc_time_report_extracts_wall_time_and_share() -> None:
    report = """
 phase setup                        :   0.01 (  2%)   0.00 (  0%)   0.01 (  1%)  1024k (  1%)
 phase parsing                      :   0.12 ( 20%)   0.04 ( 10%)   0.16 ( 15%)  8192k ( 10%)
 TOTAL                              :   0.60          0.40          1.00        81920k
 """

    assert parse_gcc_time_report(report) == [
        {"phase": "phase setup", "user_seconds": 0.01, "system_seconds": 0.0, "wall_seconds": 0.01, "wall_percent": 1.0},
        {"phase": "phase parsing", "user_seconds": 0.12, "system_seconds": 0.04, "wall_seconds": 0.16, "wall_percent": 15.0},
    ]


def test_parse_gcc_wall_and_ggc_time_report() -> None:
    report = """
Time variable wall GGC
 phase setup : 0.00 ( 1%) 1849k ( 4%)
 phase parsing : 0.22 (46%) 35M (82%)
 phase lang. deferred : 0.06 (12%) 1205k ( 3%)
 TOTAL : 0.48 42M
"""

    assert parse_gcc_time_report(report) == [
        {"phase": "phase setup", "user_seconds": None, "system_seconds": None, "wall_seconds": 0.0, "wall_percent": 1.0},
        {"phase": "phase parsing", "user_seconds": None, "system_seconds": None, "wall_seconds": 0.22, "wall_percent": 46.0},
        {"phase": "phase lang. deferred", "user_seconds": None, "system_seconds": None, "wall_seconds": 0.06, "wall_percent": 12.0},
    ]


def test_gcc_time_report_without_phase_rows_fails_explicitly() -> None:
    with pytest.raises(ValueError, match="No GCC timing phases found"):
        parse_gcc_time_report("Compilation succeeded")


def test_parse_clang_time_trace_preserves_perfetto_json_and_summarizes_totals() -> None:
    trace = {
        "traceEvents": [
            {"name": "Source", "ph": "X", "dur": 400},
            {"name": "Total Frontend", "ph": "X", "dur": 350000, "args": {"count": 42}},
            {"name": "Total ExecuteCompiler", "ph": "X", "dur": 500000},
        ],
        "displayTimeUnit": "ns",
    }

    parsed_trace, phases = parse_clang_time_trace(json.dumps(trace))

    assert parsed_trace == trace
    assert phases == [
        {"phase": "Frontend", "wall_seconds": 0.35, "count": 42},
        {"phase": "ExecuteCompiler", "wall_seconds": 0.5, "count": None},
    ]
