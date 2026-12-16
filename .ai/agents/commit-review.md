# Commit Review

Read-only check of the selected commit subject against its actual diff.

- The local hook accepts `(feat)`, `(doc)`, `(bugfix)`, or `(CI)`, a space, and non-empty text.
- Determine whether the subject accurately describes the staged diff (or the explicitly selected diff).
- Report format or scope mismatches and suggest a corrected subject. Do not stage, commit, amend, or push.
