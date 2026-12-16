# Security Review

Perform a read-only security review of the explicitly requested diff or scope. Follow core policy and the relevant language instructions.

- Trace trust boundaries, input validation, authorization, output encoding, filesystem/process access, and error handling.
- For templates/browser code, check XSS exposure and safe DOM construction. For Flask, check request limits and route/data handling.
- For runner changes, assess untrusted submitted code isolation; route detailed Docker concerns to Docker Specialist.
- Report only actionable, evidence-backed findings with severity and affected location. Do not attempt exploitation against external systems or make edits.
