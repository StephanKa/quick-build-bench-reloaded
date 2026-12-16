#!/usr/bin/env python3
"""Validate assistant context metadata, pairings, and local Markdown links."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

FRONTMATTER_FIELD = re.compile(r"^(name|description|applyTo):\s*(.*?)\s*$", re.MULTILINE)
MARKDOWN_LINK = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)")
STALE_GUIDE_REFERENCE = re.compile(r"\]\([^)]*(?<!S)AGENT\.md(?:#[^)]*)?\)")
INSTRUCTIONS_REQUIRING_APPLY_TO = {
    "agent-context.instructions.md",
    "documentation.instructions.md",
    "html-templates.instructions.md",
    "javascript.instructions.md",
    "python.instructions.md",
    "testing.instructions.md",
}


def _frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError("missing YAML front matter")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise ValueError("unterminated YAML front matter")
    return {match.group(1): match.group(2).strip("\"'") for match in FRONTMATTER_FIELD.finditer(text[4:end])}


def _check_metadata(path: Path, required: set[str], errors: list[str]) -> dict[str, str]:
    try:
        metadata = _frontmatter(path)
    except (OSError, ValueError) as error:
        errors.append(f"{path}: {error}")
        return {}
    for field in required:
        if not metadata.get(field):
            errors.append(f"{path}: missing front matter field {field}")
    return metadata


def _markdown_files(root: Path) -> list[Path]:
    paths = [root / "AGENTS.md", root / "Contribution.md", root / "doc" / "README.md"]
    paths.extend((root / ".github").rglob("*.md"))
    paths.extend((root / ".ai").rglob("*.md"))
    return [path for path in paths if path.is_file()]


def _check_links(paths: list[Path], errors: list[str]) -> None:
    for source in paths:
        try:
            text = source.read_text(encoding="utf-8")
        except OSError as error:
            errors.append(f"{source}: cannot read Markdown: {error}")
            continue
        if STALE_GUIDE_REFERENCE.search(text):
            errors.append(f"{source}: stale AGENT.md link; use AGENTS.md")
        for match in MARKDOWN_LINK.finditer(text):
            target = match.group(1).strip().split(maxsplit=1)[0].strip("<>")
            parsed = urlsplit(target)
            if parsed.scheme or target.startswith("//"):
                continue
            target_path = unquote(parsed.path)
            resolved = (source.parent / target_path).resolve() if target_path else source.resolve()
            if not resolved.exists():
                errors.append(f"{source}: broken Markdown link {target!r}")


def validate_context(root: Path) -> list[str]:
    errors: list[str] = []
    agents = root / ".github" / "agents"
    if agents.is_dir():
        for path in sorted(agents.glob("*.agent.md")):
            _check_metadata(path, {"name", "description"}, errors)
            role_prompt = root / ".ai" / "agents" / f"{path.stem.removesuffix('.agent')}.md"
            if path.name != "docker-specialist.agent.md" and not role_prompt.is_file():
                errors.append(f"{path}: missing detailed role prompt {role_prompt.relative_to(root)}")

    instructions = root / ".github" / "instructions"
    if instructions.is_dir():
        for path in sorted(instructions.glob("*.instructions.md")):
            required = {"description"}
            if path.name in INSTRUCTIONS_REQUIRING_APPLY_TO:
                required.add("applyTo")
            _check_metadata(path, required, errors)

    skills = root / ".github" / "skills"
    if skills.is_dir():
        for folder in sorted(path for path in skills.iterdir() if path.is_dir()):
            skill_file = folder / "SKILL.md"
            if not skill_file.is_file():
                errors.append(f"{folder}: missing SKILL.md")
                continue
            metadata = _check_metadata(skill_file, {"name", "description"}, errors)
            if metadata.get("name") != folder.name:
                errors.append(f"{skill_file}: name must match folder {folder.name!r}")

    prompts = root / ".github" / "prompts"
    if prompts.is_dir():
        for path in sorted(prompts.glob("*.prompt.md")):
            _check_metadata(path, {"name", "description"}, errors)

    markdown_paths = _markdown_files(root)
    _check_links(markdown_paths, errors)
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    root = parser.parse_args().root.resolve()
    errors = validate_context(root)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("Assistant context metadata, pairings, and local Markdown links are valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
