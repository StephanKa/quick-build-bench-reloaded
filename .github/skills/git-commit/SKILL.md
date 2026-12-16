---
name: git-commit
description: Draft or validate a commit subject against the selected diff and this repository's local commit-msg hook.
---

# Commit Message

- Inspect the explicitly selected diff; use staged changes when present unless the user specifies otherwise.
- The subject must match `^(feat|doc|bugfix|CI) .+` and describe the actual change.
- Drafting or reviewing does not authorize staging or committing. Only stage/commit when explicitly requested.
- Never amend, push, alter Git configuration, bypass hooks, or repair unrelated hook failures without explicit authorization.

Return the proposed subject and concise justification. This repository does not use Conventional Commit syntax.
