---
name: release-readiness
description: Assess a named release candidate against the repository's changelog, version, history, and release-check requirements without publishing it.
---

# Release Readiness

1. Confirm the requested release tag and target revision; inspect `Contribution.md`, `CHANGELOG.md`, `pyproject.toml`, and release history.
2. Check that the release section, commit references/descriptions, project version, and expected tag format agree.
3. Run `uv run --no-sync python scripts/check_release.py <tag>` only when authorized and prerequisites are present.
4. Report exact evidence, failures, unavailable checks, and manual review needs.

This assessment does not authorize preparing commits, tagging, or pushing.
