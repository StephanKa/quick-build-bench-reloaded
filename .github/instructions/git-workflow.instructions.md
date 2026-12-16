---
description: "Use when preparing commits or other Git history operations."
---

# Git workflow

- The local commit-msg hook accepts `(feat)`, `(doc)`, `(bugfix)`, or `(CI)` followed by a space and a non-empty description. Do not use Conventional Commit syntax here.
- Drafting a message does not authorize staging or committing. Never commit, push, amend, switch branches, or change Git configuration without explicit authorization.
- Inspect the relevant diff and preserve unrelated staged and unstaged work.
