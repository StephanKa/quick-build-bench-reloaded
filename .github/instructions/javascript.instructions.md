---
description: "Use for browser JavaScript and JavaScript tests."
applyTo: ["src/quickbench/static/js/**", "tests/*.js", "scripts/*.js"]
---

# JavaScript

- Keep the current browser-native architecture; there is no frontend build step or regular npm dependency set.
- Preserve server-rendered DOM contracts and API payload/result formats. Escape or safely construct untrusted content; do not interpolate untrusted strings into HTML.
- Use Node's built-in test runner for unit tests. Use Playwright only for the documented browser smoke workflow.
- Do not edit vendored CodeMirror files or introduce a framework/dependency without explicit approval.
