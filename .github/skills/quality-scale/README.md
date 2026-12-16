# Quality gates and scorecard

## Required CI gates

The `Quality gate` job is the single aggregate status for the automated merge
gates. It succeeds only when all of these CI jobs succeed:

| Gate | Pass criteria |
|---|---|
| Python compatibility | The full pytest suite passes on Python 3.12, 3.13, 3.14, and 3.15. Docker integration tests also pass for the CI-selected GCC and Clang images. |
| Python static analysis | Ruff check, Ruff format check, Black check, mypy, and pylint all pass. |
| JavaScript | The Node.js 24 unit tests pass. |
| Browser smoke | The Playwright/Chromium screenshot smoke workflow completes. |
| Container builds | The application image and every compiler image in the catalogue build successfully. |
| Assistant context and scorecard | The pytest suite validates assistant metadata/links and scorecard schema. |

Coverage reports from the Python 3.15 test job are informational. There is no
minimum coverage percentage gate. Docker integrations run in CI against the
selected compiler images; local Docker tests remain opt-in.

Configure `Quality gate` as a required status check in the repository's GitHub
branch protection or ruleset to enforce it before merge. Workflow YAML cannot
configure that repository setting.

## CI quality tiers

The `Quality gate` job reports the highest tier reached using CI results only:

| Tier | Required successful jobs |
|---|---|
| Bronze | Python test matrix and JavaScript tests |
| Silver | Bronze, plus Python static analysis |
| Gold | Silver, plus browser smoke tests and the application image build |
| Platinum | Gold, plus the full compiler image matrix and its CI Docker integration tests |

If Bronze requirements fail, the report says `No tier`. A lower tier may still
be reported when a higher tier's jobs fail, but any failed required job still
fails the aggregate `Quality gate`. The tier does not include manual reviews.

## Change-specific review gates

These are human review expectations, not automated checks:

- For template, CSS, or UI behavior changes, review semantics, accessible names,
  keyboard operation, focus visibility, contrast, responsive behavior, and
  status/error communication.
- Review changed documentation against the implementation and ensure related
  links and developer commands remain accurate.
- For changes to trust boundaries, request limits, templates that render
  untrusted content, or the execution runner, perform a security review.

Record only reviews that actually occurred. CI passing does not imply
accessibility, security, or documentation review.

## Scorecard

The example scorecard describes the criteria and evidence to record. Its
`todo` statuses are intentionally unverified; do not treat the example as a
quality claim. A scorecard is evidence bookkeeping, not a substitute for CI or
review.

Validate a scorecard with:

```sh
uv run python .github/skills/quality-scale/tools/check.py path/to/scorecard.json
```

The checker validates JSON structure and rule statuses only. It never runs
project commands or independently verifies evidence.
