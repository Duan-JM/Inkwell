"""Command-line interface for the Inkwell PPTX template system."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

from .model import BriefError, load_brief
from .pptxlib import DependencyError
from .renderers import (
    RenderError,
    render_deck,
    render_html,
    render_pdf_from_html_file,
    render_pptx_from_html_file,
    render_preview_from_html_file,
)
from .templates import TemplateError, inspect_pptx, list_templates, resolve_template
from .verify import VerificationError, verify_artifact


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "list-templates":
            return _cmd_list_templates(args)
        if args.command == "inspect":
            return _cmd_inspect(args)
        if args.command == "design":
            return _cmd_design(args)
        if args.command == "export":
            return _cmd_export(args)
        if args.command == "build":
            return _cmd_build(args)
        if args.command == "verify":
            return _cmd_verify(args)
    except (BriefError, DependencyError, RenderError, TemplateError, VerificationError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    parser.print_help()
    return 2


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pptx.py",
        description="Design slides as HTML, then export PDF or image-based PPTX.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_parser = subparsers.add_parser("list-templates", help="List built-in template styles")
    list_parser.add_argument("--json", action="store_true", help="Print stable JSON")

    inspect_parser = subparsers.add_parser("inspect", help="Inspect a PPTX template")
    inspect_parser.add_argument("template", type=Path, help="PowerPoint template/deck to inspect")
    inspect_parser.add_argument("--template-manifest", type=Path, help="Explicit Inkwell manifest")
    inspect_parser.add_argument("--json", action="store_true", help="Print stable JSON")

    design_parser = subparsers.add_parser(
        "design",
        help="Create editable HTML plus page visuals and a contact sheet",
    )
    design_parser.add_argument("brief", type=Path, help="brief.json path")
    design_parser.add_argument("--template", required=True, help="Built-in style or template directory")
    design_parser.add_argument("--output", required=True, type=Path, help="Canonical .html design path")
    design_parser.add_argument("--template-manifest", type=Path, help="Explicit Inkwell manifest")

    export_parser = subparsers.add_parser(
        "export",
        help="Export an approved HTML design to PDF or image-based PPTX",
    )
    export_parser.add_argument("design", type=Path, help="Approved Inkwell .html design")
    export_parser.add_argument("--format", required=True, choices=("pdf", "pptx"))
    export_parser.add_argument("--output", required=True, type=Path, help="Output artifact path")
    export_parser.add_argument("--no-verify", action="store_true", help="Skip post-export verification")

    build_parser = subparsers.add_parser(
        "build",
        help="Compatibility command: build one format directly from a JSON brief",
    )
    build_parser.add_argument("brief", type=Path, help="brief.json path")
    build_parser.add_argument(
        "--template",
        required=True,
        help="Built-in style, template directory, or manifest-backed .pptx path",
    )
    build_parser.add_argument("--format", required=True, choices=("pptx", "html", "pdf", "marp"))
    build_parser.add_argument("--output", required=True, type=Path, help="Output artifact path")
    build_parser.add_argument("--template-manifest", type=Path, help="Explicit Inkwell manifest")
    build_parser.add_argument("--no-verify", action="store_true", help="Skip post-build verification")

    verify_parser = subparsers.add_parser("verify", help="Verify a generated artifact")
    verify_parser.add_argument("artifact", type=Path, help="Artifact path")
    verify_parser.add_argument("--brief", type=Path, help="Optional brief.json for count checks")
    return parser


def _cmd_list_templates(args: argparse.Namespace) -> int:
    templates = list_templates()
    if args.json:
        print(json.dumps({"templates": templates}, indent=2, sort_keys=True))
        return 0
    for template in templates:
        formats = ", ".join(template["formats"])
        print(f"{template['name']}\t{formats}\t{template['description']}")
    return 0


def _cmd_inspect(args: argparse.Namespace) -> int:
    report = inspect_pptx(args.template, args.template_manifest)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    size = report["slide_size"]
    print(f"Template: {report['template']}")
    print(f"Slide size: {size['width_in']}in x {size['height_in']}in")
    sidecar = report["sidecar"]
    print(f"Sidecar discovered: {sidecar['discovered'] or '-'}")
    print(f"Manifest used: {sidecar['used'] or '-'}")
    print("Layouts:")
    for layout in report["layouts"]:
        print(
            f"  [{layout['index']}] {layout['name']} "
            f"({layout['placeholder_count']} placeholders)"
        )
    if report["inferred_mappings"]:
        print("Inferred mappings:")
        for role, mapping in sorted(report["inferred_mappings"].items()):
            print(f"  {role}: {mapping['layout_name']} ({mapping['confidence']})")
    if report["manifest_mappings"]:
        print("Manifest mappings:")
        for role, name in sorted(report["manifest_mappings"].items()):
            print(f"  {role}: {name}")
    if report["warnings"]:
        print("Warnings:")
        for warning in report["warnings"]:
            print(f"  - {warning}")
    return 0


def _cmd_design(args: argparse.Namespace) -> int:
    if args.output.suffix.lower() not in {".html", ".htm"}:
        raise RenderError("design output must use an .html or .htm suffix")
    deck = load_brief(args.brief)
    template = resolve_template(args.template, "html", args.template_manifest)
    render_html(deck, template, args.output)
    verification = verify_artifact(args.output, deck)
    preview_path = args.output.with_name(f"{args.output.stem}.preview.png")
    visual_dir = render_preview_from_html_file(args.output, preview_path)
    print(f"OK: designed HTML deck at {args.output} ({verification['slides']} slides)")
    print(f"Preview: {preview_path}")
    print(f"Page visuals: {visual_dir}")
    print(
        "Review each page for clipping/overlap, readable screenshot labels, "
        "title/body wrapping, alignment, density, and font consistency."
    )
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    expected_suffix = f".{args.format}"
    if args.output.suffix.lower() != expected_suffix:
        raise RenderError(
            f"{args.format} export output must use a {expected_suffix} suffix"
        )
    verify_artifact(args.design)
    if args.format == "pdf":
        render_pdf_from_html_file(args.design, args.output)
    else:
        render_pptx_from_html_file(args.design, args.output)
    verification: dict[str, Any] | None = None
    if not args.no_verify:
        verification = verify_artifact(args.output)
    message = f"OK: exported {args.format} deck at {args.output}"
    if verification:
        message += f" ({verification['slides']} slides)"
    print(message)
    return 0


def _cmd_build(args: argparse.Namespace) -> int:
    deck = load_brief(args.brief)
    template = resolve_template(args.template, args.format, args.template_manifest)
    render_deck(deck, template, args.format, args.output)
    verification: dict[str, Any] | None = None
    if not args.no_verify:
        verification = verify_artifact(args.output, deck)
    message = f"OK: built {args.format} deck at {args.output}"
    if verification:
        message += f" ({verification['slides']} slides)"
    print(message)
    if args.format == "marp":
        print(f"CSS: {args.output.with_suffix('.css')}")
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    deck = load_brief(args.brief) if args.brief else None
    report = verify_artifact(args.artifact, deck)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0
