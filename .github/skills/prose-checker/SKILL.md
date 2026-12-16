---
name: prose-checker
description: Optionally check Markdown prose with Vale and Hunspell when those tools and the repository configuration are available.
---

# Prose Check

This is an optional, read-only Markdown check. It requires external Vale and Hunspell executables; the repository does not install them.

1. Run `uv run python .github/skills/prose-checker/tools/check.py <file.md>` from the repository root.
2. Read each tool's availability and exit status; missing tools are unavailable, not passes.
3. Treat style/density indications as advisory and preserve technical accuracy.
4. Report the checked file, command, tool statuses, and findings. Do not modify the source during review.
