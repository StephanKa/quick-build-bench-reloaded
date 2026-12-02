from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tomllib

TAG_PATTERN = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
ENTRY_PATTERN = re.compile(r"- \S.* \(commit: ([0-9a-f]{40})\)")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def check_preparation(tag: str) -> None:
    if git("rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("Release checks require a complete Git history and all release tags")
    parents = git("rev-list", "--parents", "-n", "1", "HEAD").split()
    if len(parents) != 2 or git("log", "-1", "--format=%s", "HEAD") != f"(doc) prepare {tag} release":
        raise ValueError(f"HEAD must be a non-merge release preparation commit named '(doc) prepare {tag} release'")
    changed = set(git("diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD").splitlines())
    if "CHANGELOG.md" not in changed or not changed <= {"CHANGELOG.md", "pyproject.toml"}:
        raise ValueError("The release preparation commit must change CHANGELOG.md and may only also change pyproject.toml")

    existing_tag = git("tag", "--list", tag)
    if existing_tag and git("rev-parse", f"{tag}^{{commit}}") != parents[0]:
        raise ValueError(f"{tag} already points to a different commit")


def previous_release(version: tuple[int, int]) -> str | None:
    versions = []
    for previous_tag in git("tag", "--merged", "HEAD^").splitlines():
        previous_match = TAG_PATTERN.fullmatch(previous_tag)
        if previous_match:
            versions.append((int(previous_match[1]), int(previous_match[2]), previous_tag))
    previous = max(versions, default=None)
    if previous and version <= previous[:2]:
        raise ValueError(f"Release version must be newer than the previous release {previous[2]}")
    return previous[2] if previous else None


def check_changelog(tag: str, previous: str | None) -> None:
    changelog = git("show", "HEAD:CHANGELOG.md")
    sections = re.split(r"^## (.+)\s*$", changelog, flags=re.MULTILINE)
    matching = [sections[index + 1] for index in range(1, len(sections), 2) if sections[index] == tag]
    if len(matching) != 1:
        raise ValueError(f"CHANGELOG.md must contain exactly one '## {tag}' section")

    entries = []
    for line in matching[0].splitlines():
        if line.startswith("- "):
            entry = ENTRY_PATTERN.fullmatch(line)
            if not entry:
                raise ValueError(f"Invalid release entry; add a description and full commit hash: {line}")
            entries.append(entry[1])
    commits = set(git("rev-list", f"{previous}..HEAD^" if previous else "HEAD^").splitlines())
    missing = commits - set(entries)
    extra = set(entries) - commits
    if missing or extra or len(entries) != len(set(entries)):
        details = []
        if missing:
            details.append("missing commits: " + ", ".join(sorted(missing)))
        if extra:
            details.append("unexpected commits: " + ", ".join(sorted(extra)))
        if len(entries) != len(set(entries)):
            details.append("duplicate commit references")
        raise ValueError("Changelog does not match release history: " + "; ".join(details))
    print(f"{tag}: changelog references all {len(commits)} commits since {previous or 'the beginning'}")


def check_release(tag: str) -> None:
    match = TAG_PATTERN.fullmatch(tag)
    if not match:
        raise ValueError("Release tag must have the format vMAJOR.MINOR, such as v0.1")
    check_preparation(tag)
    version = (int(match[1]), int(match[2]))
    previous = previous_release(version)
    package_version = tomllib.loads(git("show", "HEAD:pyproject.toml"))["project"]["version"]
    expected_version = f"{version[0]}.{version[1]}.0"
    if package_version != expected_version:
        raise ValueError(f"Package version must be {expected_version}, not {package_version}")
    check_changelog(tag, previous)


def main() -> None:
    parser = argparse.ArgumentParser(description="Check a prepared release against its Git history")
    parser.add_argument("tag", help="release tag, for example v0.1")
    args = parser.parse_args()
    try:
        check_release(args.tag)
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        message = exc.stderr.strip() if isinstance(exc, subprocess.CalledProcessError) and exc.stderr else str(exc)
        print(f"Release check failed: {message}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
