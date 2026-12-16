---
name: bug-fix-regression
description: Reproduce a reported bug, add a focused regression test, fix the cause, and verify the behavior.
---

# Bug Fix and Regression

1. Inspect the exact scope and reproduce the behavior using existing tests or a minimal local check.
2. Identify the root cause; add a focused test that fails for the bug before changing production code.
3. Implement the smallest correction without altering unrelated behavior.
4. Run the focused regression test and relevant suite; run language checks as appropriate.
5. Read the diff and report evidence, results, and remaining uncertainty.

Use Coder for production changes, Tester for test ownership, Verify for checks, and Reviewer for a read-only review when requested. Preserve user changes and do not broaden scope.
