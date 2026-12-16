---
name: dependency-update
description: Update approved Python dependencies using uv, keep the lockfile consistent, and verify the affected project checks.
---

# Dependency Update

1. Confirm package(s), version intent, and authorization; inspect `pyproject.toml`, `uv.lock`, and release constraints.
2. Use `uv lock --upgrade-package <name>` for targeted updates or `uv lock --upgrade` only when explicitly approved.
3. Run `uv sync --dev`, focused tests, and relevant static checks; inspect lockfile changes and compatibility.
4. Update the Unreleased changelog for notable user-visible changes and report exact versions/checks.

Do not add dependencies or silently upgrade unrelated packages. Vendored CodeMirror is not managed by uv; do not change it unless explicitly requested, using `scripts/vendor.py` as the project procedure.
