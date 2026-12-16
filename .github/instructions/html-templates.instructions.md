---
description: "Use for Jinja templates and styles."
applyTo: ["src/quickbench/templates/**", "src/quickbench/static/css/**"]
---

# HTML templates and CSS

- Preserve the server-rendered Jinja structure and existing page/JavaScript contracts.
- Rely on Jinja autoescaping for ordinary values; do not use `safe` for untrusted input or build HTML from untrusted strings.
- Use semantic HTML, associated labels, keyboard-operable controls, visible focus, and sufficient contrast. Keep responsive behavior consistent with existing pages.
- Validate meaningful UI changes with relevant unit tests and, when available, the Playwright smoke/screenshot workflow.
