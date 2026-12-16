---
name: execute-plan
description: Implement an explicitly approved repository plan incrementally, preserving existing work and verifying each coherent change.
---

# Execute Plan

Use only when the user explicitly asks to implement an existing plan.

1. Read the approved plan, inspect worktree status and relevant files, and identify any conflict with existing changes.
2. Follow the plan's order and scope. Ask before expanding into public contracts, dependencies, persistence formats, CI/release policy, or external state.
3. Make focused changes using repository conventions; update directly related docs and tests.
4. Run the narrowest relevant tests after each coherent unit, then required broader checks.
5. Review the final diff and report exact changes, commands/results, and anything unavailable.

Do not commit, push, or discard unrelated work. If an approval or prerequisite is missing, stop and explain the blocker.
