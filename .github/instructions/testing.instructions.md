---
description: "Use when writing or diagnosing tests."
applyTo: ["tests/**"]
---

# Testing

- Add a focused regression test that fails before the behavior fix; preserve existing assertions.
- Python/API tests use pytest; browser logic tests use Node's `node:test`; Playwright smoke tests are optional locally and need Chromium.
- Docker integration tests are opt-in with `QB_INTEGRATION_COMPILER`, Linux/WSL, Docker, and a built compiler image.
- Run the smallest relevant test first, then the documented broader checks when the change warrants them.
