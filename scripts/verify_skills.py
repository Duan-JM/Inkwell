#!/usr/bin/env python3
"""Validate Inkwell skill sources and routing."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_SKILLS = ("draft", "pptx", "word", "check", "diagnose")
FRONTMATTER = re.compile(r"\A---\n(?P<body>.*?)\n---\n", re.DOTALL)


def parse_frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    match = FRONTMATTER.match(text)
    if not match:
        raise ValueError("missing YAML frontmatter")

    values: dict[str, str] = {}
    for line in match.group("body").splitlines():
        key, separator, value = line.partition(":")
        if separator:
            values[key.strip()] = value.strip().strip("'\"")
    return values


def main() -> int:
    errors: list[str] = []
    skills_dir = ROOT / "skills"
    actual = tuple(
        sorted(path.parent.name for path in skills_dir.glob("*/SKILL.md"))
    )
    if set(actual) != set(EXPECTED_SKILLS):
        errors.append(
            f"skill set mismatch: expected {EXPECTED_SKILLS}, found {actual}"
        )

    resolver = (skills_dir / "RESOLVER.md").read_text(encoding="utf-8")
    for name in EXPECTED_SKILLS:
        path = skills_dir / name / "SKILL.md"
        if not path.is_file():
            continue
        try:
            metadata = parse_frontmatter(path)
        except ValueError as error:
            errors.append(f"{path.relative_to(ROOT)}: {error}")
            continue
        if metadata.get("name") != name:
            errors.append(f"{path.relative_to(ROOT)}: name must be {name!r}")
        description = metadata.get("description", "")
        if len(description) < 80:
            errors.append(f"{path.relative_to(ROOT)}: description is too vague")
        if "Not for" not in description:
            errors.append(
                f"{path.relative_to(ROOT)}: description needs a 'Not for' boundary"
            )
        if f"`{name}`" not in resolver:
            errors.append(f"skills/RESOLVER.md: missing route for {name}")

    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    package = (ROOT / "package.json").read_text(encoding="utf-8")
    if f'"version": "{version}"' not in package:
        errors.append("package.json version does not match VERSION")

    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"OK: validated {len(EXPECTED_SKILLS)} skills")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
