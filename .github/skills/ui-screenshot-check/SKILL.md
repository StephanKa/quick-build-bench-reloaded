---
name: ui-screenshot-check
description: Verify a browser UI change with the documented Playwright screenshot smoke workflow and a manual accessibility review.
---

# UI Screenshot Check

1. Identify changed pages and confirm Playwright plus Chromium are available; do not install dependencies unless explicitly approved.
2. Run `node scripts/generate_screenshots.js <output-directory>` using a specific temporary/output directory.
3. Inspect screenshots and report visual regressions, missing states, and browser/test failures. Do not infer correctness from screenshots alone.
4. Review semantics, accessible names, keyboard operation, focus, contrast, responsive layout, and status/error communication.

If tooling is unavailable, report it as unavailable and run the relevant Node unit tests instead. Do not change baselines or commit generated screenshots without authorization.
