from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_release.py"


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True, encoding="utf-8")
    return result.stdout.strip()


def commit(repo: Path, subject: str) -> str:
    git(repo, "add", ".")
    git(repo, "-c", "commit.gpgsign=false", "commit", "-m", subject)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture(name="repo")
def release_repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.name", "Release Test")
    git(tmp_path, "config", "user.email", "release-test@example.invalid")
    git(tmp_path, "config", "core.hooksPath", str(tmp_path / "no-hooks"))
    (tmp_path / "pyproject.toml").write_text('[project]\nversion = "0.1.0"\n', encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n\n## Unreleased\n", encoding="utf-8")
    commit(tmp_path, "Initial commit")
    (tmp_path / "feature.txt").write_text("feature", encoding="utf-8")
    commit(tmp_path, "(feat) add feature")
    return tmp_path


def prepare(repo: Path, tag: str, entries: list[str], extra: str = "") -> None:
    bullets = "".join(f"- Describe the change (commit: {entry})\n" for entry in entries)
    (repo / "CHANGELOG.md").write_text(f"# Changelog\n\n## Unreleased\n\n## {tag}\n\n{bullets}{extra}", encoding="utf-8")
    commit(repo, f"(doc) prepare {tag} release")


def check(repo: Path, tag: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(SCRIPT), tag], cwd=repo, capture_output=True, text=True, encoding="utf-8", check=False)


def test_release_covers_full_history_and_accepts_annotated_tag(repo: Path) -> None:
    commits = git(repo, "rev-list", "HEAD").splitlines()
    prepare(repo, "v0.1", commits)
    assert check(repo, "v0.1").returncode == 0
    git(repo, "tag", "-a", "v0.1", "-m", "Release v0.1")
    assert check(repo, "v0.1").returncode == 0


def test_release_rejects_missing_extra_and_duplicate_references(repo: Path) -> None:
    commits = git(repo, "rev-list", "HEAD").splitlines()
    prepare(repo, "v0.1", [commits[0], commits[0], "0" * 40])
    result = check(repo, "v0.1")
    assert result.returncode != 0
    assert "missing commits" in result.stderr
    assert "unexpected commits" in result.stderr
    assert "duplicate commit references" in result.stderr


def test_references_in_another_section_do_not_count(repo: Path) -> None:
    commits = git(repo, "rev-list", "HEAD").splitlines()
    prepare(repo, "v0.1", [commits[0]], f"\n## Unreleased\n\n- Other (commit: {commits[1]})\n")
    assert "missing commits" in check(repo, "v0.1").stderr


def test_release_rejects_an_unreferenced_entry(repo: Path) -> None:
    prepare(repo, "v0.1", git(repo, "rev-list", "HEAD").splitlines(), "- An unreferenced change\n")
    assert "Invalid release entry" in check(repo, "v0.1").stderr


def test_release_rejects_invalid_tag_and_package_version(repo: Path) -> None:
    prepare(repo, "v0.2", git(repo, "rev-list", "HEAD").splitlines())
    assert "format vMAJOR.MINOR" in check(repo, "v0.2.0").stderr
    assert "Package version must be 0.2.0" in check(repo, "v0.2").stderr


def test_release_prep_cannot_hide_other_changes(repo: Path) -> None:
    (repo / "feature.txt").write_text("hidden change", encoding="utf-8")
    prepare(repo, "v0.1", git(repo, "rev-list", "HEAD").splitlines())
    assert "may only also change pyproject.toml" in check(repo, "v0.1").stderr


def test_next_release_only_requires_commits_since_previous_tag(repo: Path) -> None:
    prepare(repo, "v0.1", git(repo, "rev-list", "HEAD").splitlines())
    git(repo, "tag", "-a", "v0.1", "-m", "Release v0.1")
    (repo / "feature.txt").write_text("new feature", encoding="utf-8")
    feature = commit(repo, "(feat) add another feature")
    (repo / "pyproject.toml").write_text('[project]\nversion = "0.2.0"\n', encoding="utf-8")
    prepare(repo, "v0.2", [feature])
    result = check(repo, "v0.2")
    assert result.returncode == 0, result.stderr


def test_release_rejects_a_tag_pointing_to_another_commit(repo: Path) -> None:
    git(repo, "tag", "v0.1")
    prepare(repo, "v0.1", git(repo, "rev-list", "HEAD").splitlines())
    assert "already points to a different commit" in check(repo, "v0.1").stderr


def test_release_rejects_shallow_history(repo: Path) -> None:
    prepare(repo, "v0.1", git(repo, "rev-list", "HEAD").splitlines())
    clone = repo / "shallow"
    git(repo, "clone", "--depth=1", repo.as_uri(), str(clone))
    assert "complete Git history" in check(clone, "v0.1").stderr


def test_release_includes_merge_commits(repo: Path) -> None:
    git(repo, "checkout", "-b", "feature")
    (repo / "branch.txt").write_text("branch", encoding="utf-8")
    commit(repo, "(feat) add branch feature")
    git(repo, "checkout", "-")
    git(repo, "merge", "--no-ff", "feature", "-m", "(feat) merge branch")
    commits = git(repo, "rev-list", "HEAD").splitlines()
    prepare(repo, "v0.1", commits)
    result = check(repo, "v0.1")
    assert result.returncode == 0, result.stderr
