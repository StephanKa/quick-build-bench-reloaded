---
name: implementation-review
description: Run the explicitly requested, approval-gated implementation and review sequence for an approved feature plan.
---

# Implementation Review

Use only when explicitly requested. This workflow does not itself authorize implementation.

1. Confirm the approved feature plan, implementation authorization, scope, baseline worktree, and check constraints.
2. Preserve a bounded task packet and approved file scope. Stop if requirements, approval, or a material design decision is missing.
3. Assign implementation to Coder, then focused read-only reviews to relevant specialists. Assign tests to Tester and checks to Verify after implementation findings are addressed.
4. Assign Architect a final read-only review of the integrated design after specialist reviews, tests, and checks. If Architect identifies a change, resolve it within scope and rerun affected checks; have Architect review the updated revision.
5. Record exact revisions and evidence for each role. Run only roles actually assigned; do not claim a role reviewed a revision it did not inspect.
6. Return the plan, changes, review findings, checks, and blockers. Do not commit or push.

Ordinary focused implementation does not require this multi-role workflow.
