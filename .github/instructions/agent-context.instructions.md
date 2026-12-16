---
description: "Use when creating or maintaining this repository's assistant context files."
applyTo: [".github/agents/**", ".ai/**", ".github/skills/**", ".github/instructions/**", ".github/prompts/**", "AGENTS.md"]
---

# Assistant context

- Keep agents narrow, skills procedural, and instructions reusable. Avoid duplicating project facts across files; link to the relevant instruction or role prompt.
- Skills must state when to use them, scope/authorization boundaries, procedure, checks, and expected output.
- Agent adapters are thin routing metadata; the corresponding `.ai/agents/<name>.md` is authoritative for role behavior.
- Keep descriptions concise and action-oriented. Use explicit stop conditions for approval gates.
- Keep all local Markdown links valid. Run `uv run python scripts/check_ai_context.py` after context changes.
