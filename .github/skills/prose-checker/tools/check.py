#!/usr/bin/env python3
"""Run optional prose tools against Markdown without installing dependencies."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="Markdown file to check")
    parser.add_argument("--config", type=Path, default=Path(".github/skills/prose-checker/config/vale.ini"))
    args = parser.parse_args()
    if not args.file.is_file():
        parser.error(f"not a file: {args.file}")

    tools: dict[str, dict[str, object]] = {}
    vale = shutil.which("vale")
    if vale is None:
        tools["vale"] = {"status": "unavailable", "message": "vale executable not found"}
    else:
        result = subprocess.run(
            [vale, "--config", str(args.config), str(args.file)],
            check=False,
            capture_output=True,
            text=True,
        )
        status = "passed" if result.returncode == 0 else "findings" if result.returncode == 1 else "failed"
        tools["vale"] = {"status": status, "exit_code": result.returncode, "output": result.stdout + result.stderr}

    hunspell = shutil.which("hunspell")
    if hunspell is None:
        tools["hunspell"] = {"status": "unavailable", "message": "hunspell executable not found"}
    else:
        result = subprocess.run([hunspell, "-a", str(args.file)], check=False, capture_output=True, text=True)
        has_findings = any(line.startswith(("&", "#", "?")) for line in result.stdout.splitlines())
        status = "findings" if has_findings else "passed" if result.returncode == 0 else "failed"
        tools["hunspell"] = {"status": status, "exit_code": result.returncode, "output": result.stdout + result.stderr}

    print(json.dumps({"file": str(args.file), "tools": tools}, indent=2))
    return 0 if all(tool["status"] in {"passed", "unavailable"} for tool in tools.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
