from __future__ import annotations

import json
import math
import re
from typing import Any

_GCC_PHASE_PATTERN = re.compile(r"^\s*(.+?)\s*:\s*([\d.]+)\s+\(\s*([\d.]+)%\)\s+" r"([\d.]+)\s+\(\s*([\d.]+)%\)\s+([\d.]+)\s+\(\s*([\d.]+)%\)")
_GCC_WALL_PHASE_PATTERN = re.compile(r"^\s*(.+?)\s*:\s*([\d.]+)\s+\(\s*([\d.]+)%\)\s+[\d.]+[kKmM]?\s+\(\s*[\d.]+%\)")


def parse_gcc_time_report(report: str) -> list[dict[str, Any]]:
    phases = []
    for line in report.splitlines():
        match = _GCC_PHASE_PATTERN.match(line)
        if match is not None:
            phase, user_seconds, _user_percent, system_seconds, _system_percent, wall_seconds, wall_percent = match.groups()
            phases.append(
                {
                    "phase": phase.strip(),
                    "user_seconds": float(user_seconds),
                    "system_seconds": float(system_seconds),
                    "wall_seconds": float(wall_seconds),
                    "wall_percent": float(wall_percent),
                }
            )
            continue
        match = _GCC_WALL_PHASE_PATTERN.match(line)
        if match is not None:
            phase, wall_seconds, wall_percent = match.groups()
            phases.append(
                {
                    "phase": phase.strip(),
                    "user_seconds": None,
                    "system_seconds": None,
                    "wall_seconds": float(wall_seconds),
                    "wall_percent": float(wall_percent),
                }
            )
    if not phases:
        raise ValueError("No GCC timing phases found")
    return phases


def parse_clang_time_trace(text: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    try:
        trace = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Clang emitted invalid time-trace JSON: {exc}") from exc
    if not isinstance(trace, dict) or not isinstance(trace.get("traceEvents"), list):
        raise ValueError("Clang time trace does not contain a traceEvents array")

    phases = []
    for event in trace["traceEvents"]:
        if not isinstance(event, dict) or event.get("ph") != "X":
            continue
        name = event.get("name")
        duration = event.get("dur")
        if not isinstance(name, str) or not name.startswith("Total ") or isinstance(duration, bool) or not isinstance(duration, (int, float)):
            continue
        if not math.isfinite(duration) or duration < 0:
            continue
        count = event.get("args", {}).get("count") if isinstance(event.get("args"), dict) else None
        phases.append(
            {
                "phase": name.removeprefix("Total "),
                "wall_seconds": duration / 1_000_000,
                "count": count if isinstance(count, int) and not isinstance(count, bool) else None,
            }
        )
    if not phases:
        raise ValueError("Clang time trace contains no aggregate timing phases")
    return trace, phases
