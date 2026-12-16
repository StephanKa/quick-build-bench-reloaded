import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / ".github" / "skills" / "quality-scale" / "tools" / "check.py"
EXAMPLE = ROOT / ".github" / "skills" / "quality-scale" / "scorecard.example.json"


def test_example_scorecard_is_valid() -> None:
    result = subprocess.run(
        [sys.executable, str(CHECKER), str(EXAMPLE)],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr


def test_invalid_scorecard_status_fails(tmp_path: Path) -> None:
    scorecard = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    scorecard["rules"]["python-tests"]["status"] = "passed"
    invalid_scorecard = tmp_path / "scorecard.json"
    invalid_scorecard.write_text(json.dumps(scorecard), encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(CHECKER), str(invalid_scorecard)],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 1
    assert "python-tests: status must be one of" in result.stderr
