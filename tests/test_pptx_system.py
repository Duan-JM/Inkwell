from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import sys
import unittest
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "skills" / "pptx" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.append(str(SCRIPTS_DIR))
if str(ROOT / "scripts") not in sys.path:
    sys.path.append(str(ROOT / "scripts"))

from inkwell_pptx.cli import main as cli_main
from inkwell_pptx.model import BriefError, parse_brief
from inkwell_pptx.pptxlib import require_pypdf, require_python_pptx
from inkwell_pptx.renderers import _svg_bar
from inkwell_pptx.templates import STYLE_DIR, list_templates, resolve_template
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

KAMI_VISUAL_TEMPLATES = {
    "architecture",
    "architecture-board",
    "bar-chart",
    "candlestick",
    "class",
    "donut-chart",
    "er",
    "flowchart",
    "layer-stack",
    "line-chart",
    "quadrant",
    "sequence",
    "state-machine",
    "swimlane",
    "timeline",
    "tree",
    "venn",
    "waterfall",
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
        self.assertEqual(
            [item["name"] for item in registry],
            ["business", "editorial", "kami", "technical"],
        )
        for item in registry:
            style_dir = STYLE_DIR / item["name"]
            if item["name"] == "kami":
                self.assertTrue((style_dir / "manifest.json").is_file())
                for filename in ("style.json", "elements.json", "charts.json", "layouts.json"):
                    self.assertFalse((style_dir / filename).exists())
            else:
                for filename in ("style.json", "elements.json", "charts.json", "layouts.json"):
                    self.assertTrue((style_dir / filename).is_file(), f"{item['name']} missing {filename}")
            self.assertEqual(item["formats"], ["pptx", "html", "pdf", "marp"])
            self.assertIn("cover", item["roles"])
            self.assertIn("close", item["roles"])
        self.assertEqual(
            next(item for item in registry if item["name"] == "kami")["source_templates"],
            ["templates/slide.html"],
        )

    def test_builtin_styles_build_across_all_formats(self) -> None:
        if importlib.util.find_spec("weasyprint") is None:
            formats = ("pptx", "html", "marp")
        else:
            formats = ("pptx", "html", "pdf", "marp")
        for style in ("editorial", "business", "kami", "technical"):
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

    def test_kami_style_keeps_editorial_tokens_and_attribution(self) -> None:
        template = resolve_template("kami", "html", None)
        self.assertEqual(template.style["fonts"]["heading"], "TsangerJinKai02")
        self.assertEqual(template.style["fonts"]["body"], "TsangerJinKai02")
        self.assertEqual(template.style["fonts"]["mono"], "JetBrains Mono")
        self.assertEqual(template.style["colors"]["accent"], "#1B365D")
        self.assertEqual(template.style["attribution"]["project"], "tw93/Kami")
        self.assertEqual(template.style["attribution"]["license"], "MIT")
        self.assertEqual(
            template.source_template,
            STYLE_DIR / "kami" / "templates" / "slide.html",
        )

        brief = self.write_json("kami.json", BASE_BRIEF)
        output = self.workdir / "kami.html"
        code, _out, err = self.run_cli(
            [
                "build",
                str(brief),
                "--template",
                "kami",
                "--format",
                "html",
                "--output",
                str(output),
            ]
        )
        self.assertEqual(code, 0, err)
        html = output.read_text(encoding="utf-8")
        self.assertIn("--parchment:  #f5f4ed;", html)
        self.assertIn('font-family: "TsangerJinKai02"', html)
        self.assertIn("font-weight: 500;", html)
        self.assertIn("border: 0;", html)

    def test_cover_logo_is_embedded_in_canonical_html(self) -> None:
        logo = self.workdir / "logo.svg"
        shutil.copyfile(ROOT / "tests" / "fixtures" / "visual-before.svg", logo)
        brief_value = dict(BASE_BRIEF)
        brief_value["slides"] = [
            {
                **BASE_BRIEF["slides"][0],
                "image": {
                    "src": "logo.svg",
                    "kind": "logo",
                    "fit": "contain",
                    "alt": "Test logo",
                },
            }
        ]
        brief = self.write_json("logo-brief.json", brief_value)
        output = self.workdir / "logo.html"
        code, _out, err = self.run_cli(
            [
                "build",
                str(brief),
                "--template",
                "kami",
                "--format",
                "html",
                "--output",
                str(output),
            ]
        )
        self.assertEqual(code, 0, err)
        html = output.read_text(encoding="utf-8")
        self.assertIn('class="brand-logo"', html)
        self.assertIn("data:image/svg+xml;base64,", html)
        self.assertIn('alt="Test logo"', html)

    def test_kami_exposes_ai_selectable_html_visual_catalog(self) -> None:
        registry = {
            item["name"]: item
            for item in list_templates()
        }
        kami = registry["kami"]
        self.assertEqual(
            {item["id"] for item in kami["visual_templates"]},
            KAMI_VISUAL_TEMPLATES,
        )
        for item in kami["visual_templates"]:
            diagram = (
                STYLE_DIR
                / "kami"
                / "diagrams"
                / item["diagram"]
            )
            self.assertTrue(diagram.is_file(), item["id"])
            html = diagram.read_text(encoding="utf-8")
            self.assertIn("<svg", html)

        kami_dir = STYLE_DIR / "kami"
        self.assertTrue((kami_dir / "templates" / "slide.html").is_file())
        self.assertTrue((kami_dir / "fonts" / "JetBrainsMono.woff2").is_file())
        self.assertTrue((kami_dir / "images" / "logo.svg").is_file())

    def test_kami_architecture_visual_renders_from_structured_brief(self) -> None:
        brief = self.write_json(
            "architecture.json",
            {
                "title": "Architecture",
                "slides": [
                    {
                        "role": "visual",
                        "title": "Requests cross three bounded layers",
                        "visual": {
                            "template": "architecture",
                            "items": [
                                {"id": "edge", "label": "Edge", "group": "Access"},
                                {"id": "api", "label": "API", "group": "Runtime"},
                                {"id": "store", "label": "Store", "group": "Data"},
                            ],
                            "connections": [
                                {"from": "edge", "to": "api", "label": "route"},
                                {"from": "api", "to": "store", "label": "query"},
                            ],
                        },
                        "caption": "One primary architecture figure",
                    }
                ],
            },
        )
        output = self.workdir / "architecture.html"
        code, _out, err = self.run_cli(
            [
                "build",
                str(brief),
                "--template",
                "kami",
                "--format",
                "html",
                "--output",
                str(output),
            ]
        )
        self.assertEqual(code, 0, err)
        html = output.read_text(encoding="utf-8")
        self.assertIn('data-visual-template="architecture"', html)
        self.assertIn(">Edge<", html)
        self.assertIn(">route<", html)

    def test_kami_financial_chart_templates_render(self) -> None:
        brief = self.write_json(
            "financial-charts.json",
            {
                "title": "Financial charts",
                "slides": [
                    {
                        "role": "chart",
                        "title": "Price range",
                        "chart": {
                            "type": "candlestick",
                            "categories": ["Mon", "Tue", "Wed"],
                            "series": [
                                {"name": "open", "values": [10, 12, 11]},
                                {"name": "high", "values": [13, 14, 15]},
                                {"name": "low", "values": [9, 10, 10]},
                                {"name": "close", "values": [12, 11, 14]},
                            ],
                        },
                    },
                    {
                        "role": "chart",
                        "title": "Revenue bridge",
                        "chart": {
                            "type": "waterfall",
                            "categories": ["Start", "Growth", "Cost", "End"],
                            "series": [
                                {"name": "change", "values": [100, 35, -20, 115]}
                            ],
                        },
                    },
                ],
            },
        )
        output = self.workdir / "financial-charts.html"
        code, _out, err = self.run_cli(
            [
                "build",
                str(brief),
                "--template",
                "kami",
                "--format",
                "html",
                "--output",
                str(output),
            ]
        )
        self.assertEqual(code, 0, err)
        html = output.read_text(encoding="utf-8")
        self.assertIn('data-chart-type="candlestick"', html)
        self.assertIn('data-chart-type="waterfall"', html)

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

    def test_pptx_uses_full_slide_images(self) -> None:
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
        picture_type = pptx.enum.shapes.MSO_SHAPE_TYPE.PICTURE
        chart_count = sum(
            1
            for slide in presentation.slides
            for shape in slide.shapes
            if getattr(shape, "has_chart", False)
        )
        self.assertEqual(chart_count, 0)
        for slide in presentation.slides:
            pictures = [
                shape for shape in slide.shapes
                if getattr(shape, "shape_type", None) == picture_type
            ]
            self.assertEqual(len(pictures), 1)
            self.assertEqual(int(pictures[0].width), int(presentation.slide_width))
            self.assertEqual(int(pictures[0].height), int(presentation.slide_height))
        self.assertEqual(verify_artifact(output)["mode"], "raster")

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

    def test_design_then_export_uses_edited_html(self) -> None:
        brief = self.write_json("brief.json", BASE_BRIEF)
        design = self.workdir / "deck.html"
        code, out, err = self.run_cli(
            [
                "design",
                str(brief),
                "--template",
                "business",
                "--output",
                str(design),
            ]
        )
        self.assertEqual(code, 0, err)
        preview = self.workdir / "deck.preview.png"
        self.assertTrue(preview.is_file())
        visual_dir = self.workdir / "deck-visual"
        self.assertTrue((visual_dir / "page-01.png").is_file())
        self.assertTrue((visual_dir / "page-02.png").is_file())
        self.assertEqual(
            [path.name for path in sorted(visual_dir.glob("page-*.png"))],
            ["page-01.png", "page-02.png"],
        )
        self.assertIn("Preview:", out)

        edited = design.read_text(encoding="utf-8").replace("Why now", "Why now edited")
        design.write_text(edited, encoding="utf-8")
        pdf_output = self.workdir / "deck.pdf"
        pptx_output = self.workdir / "deck.pptx"
        for output_format, output in (("pdf", pdf_output), ("pptx", pptx_output)):
            code, _out, err = self.run_cli(
                [
                    "export",
                    str(design),
                    "--format",
                    output_format,
                    "--output",
                    str(output),
                ]
            )
            self.assertEqual(code, 0, f"{output_format}: {err}")
            self.assertEqual(verify_artifact(output)["slides"], len(BASE_BRIEF["slides"]))
        reader = require_pypdf().PdfReader(str(pdf_output))
        pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
        self.assertIn("Why now edited", pdf_text)

    def test_cover_uses_flow_layout_for_variable_content(self) -> None:
        brief_data = {
            "title": "Cover overflow",
            "slides": [
                {
                    "role": "cover",
                    "title": "A cover with variable content",
                    "subtitle": "The lead line remains visible",
                    "body": [
                        "First supporting line",
                        "Second supporting line",
                        "Third supporting line",
                    ],
                }
            ],
        }
        brief = self.write_json("cover.json", brief_data)
        output = self.workdir / "cover.html"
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
        section = html.split("<section", 1)[1].split("</section>", 1)[0]
        self.assertIn('class="slide-content cover-stack"', section)
        self.assertNotIn('class="region', section)

    def test_image_slide_supports_readable_panel_grid(self) -> None:
        for name, color in (("before.png", "#2255CC"), ("after.png", "#19A0A3")):
            Image.new("RGB", (600, 900), color).save(self.workdir / name)
        brief_data = {
            "title": "Screenshot panels",
            "slides": [
                {
                    "role": "image",
                    "title": "Two states stay readable",
                    "images": [
                        {"src": "before.png", "alt": "Before state"},
                        {"src": "after.png", "alt": "After state"},
                    ],
                    "caption": "Before and after",
                }
            ],
        }
        brief = self.write_json("panels.json", brief_data)
        output = self.workdir / "panels.html"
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
        self.assertIn('class="media-grid panels-2"', html)
        self.assertEqual(html.count('class="screenshot-frame"'), 2)

    def test_image_slide_rejects_unreadable_panel_count(self) -> None:
        for index in range(4):
            Image.new("RGB", (600, 900), "#2255CC").save(
                self.workdir / f"panel-{index}.png"
            )
        brief = self.write_json(
            "too-many-panels.json",
            {
                "title": "Dense evidence",
                "slides": [
                    {
                        "role": "image",
                        "title": "Too many panels",
                        "images": [
                            {"src": f"panel-{index}.png"} for index in range(4)
                        ],
                    }
                ],
            },
        )
        output = self.workdir / "too-many-panels.html"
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
        self.assertIn("supports at most three panels", err)

    def test_raw_pptx_requires_html_style_manifest_for_every_format(self) -> None:
        template = self.write_template_pptx()
        brief = self.write_json("brief.json", BASE_BRIEF)
        for output_format in ("html", "pdf", "pptx", "marp"):
            suffix = "md" if output_format == "marp" else output_format
            output = self.workdir / f"raw.{suffix}"
            code, _out, err = self.run_cli(
                [
                    "build",
                    str(brief),
                    "--template",
                    str(template),
                    "--format",
                    output_format,
                    "--output",
                    str(output),
                ]
            )
            self.assertEqual(code, 2)
            self.assertIn("canonical HTML design", err)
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
            Path("plugins/inkwell/skills/pptx/assets/style/editorial/style.json"),
            Path("plugins/inkwell/skills/pptx/assets/style/business/elements.json"),
            Path("plugins/inkwell/skills/pptx/assets/style/technical/charts.json"),
            Path("plugins/inkwell/skills/pptx/assets/style/kami/manifest.json"),
            Path("plugins/inkwell/skills/pptx/assets/style/kami/catalog.json"),
            Path(
                "plugins/inkwell/skills/pptx/assets/style/kami/"
                "diagrams/architecture.html"
            ),
            Path("plugins/inkwell/skills/pptx/assets/style/kami/templates/slide.html"),
            Path("plugins/inkwell/skills/pptx/assets/style/kami/fonts/JetBrainsMono.woff2"),
            Path("plugins/inkwell/skills/pptx/assets/style/kami/images/logo.svg"),
            Path("plugins/inkwell/skills/pptx/references/kami-acknowledgement.md"),
            Path("plugins/inkwell/skills/pptx/references/kami/anti-patterns.md"),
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
