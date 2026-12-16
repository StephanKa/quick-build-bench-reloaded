---
name: flask-route-change
description: Implement or plan a Flask route/API change end to end across blueprint, service, persistence, rendered UI, tests, and documentation as applicable.
---

# Flask Route Change

1. Trace the existing blueprint, service, persistence, template/JS callers, tests, and docs for the route.
2. Preserve existing request/response shapes, status/error behavior, SQLite transaction/WAL behavior, and authorization/rate limits unless a contract change is approved.
3. Make the smallest coordinated change at the established layers; avoid putting business logic in route handlers.
4. Add focused pytest coverage and update Node UI tests when browser behavior changes.
5. Run focused tests, relevant Python checks, and the browser smoke workflow when available; update docs/changelog when needed.

For runner or container behavior, route Docker-specific work to Docker Specialist and preserve the isolation boundary.
