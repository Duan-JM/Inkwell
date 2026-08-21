"""Render one canonical HTML deck to preview, PDF, PPTX, and optional Marp."""

from __future__ import annotations

import base64
from html import escape, unescape
import math
import mimetypes
from pathlib import Path
import re
import tempfile
from typing import Any

from .model import ChartSpec, DeckSpec, SlideSpec, TextBlock
from .pptxlib import require_pdfium, require_python_pptx, require_weasyprint
from .templates import TemplatePackage
from .visuals import render_visual_svg


class RenderError(RuntimeError):
    """Raised when a deck cannot be rendered."""


def render_deck(
    deck: DeckSpec,
    template: TemplatePackage,
    output_format: str,
    output_path: Path,
) -> None:
    if output_format == "pptx":
        render_pptx(deck, template, output_path)
    elif output_format == "html":
        render_html(deck, template, output_path)
    elif output_format == "pdf":
        render_pdf(deck, template, output_path)
    elif output_format == "marp":
        render_marp(deck, template, output_path)
    else:
        raise RenderError(f"unsupported output format: {output_format}")


def render_pptx(deck: DeckSpec, template: TemplatePackage, output_path: Path) -> None:
    html = build_html_document(deck, template)
    render_pptx_from_html(
        html,
        output_path,
        template.slide_size,
        base_url=_deck_base_url(deck),
        slide_titles=tuple(slide.title for slide in deck.slides),
    )


def render_html(deck: DeckSpec, template: TemplatePackage, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(build_html_document(deck, template), encoding="utf-8")


def render_pdf(deck: DeckSpec, template: TemplatePackage, output_path: Path) -> None:
    html = build_html_document(deck, template)
    render_pdf_from_html(html, output_path, base_url=_deck_base_url(deck))


def render_pdf_from_html(
    html: str,
    output_path: Path,
    *,
    base_url: str,
) -> None:
    weasyprint = require_weasyprint()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        document = weasyprint.HTML(string=html, base_url=base_url).render()
        expected_pages = len(_slide_titles_from_html(html))
        actual_pages = len(document.pages)
        if expected_pages and actual_pages != expected_pages:
            raise RenderError(
                "HTML layout fragmented across pages: "
                f"expected {expected_pages}, rendered {actual_pages}. "
                "Split dense content or reduce its flow layout."
            )
        document.write_pdf(str(output_path))
    except OSError as exc:
        raise RenderError(f"WeasyPrint failed to write PDF: {exc}") from exc


def render_pdf_from_html_file(html_path: Path, output_path: Path) -> None:
    if not html_path.is_file():
        raise RenderError(f"HTML design source not found: {html_path}")
    render_pdf_from_html(
        html_path.read_text(encoding="utf-8"),
        output_path,
        base_url=str(html_path.resolve().parent),
    )


def render_pptx_from_html_file(html_path: Path, output_path: Path) -> None:
    if not html_path.is_file():
        raise RenderError(f"HTML design source not found: {html_path}")
    html = html_path.read_text(encoding="utf-8")
    render_pptx_from_html(
        html,
        output_path,
        _slide_size_from_html(html),
        base_url=str(html_path.resolve().parent),
        slide_titles=_slide_titles_from_html(html),
    )


def render_pptx_from_html(
    html: str,
    output_path: Path,
    slide_size: tuple[float, float],
    *,
    base_url: str,
    slide_titles: tuple[str, ...] = (),
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="inkwell-pptx-") as temp_dir:
        temp_root = Path(temp_dir)
        pdf_path = temp_root / "deck.pdf"
        render_pdf_from_html(html, pdf_path, base_url=base_url)
        page_images = _render_pdf_pages(pdf_path, temp_root / "pages", scale=2.0)
        _write_raster_pptx(
            page_images,
            output_path,
            slide_size,
            slide_titles=slide_titles,
        )


def render_preview_from_html_file(
    html_path: Path,
    output_path: Path,
    visual_dir: Path | None = None,
) -> Path:
    if not html_path.is_file():
        raise RenderError(f"HTML design source not found: {html_path}")
    html = html_path.read_text(encoding="utf-8")
    visual_dir = visual_dir or html_path.with_name(f"{html_path.stem}-visual")
    if visual_dir.is_dir():
        for stale_page in visual_dir.glob("page-*.png"):
            stale_page.unlink()
    with tempfile.TemporaryDirectory(prefix="inkwell-preview-") as temp_dir:
        temp_root = Path(temp_dir)
        pdf_path = temp_root / "preview.pdf"
        render_pdf_from_html(
            html,
            pdf_path,
            base_url=str(html_path.resolve().parent),
        )
        page_images = _render_pdf_pages(
            pdf_path,
            visual_dir,
            scale=1.5,
            filename_pattern="page-{index:02d}.png",
        )
        _write_contact_sheet(page_images, output_path)
    return visual_dir


def render_marp(deck: DeckSpec, template: TemplatePackage, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    css_path = output_path.with_suffix(".css")
    css_path.write_text(build_marp_css(template), encoding="utf-8")
    output_path.write_text(build_marp_markdown(deck, template), encoding="utf-8")


def build_html_document(deck: DeckSpec, template: TemplatePackage) -> str:
    width, height = template.slide_size
    slides = "\n".join(
        _html_slide(deck, slide, template, index)
        for index, slide in enumerate(deck.slides, start=1)
    )
    return "\n".join(
        [
            "<!doctype html>",
            '<html lang="' + escape(deck.language or "en") + '">',
            "<head>",
            '<meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1">',
            f'<meta name="inkwell-slide-width-in" content="{width:.3f}">',
            f'<meta name="inkwell-slide-height-in" content="{height:.3f}">',
            f'<meta name="inkwell-slide-count" content="{len(deck.slides)}">',
            f"<title>{escape(deck.title)}</title>",
            "<style>",
            build_html_css(template),
            "</style>",
            "</head>",
            "<body>",
            '<main class="deck">',
            slides,
            "</main>",
            "</body>",
            "</html>",
        ]
    )


def build_html_css(template: TemplatePackage) -> str:
    if template.source_template is not None:
        return _source_template_css(template)
    width, height = template.slide_size
    title_points = float(template.style.get("type_scale", {}).get("title", 40))
    accent_rule = template.elements.get("shapes", {}).get("accent_rule", {})
    card = template.elements.get("shapes", {}).get("card", {})
    metric_card = template.elements.get("shapes", {}).get("metric_card", {})
    callout = template.elements.get("shapes", {}).get("callout", {})
    accent_height = float(accent_rule.get("height_in", 0.04))
    card_radius = float(card.get("radius_in", 0.08))
    card_stroke_width = float(card.get("stroke_width_px", 1))
    metric_radius = float(metric_card.get("radius_in", card_radius))
    metric_stroke_width = float(
        metric_card.get("stroke_width_px", card_stroke_width)
    )
    callout_width = float(callout.get("stroke_width_in", 0))
    return f"""
:root {{
{_css_variables(template)}
}}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; background: var(--color-background); }}
body {{ font-family: var(--font-body); color: var(--color-text); }}
@page {{ size: {width:.3f}in {height:.3f}in; margin: 0; }}
.deck {{ width: {width:.3f}in; margin: 0 auto; }}
.slide {{
  position: relative;
  width: {width:.3f}in;
  height: {height:.3f}in;
  padding: .48in .68in .20in;
  display: flex;
  flex-direction: column;
  overflow: visible;
  background: var(--color-background);
  color: var(--color-text);
  page-break-inside: avoid;
  break-inside: avoid;
  page-break-after: always;
  break-after: page;
}}
.slide::before {{
  content: "";
  position: absolute;
  inset: 0 0 auto 0;
  height: {accent_height:.3f}in;
  background: {_shape_color(template, "accent_rule", "fill", "accent")};
}}
.slide:last-child {{ page-break-after: auto; break-after: auto; }}
.eyebrow {{ {_html_text_style(template, "eyebrow", "eyebrow", "accent")} }}
h1, h2, h3, p {{ margin: 0; }}
figure {{ margin: 0; }}
h1 {{ {_html_text_style(template, "title", "title", "text")} line-height: 1.02; }}
.title-long {{ font-size: {title_points * .84 / 72:.3f}in; line-height: 1.06; }}
.title-xlong {{ font-size: {title_points * .72 / 72:.3f}in; line-height: 1.08; }}
.slide-head {{ flex: 0 0 auto; max-width: 92%; }}
.slide-head .eyebrow {{ margin-bottom: .08in; }}
.slide-head .subtitle {{ margin-top: .10in; }}
.section .slide-head h1 {{ font-size: var(--size-section-title); }}
.slide-content {{ flex: 1 1 auto; min-height: 0; margin-top: .26in; }}
.cover-stack, .section-stack, .statement-stack, .close-stack {{
  display: flex;
  flex-direction: column;
  justify-content: center;
  max-width: 76%;
  margin-top: 0;
  padding-bottom: .28in;
}}
.cover-stack .eyebrow, .section-stack .eyebrow {{ margin-bottom: .12in; }}
.cover-stack .subtitle, .section-stack .subtitle {{ margin-top: .18in; }}
.cover-meta {{ margin-top: .16in; display: flex; flex-direction: column; gap: .05in; }}
.statement-stack {{ max-width: 82%; align-self: center; }}
.statement-stack .body, .close-stack .body {{ margin-top: .24in; }}
.content-grid {{
  display: grid;
  grid-template-columns: minmax(0, 3fr) minmax(1.7in, 1fr);
  gap: .30in;
  align-items: start;
}}
.content-grid.single {{ grid-template-columns: minmax(0, 1fr); }}
.two-column-grid, .comparison-grid {{
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: .34in;
  align-items: start;
}}
.column-block h2 {{ font-family: var(--font-heading); font-size: .25in; color: var(--color-muted); margin-bottom: .12in; }}
.body, .body li {{ {_html_text_style(template, "body", "body", "text")} line-height: 1.38; }}
.body p + p {{ margin-top: .08in; }}
.body ul {{ margin: 0; padding-left: .25in; }}
.body li + li {{ margin-top: .05in; }}
.subtitle {{ {_html_text_style(template, "subtitle", "subtitle", "muted")} line-height: 1.25; }}
.small, .caption, .footer {{ {_html_text_style(template, "small", "small", "muted")} line-height: 1.3; }}
.card {{
  background: {_shape_color(template, "card", "fill", "surface")};
  border: {card_stroke_width:g}px solid {_shape_color(template, "card", "stroke", "rule")};
  border-radius: {card_radius:.3f}in;
  padding: .20in;
}}
.content-grid aside.card {{
  border-left: {callout_width:.3f}in solid {_shape_color(template, "callout", "stroke", "accent")};
  background: {_shape_color(template, "callout", "fill", "surface")};
}}
.card h2 {{ font-family: var(--font-heading); font-size: .24in; margin-bottom: .10in; }}
.metrics-stack {{ display: flex; flex-direction: column; gap: .24in; }}
.metric-grid {{
  display: flex;
  gap: .14in;
}}
.metric-card {{
  flex: 1 1 0;
  min-width: 0;
  min-height: 1.42in;
  background: {_shape_color(template, "metric_card", "fill", "surface")};
  border: {metric_stroke_width:g}px solid {_shape_color(template, "metric_card", "stroke", "rule")};
  border-radius: {metric_radius:.3f}in;
}}
.metric-value {{ font-family: var(--font-heading); font-size: var(--size-metric); line-height: 1; color: var(--color-accent); }}
.metric-label {{ margin-top: .08in; color: var(--color-muted); font-size: var(--size-small); text-transform: uppercase; letter-spacing: .04em; }}
.metric-delta {{ margin-top: .04in; font-size: var(--size-small); color: var(--color-accent-alt); }}
.chart-stack {{ display: flex; flex-direction: column; min-height: 0; }}
.media-stack {{ display: block; flex: 0 0 auto; min-height: auto; }}
.chart-frame {{ flex: 1 1 auto; min-height: 0; }}
.chart-frame svg {{ display: block; width: 100%; height: 100%; max-height: 4.15in; }}
.quote-text {{ font-family: var(--font-heading); font-size: var(--size-quote); line-height: 1.14; }}
.chart-svg text {{ font-family: var(--font-body); fill: var(--color-muted); }}
.media-grid {{
  height: 4.10in;
  display: flex;
  gap: .14in;
  align-items: stretch;
}}
.screenshot-frame {{
  flex: 1 1 0;
  min-width: 0;
  height: 4.10in;
  padding: .12in;
  display: block;
  page-break-inside: avoid;
  break-inside: avoid;
  overflow: hidden;
  background: var(--color-surface);
  border-radius: {card_radius:.3f}in;
}}
.screenshot-frame img {{ display: block; width: 100%; height: 3.68in; }}
.fit-contain {{ object-fit: contain; }}
.fit-cover {{ object-fit: cover; }}
.media-label {{ flex: 0 0 auto; margin-top: .06in; text-align: center; }}
.caption {{ flex: 0 0 auto; margin-top: .10in; }}
.footer {{
  flex: 0 0 auto;
  margin-top: auto;
  padding-top: .12in;
  display: flex;
  justify-content: space-between;
}}
""".strip()


def _source_template_css(template: TemplatePackage) -> str:
    if template.source_template is None:
        raise RenderError("HTML-native style has no source template")
    source = template.source_template.read_text(encoding="utf-8")
    match = re.search(r"<style(?:\s[^>]*)?>(.*?)</style>", source, re.DOTALL | re.IGNORECASE)
    if not match:
        raise RenderError(f"source template has no <style> block: {template.source_template}")
    css = match.group(1).strip()
    font_dir = template.source_template.parent.parent / "fonts"

    def absolute_font_url(url_match: re.Match[str]) -> str:
        relative = url_match.group(1)
        return f'url("{(font_dir / relative).resolve().as_uri()}")'

    css = re.sub(r'url\(["\']?\.\./fonts/([^"\')]+)["\']?\)', absolute_font_url, css)
    return css


def build_marp_css(template: TemplatePackage) -> str:
    css = re.sub(r"(?<![\w-])\.slide(?![\w-])", "section", build_html_css(template))
    return (
        f"/* @theme {template.theme_name} */\n"
        "@import 'default';\n"
        f"{css}\n"
    )


def build_marp_markdown(deck: DeckSpec, template: TemplatePackage) -> str:
    lines = [
        "---",
        "marp: true",
        f"theme: {template.theme_name}",
        "paginate: false",
        "html: true",
        "---",
        "",
    ]
    for index, slide in enumerate(deck.slides, start=1):
        if index > 1:
            lines.extend(["", "---", ""])
        lines.append(f"<!-- _class: role-{slide.role} {slide.role} -->")
        lines.append(_html_slide_inner(deck, slide, template, index))
    return "\n".join(lines).rstrip() + "\n"


def _html_slide(
    deck: DeckSpec,
    slide: SlideSpec,
    template: TemplatePackage,
    index: int,
) -> str:
    classes = f"slide role-{slide.role} {slide.role}"
    return (
        f'<section class="{classes}" aria-label="{escape(slide.title)}">\n'
        f"{_html_slide_inner(deck, slide, template, index)}\n"
        "</section>"
    )


def _html_slide_inner(
    deck: DeckSpec,
    slide: SlideSpec,
    template: TemplatePackage,
    index: int,
) -> str:
    role = slide.role
    parts: list[str] = []
    if role in {"cover", "section"}:
        stack_class = "cover-stack" if role == "cover" else "section-stack"
        content = [
            _html_cover_logo(slide) if role == "cover" else "",
            _html_text(slide.eyebrow or deck.subtitle, "eyebrow"),
            _html_title(slide.title),
            _html_text(slide.subtitle, "subtitle"),
            _html_lines(slide.body, "small cover-meta", as_list=False),
        ]
        parts.append(
            f'<div class="slide-content {stack_class}">'
            f'{"".join(part for part in content if part)}</div>'
        )
    elif role == "statement":
        body = _html_lines(
            _body_lines(slide, include_subtitle=True),
            "body",
            as_list=False,
        )
        parts.append(
            f'<div class="slide-content statement-stack">'
            f"{_html_title(slide.title)}{body}</div>"
        )
    elif role == "content":
        parts.append(_html_header(slide))
        body = _html_lines(
            _body_lines(slide, include_subtitle=True),
            "body",
            as_list=len(slide.body) > 1,
        )
        aside = (
            f'<aside class="card"><p class="small">{escape(slide.takeaway)}</p></aside>'
            if slide.takeaway
            else ""
        )
        grid_class = "content-grid" if aside else "content-grid single"
        parts.append(
            f'<div class="slide-content {grid_class}">'
            f"<div>{body}</div>{aside}</div>"
        )
    elif role == "close":
        body = _html_lines(
            _body_lines(slide, include_subtitle=True),
            "body",
            as_list=len(slide.body) > 1,
        )
        parts.append(
            f'<div class="slide-content close-stack">'
            f"{_html_title(slide.title)}{body}</div>"
        )
    elif role == "two-column":
        parts.append(_html_header(slide))
        columns = "".join(_html_column(block) for block in _two_blocks(slide))
        parts.append(f'<div class="slide-content two-column-grid">{columns}</div>')
    elif role == "comparison":
        parts.append(_html_header(slide))
        cards = "".join(
            '<article class="card">'
            f"<h2>{escape(block.title)}</h2>"
            f'{_html_lines(block.body, "body", as_list=len(block.body) > 1)}'
            "</article>"
            for block in _comparison_blocks(slide)
        )
        parts.append(f'<div class="slide-content comparison-grid">{cards}</div>')
    elif role == "metrics":
        parts.append(_html_header(slide))
        metrics = _html_metrics(slide)
        body = _html_lines(_body_lines(slide), "body", as_list=len(slide.body) > 1)
        parts.append(
            '<div class="slide-content metrics-stack">'
            f'<div class="metric-grid metrics-{len(slide.metrics)}">'
            f"{metrics}</div>{body}</div>"
        )
    elif role == "chart":
        parts.append(_html_header(slide))
        if slide.chart:
            chart_body = f'<div class="chart-frame">{svg_chart(slide.chart, template)}</div>'
        else:
            chart_body = _html_lines(_body_lines(slide), "body", as_list=False)
        caption = slide.caption or (slide.chart.source if slide.chart else "")
        parts.append(
            '<div class="slide-content chart-stack">'
            f"{chart_body}{_html_text(caption, 'caption')}</div>"
        )
    elif role == "visual":
        parts.append(_html_header(slide))
        visual_body = (
            render_visual_svg(slide.visual, template) if slide.visual else ""
        )
        parts.append(
            '<div class="slide-content chart-stack">'
            f'<div class="chart-frame">{visual_body}</div>'
            f"{_html_text(slide.caption, 'caption')}</div>"
        )
    elif role == "image":
        parts.append(_html_header(slide))
        parts.append(_html_images(slide))
    elif role == "quote":
        parts.append(
            '<div class="slide-content statement-stack">'
            f'{_html_text(slide.quote or slide.title, "quote-text")}'
            f'{_html_text(slide.attribution, "small")}</div>'
        )
    footer = _html_footer(deck, index)
    if footer:
        parts.append(footer)
    return "\n".join(part for part in parts if part)


def svg_chart(chart: ChartSpec, template: TemplatePackage) -> str:
    if chart.type == "bar":
        return _svg_bar(chart, template)
    if chart.type == "line":
        return _svg_line(chart, template)
    if chart.type == "donut":
        return _svg_donut(chart, template)
    if chart.type == "candlestick":
        return _svg_candlestick(chart, template)
    return _svg_waterfall(chart, template)


def _svg_bar(chart: ChartSpec, template: TemplatePackage) -> str:
    width, height = 820, 360
    left, top, right, bottom = 62, 22, 24, 54
    plot_w = width - left - right
    plot_h = height - top - bottom
    values = [value for series in chart.series for value in series.values]
    max_value = max(max(values, default=1.0), 0.0)
    min_value = min(min(values, default=0.0), 0.0)
    span = max(max_value - min_value, 1.0)
    zero_y = top + plot_h - ((0.0 - min_value) / span) * plot_h
    group_w = plot_w / len(chart.categories)
    bar_w = group_w / (len(chart.series) + 1)
    palette = _palette(template)
    parts = [_svg_open(width, height, chart.type)]
    parts.append(f'<line x1="{left}" y1="{zero_y:.1f}" x2="{width - right}" y2="{zero_y:.1f}" stroke="{_color(template, "rule")}"/>')
    for category_index, category in enumerate(chart.categories):
        x0 = left + category_index * group_w
        parts.append(f'<text x="{x0 + group_w / 2:.1f}" y="{height - 20}" text-anchor="middle" font-size="12">{escape(category)}</text>')
        for series_index, series in enumerate(chart.series):
            value = series.values[category_index]
            value_y = top + plot_h - ((value - min_value) / span) * plot_h
            x = x0 + (series_index + 0.5) * bar_w
            y = min(value_y, zero_y)
            bar_h = abs(value_y - zero_y)
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w * .72:.1f}" height="{bar_h:.1f}" fill="{palette[series_index % len(palette)]}"/>')
    return "".join(parts) + "</svg>"


def _svg_line(chart: ChartSpec, template: TemplatePackage) -> str:
    width, height = 820, 360
    left, top, right, bottom = 62, 24, 26, 54
    plot_w = width - left - right
    plot_h = height - top - bottom
    values = [value for series in chart.series for value in series.values]
    max_value = max(max(values, default=1.0), 1.0)
    min_value = min(min(values, default=0.0), 0.0)
    span = max(max_value - min_value, 1.0)
    palette = _palette(template)
    parts = [_svg_open(width, height, chart.type)]
    parts.append(f'<line x1="{left}" y1="{top + plot_h}" x2="{width - right}" y2="{top + plot_h}" stroke="{_color(template, "rule")}"/>')
    for category_index, category in enumerate(chart.categories):
        x = left + (plot_w * category_index / max(1, len(chart.categories) - 1))
        parts.append(f'<text x="{x:.1f}" y="{height - 20}" text-anchor="middle" font-size="12">{escape(category)}</text>')
    for series_index, series in enumerate(chart.series):
        points: list[str] = []
        for value_index, value in enumerate(series.values):
            x = left + (plot_w * value_index / max(1, len(chart.categories) - 1))
            y = top + plot_h - ((value - min_value) / span) * plot_h
            points.append(f"{x:.1f},{y:.1f}")
        color = palette[series_index % len(palette)]
        parts.append(f'<polyline points="{" ".join(points)}" fill="none" stroke="{color}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>')
        for point in points:
            x_str, y_str = point.split(",")
            parts.append(f'<circle cx="{x_str}" cy="{y_str}" r="4.5" fill="{color}"/>')
    return "".join(parts) + "</svg>"


def _svg_donut(chart: ChartSpec, template: TemplatePackage) -> str:
    width, height = 820, 360
    cx, cy, radius = 260, 178, 110
    values = [max(value, 0.0) for value in chart.series[0].values]
    total = sum(values) or 1.0
    circumference = 2 * math.pi * radius
    palette = _palette(template)
    parts = [_svg_open(width, height, chart.type)]
    offset = 0.0
    for index, value in enumerate(values):
        dash = value / total * circumference
        color = palette[index % len(palette)]
        parts.append(
            f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="{color}" '
            f'stroke-width="42" stroke-dasharray="{dash:.2f} {circumference - dash:.2f}" '
            f'stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 {cx} {cy})"/>'
        )
        offset += dash
    for index, category in enumerate(chart.categories):
        y = 82 + index * 34
        color = palette[index % len(palette)]
        parts.append(f'<rect x="470" y="{y - 12}" width="16" height="16" rx="3" fill="{color}"/>')
        parts.append(f'<text x="498" y="{y + 2}" font-size="15">{escape(category)} ({values[index]:g})</text>')
    return "".join(parts) + "</svg>"


def _svg_candlestick(chart: ChartSpec, template: TemplatePackage) -> str:
    width, height = 820, 360
    left, top, right, bottom = 62, 24, 26, 54
    plot_w = width - left - right
    plot_h = height - top - bottom
    series = {item.name.lower(): item.values for item in chart.series}
    values = [value for values in series.values() for value in values]
    low_value = min(values)
    high_value = max(values)
    span = max(high_value - low_value, 1.0)

    def y(value: float) -> float:
        return top + plot_h - ((value - low_value) / span) * plot_h

    step = plot_w / len(chart.categories)
    parts = [_svg_open(width, height, chart.type)]
    for index, category in enumerate(chart.categories):
        x = left + step * (index + 0.5)
        open_value = series["open"][index]
        high = series["high"][index]
        low = series["low"][index]
        close = series["close"][index]
        rising = close >= open_value
        color = _color(template, "accent" if rising else "accent_alt")
        body_top = min(y(open_value), y(close))
        body_height = max(abs(y(open_value) - y(close)), 3)
        parts.extend(
            [
                f'<line x1="{x:.1f}" y1="{y(high):.1f}" x2="{x:.1f}" '
                f'y2="{y(low):.1f}" stroke="{color}" stroke-width="3"/>',
                f'<rect x="{x - step * .18:.1f}" y="{body_top:.1f}" '
                f'width="{step * .36:.1f}" height="{body_height:.1f}" '
                f'fill="{color}" fill-opacity="{1 if rising else .35:.2f}" '
                f'stroke="{color}"/>',
                f'<text x="{x:.1f}" y="{height - 20}" text-anchor="middle" '
                f'font-size="12">{escape(category)}</text>',
            ]
        )
    return "".join(parts) + "</svg>"


def _svg_waterfall(chart: ChartSpec, template: TemplatePackage) -> str:
    width, height = 820, 360
    left, top, right, bottom = 62, 24, 26, 54
    plot_w = width - left - right
    plot_h = height - top - bottom
    values = chart.series[0].values
    totals: list[tuple[float, float]] = []
    running = 0.0
    for index, value in enumerate(values):
        if index == 0 or index == len(values) - 1:
            start, end = 0.0, value
            running = value
        else:
            start, end = running, running + value
            running = end
        totals.append((start, end))
    axis_values = [number for pair in totals for number in pair]
    low_value = min(min(axis_values), 0.0)
    high_value = max(max(axis_values), 0.0)
    span = max(high_value - low_value, 1.0)

    def y(value: float) -> float:
        return top + plot_h - ((value - low_value) / span) * plot_h

    step = plot_w / len(chart.categories)
    parts = [_svg_open(width, height, chart.type)]
    for index, (category, (start, end)) in enumerate(
        zip(chart.categories, totals)
    ):
        x = left + index * step + step * .18
        y_top = min(y(start), y(end))
        bar_height = max(abs(y(start) - y(end)), 3)
        token = "accent" if end >= start else "accent_alt"
        parts.extend(
            [
                f'<rect x="{x:.1f}" y="{y_top:.1f}" width="{step * .64:.1f}" '
                f'height="{bar_height:.1f}" fill="{_color(template, token)}"/>',
                f'<text x="{x + step * .32:.1f}" y="{height - 20}" '
                f'text-anchor="middle" font-size="12">{escape(category)}</text>',
            ]
        )
        if index < len(totals) - 1:
            next_x = left + (index + 1) * step + step * .18
            parts.append(
                f'<line x1="{x + step * .64:.1f}" y1="{y(end):.1f}" '
                f'x2="{next_x:.1f}" y2="{y(end):.1f}" '
                f'stroke="{_color(template, "rule")}"/>'
            )
    return "".join(parts) + "</svg>"


def _svg_open(width: int, height: int, chart_type: str) -> str:
    return (
        f'<svg class="chart-svg" data-chart-type="{chart_type}" '
        f'xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {width} {height}" role="img">'
    )


def _html_title(text: str) -> str:
    if not text:
        return ""
    units = sum(1.0 if ord(character) > 127 else 0.5 for character in text)
    if units > 32:
        length_class = " title-xlong"
    elif units > 20:
        length_class = " title-long"
    else:
        length_class = ""
    return f'<h1 class="{length_class.strip()}">{escape(text)}</h1>'


def _html_text(text: str, class_name: str) -> str:
    if not text:
        return ""
    return f'<p class="{class_name}">{escape(text)}</p>'


def _html_header(slide: SlideSpec) -> str:
    eyebrow = _html_text(slide.eyebrow, "eyebrow")
    subtitle = _html_text(slide.subtitle, "subtitle")
    return f'<header class="slide-head">{eyebrow}{_html_title(slide.title)}{subtitle}</header>'


def _html_lines(lines: tuple[str, ...], class_name: str, as_list: bool) -> str:
    if as_list:
        items = "".join(f"<li>{escape(line)}</li>" for line in lines)
        return f'<div class="{class_name}"><ul>{items}</ul></div>'
    paragraphs = "".join(f"<p>{escape(line)}</p>" for line in lines)
    return f'<div class="{class_name}">{paragraphs}</div>'


def _html_column(block: TextBlock) -> str:
    body = _html_lines(block.body, "body", as_list=len(block.body) > 1)
    return (
        '<article class="column-block">'
        f"<h2>{escape(block.title)}</h2>{body}</article>"
    )


def _html_metrics(slide: SlideSpec) -> str:
    if not slide.metrics:
        return ""
    cards = []
    for metric in slide.metrics:
        cards.append(
            '<article class="card metric-card">'
            f'<div class="metric-value">{escape(metric.value)}</div>'
            f'<div class="metric-label">{escape(metric.label)}</div>'
            f'<div class="metric-delta">{escape(metric.delta)}</div>'
            "</article>"
        )
    return "".join(cards)


def _html_images(slide: SlideSpec) -> str:
    panels = []
    for image in slide.images:
        if image is None:
            continue
        src = _image_source(image.src, image.path)
        alt = escape(image.alt or image.label or slide.title)
        label = _html_text(image.label, "small media-label")
        panels.append(
            f'<figure class="screenshot-frame" data-media-kind="{image.kind}">'
            f'<img class="fit-{image.fit}" src="{escape(src)}" alt="{alt}" '
            f'style="object-position:{escape(image.position)}">{label}</figure>'
        )
    count = len(panels)
    caption = _html_text(slide.caption, "caption")
    return (
        '<div class="slide-content media-stack">'
        f'<div class="media-grid panels-{count}">{"".join(panels)}</div>'
        f"{caption}</div>"
    )


def _html_cover_logo(slide: SlideSpec) -> str:
    logo = next((image for image in slide.images if image.kind == "logo"), None)
    if logo is None:
        return ""
    src = _image_source(logo.src, logo.path)
    alt = escape(logo.alt or logo.label or "")
    return f'<img class="brand-logo" src="{escape(src)}" alt="{alt}">'


def _html_footer(deck: DeckSpec, index: int) -> str:
    if not deck.footer.enabled:
        return ""
    left = escape(deck.footer.text)
    right = escape(str(index)) if deck.footer.page_numbers else ""
    return f'<div class="footer"><span>{left}</span><span>{right}</span></div>'


def _image_source(src: str, path: Path | None) -> str:
    if path is None or not path.is_file():
        raise RenderError(f"image not found: {path or src}")
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _css_variables(template: TemplatePackage) -> str:
    colors = template.style.get("colors", {})
    fonts = template.style.get("fonts", {})
    scale = template.style.get("type_scale", {})
    variables = {
        "color-background": colors.get("background", "#FFFFFF"),
        "color-surface": colors.get("surface", "#F4F4F4"),
        "color-surface-alt": colors.get("surface_alt", "#E8E8E8"),
        "color-text": colors.get("text", "#111111"),
        "color-muted": colors.get("muted", "#666666"),
        "color-accent": colors.get("accent", "#2255CC"),
        "color-accent-alt": colors.get("accent_alt", colors.get("accent", "#2255CC")),
        "color-rule": colors.get("rule", "#DDDDDD"),
        "font-heading": _css_font(fonts.get("heading", "Aptos")),
        "font-body": _css_font(fonts.get("body", "Aptos")),
        "font-mono": _css_font(fonts.get("mono", "Menlo")),
        "size-eyebrow": f'{float(scale.get("eyebrow", 11)) / 72:.3f}in',
        "size-title": f'{float(scale.get("title", 40)) / 72:.3f}in',
        "size-section-title": f'{float(scale.get("section_title", 46)) / 72:.3f}in',
        "size-subtitle": f'{float(scale.get("subtitle", 21)) / 72:.3f}in',
        "size-body": f'{float(scale.get("body", 17)) / 72:.3f}in',
        "size-small": f'{float(scale.get("small", 10)) / 72:.3f}in',
        "size-metric": f'{float(scale.get("metric", 32)) / 72:.3f}in',
        "size-quote": f'{float(scale.get("quote", 30)) / 72:.3f}in',
    }
    return "\n".join(f"  --{key}: {value};" for key, value in variables.items())


def _css_font(name: str) -> str:
    escaped = name.replace('"', "")
    return f'"{escaped}", sans-serif'


def _html_text_style(
    template: TemplatePackage,
    name: str,
    default_size: str,
    default_color: str,
) -> str:
    value = template.elements.get("text", {}).get(name, {})
    font = str(value.get("font", "body"))
    size = str(value.get("size", default_size))
    color = str(value.get("color", default_color))
    declarations = [
        f"font-family: var(--font-{font});",
        f"font-size: var(--size-{size});",
        f"color: var(--color-{color});",
    ]
    if "weight" in value:
        declarations.append(f"font-weight: {int(value['weight'])};")
    elif bool(value.get("bold", False)):
        declarations.append("font-weight: 700;")
    if bool(value.get("uppercase", False)):
        declarations.append("text-transform: uppercase;")
    if "letter_spacing" in value:
        declarations.append(f"letter-spacing: {float(value['letter_spacing']):.3f}em;")
    return " ".join(declarations)


def _shape_color(
    template: TemplatePackage,
    shape: str,
    property_name: str,
    default_token: str,
) -> str:
    value = template.elements.get("shapes", {}).get(shape, {})
    token = str(value.get(property_name, default_token))
    return f"var(--color-{token})"


def _body_lines(slide: SlideSpec, include_subtitle: bool = False) -> tuple[str, ...]:
    lines: list[str] = []
    if include_subtitle and slide.subtitle:
        lines.append(slide.subtitle)
    lines.extend(slide.body)
    if slide.takeaway and not slide.body:
        lines.append(slide.takeaway)
    return tuple(lines)


def _two_blocks(slide: SlideSpec) -> tuple[TextBlock, TextBlock]:
    if len(slide.columns) == 2:
        return slide.columns[0], slide.columns[1]
    midpoint = max(1, math.ceil(len(slide.body) / 2))
    left = tuple(slide.body[:midpoint]) or (slide.subtitle or slide.takeaway,)
    right = tuple(slide.body[midpoint:]) or (slide.takeaway or slide.subtitle,)
    return (
        TextBlock("First", tuple(line for line in left if line)),
        TextBlock("Second", tuple(line for line in right if line)),
    )


def _comparison_blocks(slide: SlideSpec) -> tuple[TextBlock, TextBlock]:
    if len(slide.items) == 2:
        return slide.items[0], slide.items[1]
    if len(slide.columns) == 2:
        return slide.columns[0], slide.columns[1]
    return _two_blocks(slide)


def _color(template: TemplatePackage, key: str) -> str:
    return str(template.style.get("colors", {}).get(key, "#111111"))


def _palette(template: TemplatePackage) -> list[str]:
    palette = template.charts.get("palette", [])
    if isinstance(palette, list) and palette:
        return [str(color) for color in palette]
    return [_color(template, "accent"), _color(template, "accent_alt")]


def _clear_slides(presentation: Any) -> None:
    slide_id_list = presentation.slides._sldIdLst
    while len(slide_id_list):
        rel_id = slide_id_list[0].rId
        presentation.part.drop_rel(rel_id)
        del slide_id_list[0]


def _deck_base_url(deck: DeckSpec) -> str:
    return str(deck.source_path.resolve().parent if deck.source_path else Path.cwd())


def _render_pdf_pages(
    pdf_path: Path,
    output_dir: Path,
    *,
    scale: float,
    filename_pattern: str = "slide-{index:03d}.png",
) -> list[Path]:
    pdfium = require_pdfium()
    output_dir.mkdir(parents=True, exist_ok=True)
    document = pdfium.PdfDocument(str(pdf_path))
    paths: list[Path] = []
    try:
        for index in range(len(document)):
            page = document[index]
            bitmap = page.render(scale=scale)
            try:
                image = bitmap.to_pil()
                path = output_dir / filename_pattern.format(index=index + 1)
                image.save(path, format="PNG")
                paths.append(path)
            finally:
                bitmap.close()
                page.close()
    finally:
        document.close()
    if not paths:
        raise RenderError("HTML rendering produced no pages")
    return paths


def _write_raster_pptx(
    page_images: list[Path],
    output_path: Path,
    slide_size: tuple[float, float],
    *,
    slide_titles: tuple[str, ...],
) -> None:
    pptx = require_python_pptx()
    presentation = pptx.Presentation()
    _clear_slides(presentation)
    presentation.slide_width = int(slide_size[0] * 914400)
    presentation.slide_height = int(slide_size[1] * 914400)
    blank_layout = _blank_layout(presentation)
    for index, page_image in enumerate(page_images):
        slide = presentation.slides.add_slide(blank_layout)
        picture = slide.shapes.add_picture(
            str(page_image),
            0,
            0,
            width=presentation.slide_width,
            height=presentation.slide_height,
        )
        title = slide_titles[index] if index < len(slide_titles) else f"Slide {index + 1}"
        picture.name = title
        picture._element.nvPicPr.cNvPr.set("descr", title)
    presentation.save(str(output_path))


def _blank_layout(presentation: Any) -> Any:
    for layout in presentation.slide_layouts:
        if "blank" in layout.name.lower() or len(layout.placeholders) == 0:
            return layout
    raise RenderError("the default presentation has no blank layout")


def _write_contact_sheet(page_images: list[Path], output_path: Path) -> None:
    from PIL import Image, ImageDraw

    images = []
    for path in page_images:
        image = Image.open(path).convert("RGB")
        image.thumbnail((480, 270), Image.Resampling.LANCZOS)
        images.append(image)
    try:
        columns = 2 if len(images) <= 4 else 3
        rows = math.ceil(len(images) / columns)
        card_width = max(image.width for image in images)
        card_height = max(image.height for image in images) + 28
        gap = 20
        sheet = Image.new(
            "RGB",
            (
                columns * card_width + (columns + 1) * gap,
                rows * card_height + (rows + 1) * gap,
            ),
            "#E8E6DF",
        )
        draw = ImageDraw.Draw(sheet)
        for index, image in enumerate(images):
            column = index % columns
            row = index // columns
            x = gap + column * (card_width + gap)
            y = gap + row * (card_height + gap)
            sheet.paste(image, (x, y))
            draw.text((x, y + image.height + 6), f"{index + 1:02d}", fill="#333333")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        sheet.save(output_path, format="PNG")
    finally:
        for image in images:
            image.close()


def _slide_size_from_html(html: str) -> tuple[float, float]:
    width = _meta_float(html, "inkwell-slide-width-in")
    height = _meta_float(html, "inkwell-slide-height-in")
    if width <= 0 or height <= 0:
        raise RenderError("HTML slide dimensions must be positive")
    return width, height


def _meta_float(html: str, name: str) -> float:
    match = re.search(
        rf'<meta\s+name="{name}"\s+content="([^"]+)"\s*/?>',
        html,
        flags=re.IGNORECASE,
    )
    if not match:
        raise RenderError(f"HTML design source is missing {name!r} metadata")
    try:
        return float(match.group(1))
    except ValueError as exc:
        raise RenderError(f"HTML metadata {name!r} must be numeric") from exc


def _slide_titles_from_html(html: str) -> tuple[str, ...]:
    matches = re.findall(
        r'<section\b[^>]*\baria-label="([^"]*)"[^>]*>',
        html,
        flags=re.IGNORECASE,
    )
    return tuple(unescape(title) for title in matches)
