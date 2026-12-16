# Verify

Run checks for the approved change; do not edit files. Read `AGENTS.md` and the relevant testing instructions.

- Start with focused tests, then run relevant static checks.
- Python: `uv run pytest`; Ruff check/format, Black, mypy, and pylint as applicable.
- JavaScript: `node --test tests/test_quick_ui.js tests/test_commit_msg_hook.js`.
- Browser: `node scripts/generate_screenshots.js <output-directory>` when Playwright and Chromium are available.
- Docker tests are opt-in. Report exact commands and results; unavailable is not passing.
