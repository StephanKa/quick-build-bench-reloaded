from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "report_quality_tier.py"
JOB_RESULT_ENV_VARS = {
    "app-image": "QUALITY_GATE_APP_IMAGE_RESULT",
    "compiler-matrix": "QUALITY_GATE_COMPILER_MATRIX_RESULT",
    "compiler-images": "QUALITY_GATE_COMPILER_IMAGES_RESULT",
    "test": "QUALITY_GATE_TEST_RESULT",
    "javascript-test": "QUALITY_GATE_JAVASCRIPT_TEST_RESULT",
    "browser-test": "QUALITY_GATE_BROWSER_TEST_RESULT",
    "static-analysis": "QUALITY_GATE_STATIC_ANALYSIS_RESULT",
}


@pytest.mark.parametrize(
    ("results", "expected_tier"),
    [
        ({"test": "failure", "javascript-test": "success"}, "No tier"),
        ({"test": "success", "javascript-test": "success"}, "Bronze"),
        ({"test": "success", "javascript-test": "success", "static-analysis": "success"}, "Silver"),
        (
            {
                "test": "success",
                "javascript-test": "success",
                "static-analysis": "success",
                "browser-test": "success",
                "app-image": "success",
            },
            "Gold",
        ),
        (
            {
                "test": "success",
                "javascript-test": "success",
                "static-analysis": "success",
                "browser-test": "success",
                "app-image": "success",
                "compiler-matrix": "success",
                "compiler-images": "success",
            },
            "Platinum",
        ),
        (
            {
                "test": "success",
                "javascript-test": "success",
                "static-analysis": "success",
                "browser-test": "success",
                "app-image": "success",
                "compiler-matrix": "failure",
                "compiler-images": "success",
            },
            "Gold",
        ),
    ],
)
def test_report_quality_tier(results: dict[str, str], expected_tier: str, tmp_path: Path) -> None:
    summary_path = tmp_path / "summary.md"
    environment = os.environ.copy()
    environment["GITHUB_STEP_SUMMARY"] = str(summary_path)
    environment.update({env_var: results.get(job, "failure") for job, env_var in JOB_RESULT_ENV_VARS.items()})

    result = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, check=False, env=environment)

    assert result.returncode == 0, result.stderr
    assert f"Achieved CI quality tier: {expected_tier}" in result.stdout
    assert summary_path.read_text(encoding="utf-8") == f"## Quality tier: {expected_tier}\n"
