from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "skills" / "pptx" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.append(str(SCRIPTS_DIR))
if str(ROOT / "scripts") not in sys.path:
    sys.path.append(str(ROOT / "scripts"))

from inkwell_pptx.cli import main as cli_main
from inkwell_pptx.model import BriefError, parse_brief
from inkwell_pptx.pptxlib import require_python_pptx
from inkwell_pptx.renderers import _svg_bar
from inkwell_pptx.templates import ASSETS_DIR, list_templates, resolve_template
from inkwell_pptx.verify import verify_artifact

import build_metadata


BASE_BRIEF = {
    "title": "Platform Review",
    "subtitle": "Q3 operating narrative",
    "language": "en",
    "footer": {"enabled": True, "text": "Inkwell", "page_numbers": True},
    "slides": [
        {
            "role": "cover",
            "title": "Platform Review",
            "subtitle": "A concise leadership update",
            "body": "Prepared for operating review",
        },
        {
            "role": "content",
            "title": "Why now",
            "body": ["Demand is up", "Latency is down", "The migration path is clear"],
            "takeaway": "Focus the next milestone on rollout readiness.",
        },
    ],
}


CHART_BRIEF = {
    "title": "Chart Deck",
    "slides": [
        {
            "role": "chart",
            "title": "Adoption trend",
            "caption": "Source: synthetic test data",
            "chart": {
                "type": "bar",
                "categories": ["Q1", "Q2", "Q3"],
                "series": [{"name": "Adoption", "values": [20, 34, 55]}],
            },
        },
        {
            "role": "chart",
            "title": "Latency trend",
            "chart": {
                "type": "line",
                "categories": ["Jan", "Feb", "Mar"],
                "series": [{"name": "p95", "values": [180, 142, 121]}],
            },
        },
        {
            "role": "chart",
            "title": "Work mix",
            "chart": {
                "type": "donut",
                "categories": ["Build", "Run", "Improve"],
                "series": [{"name": "Share", "values": [45, 35, 20]}],
            },
        }
    ],
}


class PptxSystemTest(unittest.TestCase):
    output_root = ROOT / "tmp" / "pptx-system-tests"

    @classmethod
    def setUpClass(cls) -> None:
        cls._remove_output_root()
        cls.output_root.mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._remove_output_root()

    @classmethod
    def _remove_output_root(cls) -> None:
        if cls.output_root.exists():
            resolved = cls.output_root.resolve()
            allowed = (ROOT / "tmp").resolve()
            if not resolved.is_relative_to(allowed):
                raise AssertionError(f"refusing to remove unexpected path: {resolved}")
            shutil.rmtree(resolved)

    def setUp(self) -> None:
        self.workdir = self.output_root / self._testMethodName
        self.workdir.mkdir(parents=True, exist_ok=True)

    def write_json(self, name: str, value: object) -> Path:
        path = self.workdir / name
        path.write_text(json.dumps(value, indent=2), encoding="utf-8")
        return path

    def run_cli(self, args: list[str]) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = cli_main(args)
        return code, stdout.getvalue(), stderr.getvalue()

    def write_template_pptx(self, name: str = "template.pptx") -> Path:
        pptx = require_python_pptx()
        presentation = pptx.Presentation()
        path = self.workdir / name
        presentation.save(str(path))
        return path

    def test_registry_packages_have_required_files(self) -> None:
        registry = list_templates()
        self.assertEqual([item["name"] for item in registry], ["business", "editorial", "technical"])
        for item in registry:
            style_dir = ASSETS_DIR / item["name"]
            for filename in ("style.json", "elements.json", "charts.json", "layouts.json"):
                self.assertTrue((style_dir / filename).is_file(), f"{item['name']} missing {filename}")
            self.assertEqual(item["formats"], ["pptx", "html", "pdf", "marp"])
            self.assertIn("cover", item["roles"])
            self.assertIn("close", item["roles"])

    def test_three_styles_build_across_all_formats(self) -> None:
        if importlib.util.find_spec("weasyprint") is None:
            formats = ("pptx", "html", "marp")
        else:
            formats = ("pptx", "html", "pdf", "marp")
        for style in ("editorial", "business", "technical"):
            for output_format in formats:
                suffix = "md" if output_format == "marp" else output_format
                filename = f"{style}.{suffix}"
                brief = self.write_json(f"{style}.json", BASE_BRIEF)
                output = self.workdir / filename
                code, _out, err = self.run_cli(
                    [
                        "build",
                        str(brief),
                        "--template",
                        style,
                        "--format",
                        output_format,
                        "--output",
                        str(output),
                    ]
                )
                self.assertEqual(code, 0, f"{style}/{output_format}: {err}")
                self.assertTrue(output.is_file())
                verify_artifact(output)

    def test_pdf_build_skips_only_when_weasyprint_unavailable(self) -> None:
        if importlib.util.find_spec("weasyprint") is None:
            self.skipTest("WeasyPrint import is unavailable")
        brief = self.write_json("brief.json", BASE_BRIEF)
        output = self.workdir / "deck.pdf"
        code, _out, err = self.run_cli(
            [
                "build",
                str(brief),
                "--template",
                "editorial",
                "--format",
                "pdf",
                "--output",
                str(output),
            ]
        )
        self.assertEqual(code, 0, err)
        self.assertTrue(output.read_bytes().startswith(b"%PDF-"))
        verify_artifact(output)

    def test_native_chart_generation(self) -> None:
        brief = self.write_json("chart.json", CHART_BRIEF)
        output = self.workdir / "chart.pptx"
        code, _out, err = self.run_cli(
            [
                "build",
                str(brief),
                "--template",
                "business",
                "--format",
                "pptx",
                "--output",
                str(output),
            ]
        )
        self.assertEqual(code, 0, err)
        pptx = require_python_pptx()
        presentation = pptx.Presentation(str(output))
        chart_count = sum(
            1
            for slide in presentation.slides
            for shape in slide.shapes
            if getattr(shape, "has_chart", False)
        )
        self.assertGreaterEqual(chart_count, 3)

    def test_user_template_with_manifest(self) -> None:
        template = self.write_template_pptx()
        manifest = self.write_json(
            "template.inkwell.json",
            {
                "name": "client-template",
                "base_style": "business",
                "role_layouts": {
                    "cover": "Title Slide",
                    "content": "Title and Content",
                },
            },
        )
        brief = self.write_json("brief.json", BASE_BRIEF)
        output = self.workdir / "client.pptx"
        code, _out, err = self.run_cli(
            [
                "build",
                str(brief),
                "--template",
                str(template),
                "--template-manifest",
                str(manifest),
                "--format",
                "pptx",
                "--output",
                str(output),
            ]
        )
        self.assertEqual(code, 0, err)
        verify_artifact(output)

    def test_inference_and_safe_blank_fallback(self) -> None:
        template = self.write_template_pptx()
        brief_data = {
            "title": "Metrics",
            "slides": [
                {
                    "role": "metrics",
                    "title": "Operational snapshot",
                    "metrics": [
                        {"label": "NPS", "value": "62", "delta": "+4"},
                        {"label": "ARR", "value": "$8.1M", "delta": "+11%"},
                    ],
                }
            ],
        }
        brief = self.write_json("metrics.json", brief_data)
        output = self.workdir / "fallback.pptx"
        code, _out, err = self.run_cli(
            [
                "build",
                str(brief),
                "--template",
                str(template),
                "--format",
                "pptx",
                "--output",
                str(output),
            ]
        )
        self.assertEqual(code, 0, err)
        verify_artifact(output)

    def test_raw_pptx_requires_manifest_for_html(self) -> None:
        template = self.write_template_pptx()
        brief = self.write_json("brief.json", BASE_BRIEF)
        output = self.workdir / "raw.html"
        code, _out, err = self.run_cli(
            [
                "build",
                str(brief),
                "--template",
                str(template),
                "--format",
                "html",
                "--output",
                str(output),
            ]
        )
        self.assertEqual(code, 2)
        self.assertIn("Raw .pptx templates", err)
        self.assertFalse(output.exists())

    def test_malformed_brief(self) -> None:
        brief = self.write_json("bad.json", {"title": "Missing slides"})
        output = self.workdir / "bad.html"
        code, _out, err = self.run_cli(
            [
                "build",
                str(brief),
                "--template",
                "business",
                "--format",
                "html",
                "--output",
                str(output),
            ]
        )
        self.assertEqual(code, 2)
        self.assertIn("brief.slides", err)

    def test_unknown_style(self) -> None:
        brief = self.write_json("brief.json", BASE_BRIEF)
        output = self.workdir / "deck.html"
        code, _out, err = self.run_cli(
            [
                "build",
                str(brief),
                "--template",
                "unknown-style",
                "--format",
                "html",
                "--output",
                str(output),
            ]
        )
        self.assertEqual(code, 2)
        self.assertIn("unknown template", err)

    def test_html_no_script_section_count(self) -> None:
        brief = self.write_json("brief.json", BASE_BRIEF)
        output = self.workdir / "deck.html"
        code, _out, err = self.run_cli(
            [
                "build",
                str(brief),
                "--template",
                "business",
                "--format",
                "html",
                "--output",
                str(output),
            ]
        )
        self.assertEqual(code, 0, err)
        html = output.read_text(encoding="utf-8")
        self.assertEqual(html.count("<section"), len(BASE_BRIEF["slides"]))
        self.assertNotIn("<script", html.lower())

    def test_marp_css_output(self) -> None:
        brief = self.write_json("brief.json", BASE_BRIEF)
        output = self.workdir / "deck.md"
        code, out, err = self.run_cli(
            [
                "build",
                str(brief),
                "--template",
                "editorial",
                "--format",
                "marp",
                "--output",
                str(output),
            ]
        )
        self.assertEqual(code, 0, err)
        css = output.with_suffix(".css")
        self.assertTrue(css.is_file())
        self.assertIn("CSS:", out)
        self.assertIn("theme: inkwell-editorial", output.read_text(encoding="utf-8"))
        self.assertIn("@theme inkwell-editorial", css.read_text(encoding="utf-8"))

    def test_package_mirror_inclusion(self) -> None:
        generated = build_metadata.generated_files(ROOT)
        relatives = {path.relative_to(ROOT) for path in generated}
        expected = [
            Path("plugins/inkwell/skills/pptx/assets/templates/editorial/style.json"),
            Path("plugins/inkwell/skills/pptx/assets/templates/business/elements.json"),
            Path("plugins/inkwell/skills/pptx/assets/templates/technical/charts.json"),
            Path("plugins/inkwell/skills/pptx/references/rendering-paths.md"),
            Path("plugins/inkwell/skills/pptx/requirements.txt"),
            Path("plugins/inkwell/skills/pptx/scripts/pptx.py"),
        ]
        for relative in expected:
            self.assertIn(relative, relatives)
            self.assertTrue((ROOT / relative).is_file(), f"missing generated mirror {relative}")

    def test_inspect_json_stable(self) -> None:
        template = self.write_template_pptx()
        _sidecar = self.write_json(
            "template.inkwell.json",
            {"name": "sidecar-template", "base_style": "business", "blank_layout": "Blank"},
        )
        code, out, err = self.run_cli(["inspect", str(template), "--json"])
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertIn("slide_size", report)
        self.assertIn("layouts", report)
        self.assertIn("inferred_mappings", report)
        self.assertIn("sidecar", report)
        self.assertEqual(report["sidecar"]["discovered"], str(template.with_suffix(".inkwell.json")))
        self.assertTrue(any(layout["name"] == "Blank" for layout in report["layouts"]))

    def test_verification_failures(self) -> None:
        artifact = self.workdir / "invalid.html"
        artifact.write_text("<!doctype html><html><body><script></script></body></html>", encoding="utf-8")
        code, _out, err = self.run_cli(["verify", str(artifact)])
        self.assertEqual(code, 2)
        self.assertIn("script", err.lower())

    def test_image_paths_stay_inside_brief_directory(self) -> None:
        for src in ("/etc/passwd", "../outside.png", "https://example.com/image.png"):
            brief = {
                "title": "Unsafe image",
                "slides": [
                    {
                        "role": "image",
                        "title": "Image",
                        "image": {"src": src},
                    }
                ],
            }
            with self.subTest(src=src), self.assertRaises(BriefError):
                parse_brief(brief, source_path=self.workdir / "brief.json")

    def test_svg_bar_preserves_negative_values(self) -> None:
        brief = {
            "title": "Negative values",
            "slides": [
                {
                    "role": "chart",
                    "title": "Growth",
                    "chart": {
                        "type": "bar",
                        "categories": ["Down", "Up"],
                        "series": [{"name": "Rate", "values": [-5, 10]}],
                    },
                }
            ],
        }
        deck = parse_brief(brief, source_path=self.workdir / "brief.json")
        template = resolve_template("business", "html", None)
        svg = _svg_bar(deck.slides[0].chart, template)
        heights = [
            float(value)
            for value in __import__("re").findall(r"<rect[^>]+height=\"([0-9.]+)\"", svg)
        ]
        self.assertEqual(len(heights), 2)
        self.assertTrue(all(height > 0 for height in heights))

    def test_chart_series_name_is_required(self) -> None:
        brief = {
            "title": "Missing name",
            "slides": [
                {
                    "role": "chart",
                    "title": "Chart",
                    "chart": {
                        "type": "line",
                        "categories": ["A"],
                        "series": [{"values": [1]}],
                    },
                }
            ],
        }
        with self.assertRaises(BriefError):
            parse_brief(brief, source_path=self.workdir / "brief.json")


if __name__ == "__main__":
    unittest.main()
