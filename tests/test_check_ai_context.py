import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts" / "check_ai_context.py"


def test_repository_assistant_context_is_valid() -> None:
    result = subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(ROOT)],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr


def test_broken_local_markdown_link_is_reported(tmp_path: Path) -> None:
    (tmp_path / "AGENTS.md").write_text("[Missing](missing.md)\n", encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(tmp_path)],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 1
    assert "broken Markdown link 'missing.md'" in result.stderr
