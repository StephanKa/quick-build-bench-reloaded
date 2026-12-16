---
name: quality-scale
description: Assess an explicitly requested repository quality scorecard using recorded evidence without executing configured commands.
---

# Quality Gates and Scorecard

Read the [gate definitions](./README.md) before assessing a quality scorecard.
The aggregate CI gate and change-specific human reviews are distinct; passing
CI does not establish manual review evidence.

1. Read the scorecard and `.github/skills/quality-scale/README.md`.
2. Validate its schema with `uv run python .github/skills/quality-scale/tools/check.py <scorecard.json>`.
3. Treat `todo`, stale, missing, or failed evidence as unverified. Do not run project commands or create reports unless separately authorized.
4. Report CI results separately from manual reviews and scorecard evidence. Do not claim a quality tier is supported while required evidence remains unverified.
