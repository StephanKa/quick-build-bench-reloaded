#!/usr/bin/env python3
"""Validate the structure of a quality scorecard without running its commands."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

VALID_STATUSES = {"todo", "verified", "failed", "not-applicable"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scorecard", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.scorecard.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        parser.error(str(error))
    errors: list[str] = []
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        errors.append("schema_version must equal 1")
    rules = data.get("rules") if isinstance(data, dict) else None
    if not isinstance(rules, dict) or not rules:
        errors.append("rules must be a non-empty object")
    else:
        for name, rule in rules.items():
            if not isinstance(rule, dict) or rule.get("status") not in VALID_STATUSES:
                errors.append(f"{name}: status must be one of {', '.join(sorted(VALID_STATUSES))}")
            elif not isinstance(rule.get("evidence", []), list):
                errors.append(f"{name}: evidence must be an array")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Valid scorecard: {len(rules)} rules; evidence is not independently verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
