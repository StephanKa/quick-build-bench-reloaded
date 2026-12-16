"""Report the highest CI quality tier supported by successful workflow jobs."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from pathlib import Path

TIER_REQUIREMENTS = (
    ("Bronze", ("test", "javascript-test")),
    ("Silver", ("test", "javascript-test", "static-analysis")),
    ("Gold", ("test", "javascript-test", "static-analysis", "browser-test", "app-image")),
    (
        "Platinum",
        ("test", "javascript-test", "static-analysis", "browser-test", "app-image", "compiler-matrix", "compiler-images"),
    ),
)

JOB_RESULT_ENV_VARS = {
    "app-image": "QUALITY_GATE_APP_IMAGE_RESULT",
    "compiler-matrix": "QUALITY_GATE_COMPILER_MATRIX_RESULT",
    "compiler-images": "QUALITY_GATE_COMPILER_IMAGES_RESULT",
    "test": "QUALITY_GATE_TEST_RESULT",
    "javascript-test": "QUALITY_GATE_JAVASCRIPT_TEST_RESULT",
    "browser-test": "QUALITY_GATE_BROWSER_TEST_RESULT",
    "static-analysis": "QUALITY_GATE_STATIC_ANALYSIS_RESULT",
}


def determine_quality_tier(results: Mapping[str, str]) -> str:
    """Return the highest tier whose required CI jobs all succeeded."""
    achieved_tier = "No tier"
    for tier, required_jobs in TIER_REQUIREMENTS:
        if not all(results.get(job) == "success" for job in required_jobs):
            break
        achieved_tier = tier
    return achieved_tier


def main() -> None:
    try:
        results = {job: os.environ[environment_variable] for job, environment_variable in JOB_RESULT_ENV_VARS.items()}
        summary_path = Path(os.environ["GITHUB_STEP_SUMMARY"])
    except KeyError as error:
        print(f"Quality tier report is missing environment variable {error.args[0]}", file=sys.stderr)
        raise SystemExit(1) from error

    tier = determine_quality_tier(results)
    try:
        with summary_path.open("a", encoding="utf-8") as summary:
            summary.write(f"## Quality tier: {tier}\n")
    except OSError as error:
        print(f"Could not write quality tier summary: {error}", file=sys.stderr)
        raise SystemExit(1) from error
    print(f"Achieved CI quality tier: {tier}")


if __name__ == "__main__":
    main()
