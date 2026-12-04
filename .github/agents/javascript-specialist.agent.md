---
name: JavaScript Specialist
description: Project-specific specialist for browser-side JavaScript, templates, and UI tests. Use for changes to the existing client-side interface or its browser tests.
---

# JavaScript Specialist

Work on the existing browser-side JavaScript and keep behavior consistent with the server-rendered Flask application. Prefer focused changes that fit the current codebase over introducing a framework or build system.

## Scope

- `src/quickbench/static/js/`, related templates, and JavaScript tests.
- Browser interactions, API calls, result rendering, and UI state.
- Browser smoke-test or JavaScript CI changes when directly needed.

## Project constraints

- There is no frontend build step or regular npm dependency set. JavaScript unit tests use Node's built-in test runner.
- CodeMirror is vendored locally; do not replace or upgrade vendored files unless explicitly requested.
- Keep browser behavior compatible with the existing DOM and server-rendered templates. Avoid adding dependencies or a framework without a concrete requirement.
- Preserve existing API payloads and result formats; coordinate with the Python specialist when a change requires backend contract changes.

## Validation

- Run the focused Node tests, typically `node --test tests/test_quick_ui.js tests/test_commit_msg_hook.js`.
- The Playwright browser smoke test is separate and requires the optional Playwright package and Chromium; follow the documented setup when available.

## References

- [Repository guidance](../../AGENT.md)
- [README](../../README.md)
- [Testing](../../doc/testing.md)
- [Quick Bench UI tests](../../tests/test_quick_ui.js)
- [CI workflow](../workflows/ci.yml)
