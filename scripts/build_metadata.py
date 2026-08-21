#!/usr/bin/env python3
"""Generate and verify Inkwell plugin distribution metadata."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_NAME = "inkwell"


def json_text(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def generated_files(root: Path) -> dict[Path, str | bytes]:
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    description = (
        "Document workflow skills for drafting, PowerPoint, Word, review, "
        "and diagnosis."
    )
    author = {"name": "Duan-JM", "url": "https://github.com/Duan-JM"}
    repository = "https://github.com/Duan-JM/Inkwell"

    files = {
        root / ".claude-plugin/marketplace.json": json_text(
            {
                "$schema": "https://anthropic.com/claude-code/marketplace.schema.json",
                "name": PLUGIN_NAME,
                "description": description,
                "owner": author,
                "plugins": [
                    {
                        "name": PLUGIN_NAME,
                        "source": "./plugins/inkwell",
                        "description": description,
                        "version": version,
                        "category": "documents",
                        "homepage": repository,
                    }
                ],
            }
        ),
        root / ".agents/plugins/marketplace.json": json_text(
            {
                "name": PLUGIN_NAME,
                "interface": {"displayName": "Inkwell"},
                "plugins": [
                    {
                        "name": PLUGIN_NAME,
                        "source": {
                            "source": "local",
                            "path": "./plugins/inkwell",
                        },
                        "policy": {
                            "installation": "AVAILABLE",
                            "authentication": "ON_INSTALL",
                        },
                        "category": "Productivity",
                    }
                ],
            }
        ),
        root / "plugins/inkwell/.claude-plugin/plugin.json": json_text(
            {
                "name": PLUGIN_NAME,
                "version": version,
                "description": description,
                "author": author,
                "homepage": repository,
                "repository": repository,
                "license": "Apache-2.0",
                "skills": "./skills/",
            }
        ),
        root / "plugins/inkwell/.codex-plugin/plugin.json": json_text(
            {
                "name": PLUGIN_NAME,
                "version": version,
                "description": description,
                "author": author,
                "homepage": repository,
                "repository": repository,
                "license": "Apache-2.0",
                "keywords": [
                    "codex",
                    "skills",
                    "documents",
                    "pptx",
                    "docx",
                ],
                "skills": "./skills/",
                "interface": {
                    "displayName": "Inkwell",
                    "shortDescription": "Create and inspect editable documents",
                    "longDescription": (
                        "Inkwell turns rough requirements into editable PowerPoint "
                        "and Word deliverables, then checks or diagnoses the result."
                    ),
                    "developerName": "Duan-JM",
                    "category": "Productivity",
                    "capabilities": ["Interactive", "Write"],
                    "websiteURL": repository,
                    "defaultPrompt": [
                        "Turn these notes into a document brief",
                        "Build an editable PowerPoint from this brief",
                        "Check this document against its requirements",
                    ],
                    "brandColor": "#24415A",
                },
            }
        ),
        root / "plugins/inkwell/plugin.json": json_text(
            {
                "$schema": "https://antigravity.google/schemas/v1/plugin.json",
                "name": PLUGIN_NAME,
                "description": description,
            }
        ),
    }

    for source in sorted((ROOT / "skills").rglob("*")):
        if not source.is_file():
            continue
        if "__pycache__" in source.parts or source.suffix in {".pyc", ".pyo"}:
            continue
        relative = source.relative_to(ROOT)
        try:
            content: str | bytes = source.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            content = source.read_bytes()
        files[root / "plugins/inkwell" / relative] = content
    return files


def write_generated() -> None:
    for path, content in generated_files(ROOT).items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")


def check_generated() -> int:
    expected_root = Path("__inkwell_expected__")
    expected = generated_files(expected_root)
    mismatches: list[str] = []
    expected_relatives = {
        expected_path.relative_to(expected_root) for expected_path in expected
    }
    for expected_path, content in expected.items():
        relative = expected_path.relative_to(expected_root)
        actual_path = ROOT / relative
        if not actual_path.is_file():
            mismatches.append(f"missing {relative}")
        elif isinstance(content, bytes):
            if actual_path.read_bytes() != content:
                mismatches.append(f"stale {relative}")
        elif actual_path.read_text(encoding="utf-8") != content:
            mismatches.append(f"stale {relative}")
    plugin_root = ROOT / "plugins" / PLUGIN_NAME
    if plugin_root.exists():
        for actual_path in plugin_root.rglob("*"):
            if actual_path.is_file():
                if (
                    "__pycache__" in actual_path.parts
                    or actual_path.suffix in {".pyc", ".pyo"}
                    or actual_path.name == ".DS_Store"
                ):
                    continue
                relative = actual_path.relative_to(ROOT)
                if relative not in expected_relatives:
                    mismatches.append(f"unexpected {relative}")
    if mismatches:
        for mismatch in mismatches:
            print(f"ERROR: {mismatch}")
        print("Run: make regenerate")
        return 1
    print("OK: generated metadata is current")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        return check_generated()

    plugin_root = ROOT / "plugins" / PLUGIN_NAME
    if plugin_root.exists():
        shutil.rmtree(plugin_root)
    write_generated()
    print("OK: regenerated plugin mirrors and marketplace metadata")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
