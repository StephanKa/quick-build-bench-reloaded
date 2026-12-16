# Contributing

Contributions to Quick Bench Reloaded are welcome. For bugs or feature ideas,
open an issue first so the proposed change can be discussed before substantial
work begins.

## AI assistants

See [AGENTS.md](AGENTS.md) for repository-specific assistant guidance, task
routing, supported checks, and constraints. Most `.github/agents/` adapters
refer to role prompts in `.ai/agents/`; reusable procedures live in
`.github/skills/`.

## Development setup

Python 3.15 is the default development version. Python 3.12 is the minimum
supported version and is tested in CI. Install
[uv](https://docs.astral.sh/uv/) and, for Docker-related development, a running
Docker daemon in Linux or WSL. From the repository root, install the development
dependencies:

```sh
uv sync --dev
```

Enable the repository's commit message hook:

```sh
git config --local core.hooksPath .githooks
```

The hook checks the first line of every commit message. Start it with one of
`(feat)`, `(doc)`, `(bugfix)`, or `(CI)`, followed by a space and a non-empty
description, for example `(feat) add a benchmark`. Additional message lines
are allowed. This also applies to merge, revert, and other generated commits;
edit their messages to match. Hooks must be enabled in each clone and can be
bypassed with Git's `--no-verify` option; they do not enforce server-side policy.

The project has no npm dependencies or frontend build step. Node.js is needed
only to run the JavaScript UI test.

## Checks

Run the relevant checks before opening a pull request:

```sh
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run black --check .
uv run mypy
uv run pylint src/quickbench tests scripts
node --test tests/test_quick_ui.js
node --test tests/test_commit_msg_hook.js
```

The Python checks match the CI test job. The unit and API tests do not require
Docker; end-to-end benchmark tests need a Linux/WSL Docker daemon and a built
compiler image. See the project README for local run instructions and compiler
image setup.

## Making a change

- Keep changes focused and follow the existing patterns and formatting.
- Add or update tests for behavior that changes, and update user-facing
  documentation when needed.
- Update the `Unreleased` section of `CHANGELOG.md` for notable user-visible
  changes. Routine internal changes do not need a changelog entry.
- Avoid committing local data, generated files, credentials, or unrelated
  changes.
- Before submitting, review the diff and confirm the checks relevant to your
  change pass.

## Pull requests

Describe the problem and the change, note any user-visible effects, and list the
checks you ran. Include screenshots for meaningful UI changes when helpful.

The benchmark runner executes submitted C++ code in Docker containers. Changes
to the runner, compiler images, or Docker integration should preserve its
resource and isolation safeguards.

## Releases

Release tags use `vMAJOR.MINOR`, for example `v0.1`. The corresponding
package version in `pyproject.toml` is `MAJOR.MINOR.0`. Use a full clone with
all release tags fetched (`git fetch --tags`); a shallow clone cannot be
checked reliably.

1. Run the relevant checks above and review the release history. For an
   existing release, use `git log --format="%H %s" v0.1..HEAD`, replacing
   `v0.1` with the highest-version release tag reachable from `HEAD`. For the
   first release, use `git log --format="%H %s" HEAD`. Include merge commits.
2. Replace the Unreleased entries being shipped with a `## vMAJOR.MINOR`
   section in `CHANGELOG.md`, and add a new empty `## Unreleased` section
   above it. In the release section, write one descriptive bullet per commit
   from the history, ending each bullet with its full 40-character hash:
   `- Describe the change (commit: 0123456789abcdef0123456789abcdef01234567)`.
   Include documentation, CI, and other non-feature commits. Review the
   descriptions against the changes: the automated check verifies references,
   not whether the descriptions are accurate.
3. Set `project.version` in `pyproject.toml` to `MAJOR.MINOR.0`. Commit only
   `CHANGELOG.md` and, if changed, `pyproject.toml` with the exact subject
   `(doc) prepare vMAJOR.MINOR release`. This preparation commit is excluded
   from its own release's history check because it cannot refer to its own
   hash.
4. Run `uv run --no-sync python scripts/check_release.py vMAJOR.MINOR`,
   substituting the actual tag. Fix any errors, amend the preparation commit,
   and rerun before tagging. The check reads the committed files at `HEAD`.
5. Push the checked commit to the release branch. On that same commit, create
   and push the tag:

   ```sh
   git tag -a vMAJOR.MINOR -m "Release vMAJOR.MINOR"
   git push origin vMAJOR.MINOR
   ```

The tag-triggered CI job repeats the check with full history. A failing CI job
reports an invalid release; it cannot prevent someone from pushing a tag.
