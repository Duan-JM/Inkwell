"""Render the shared semantic deck model to PPTX, HTML, PDF, and Marp."""

from __future__ import annotations

import base64
from html import escape
import math
import mimetypes
from pathlib import Path
from typing import Any

from .model import ChartSpec, DeckSpec, SlideSpec, TextBlock
from .pptxlib import require_python_pptx, require_weasyprint
from .templates import TemplatePackage, select_pptx_layout


class RenderError(RuntimeError):
    """Raised when a deck cannot be rendered."""


Region = tuple[float, float, float, float]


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
    pptx = require_python_pptx()
    presentation = (
        pptx.Presentation(str(template.base_pptx))
        if template.base_pptx
        else pptx.Presentation()
    )
    _clear_slides(presentation)
    if not template.base_pptx:
        width, height = template.slide_size
        presentation.slide_width = _emu(width)
        presentation.slide_height = _emu(height)

    for index, slide_spec in enumerate(deck.slides, start=1):
        layout = (
            select_pptx_layout(presentation, template, slide_spec.role)
            if template.base_pptx
            else _default_blank_layout(presentation)
        )
        slide = presentation.slides.add_slide(layout)
        _render_native_slide(presentation, slide, deck, slide_spec, template, index)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    presentation.save(str(output_path))


def render_html(deck: DeckSpec, template: TemplatePackage, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(build_html_document(deck, template), encoding="utf-8")


def render_pdf(deck: DeckSpec, template: TemplatePackage, output_path: Path) -> None:
    weasyprint = require_weasyprint()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    base_url = str(deck.source_path.parent if deck.source_path else Path.cwd())
    html = build_html_document(deck, template)
    try:
        weasyprint.HTML(string=html, base_url=base_url).write_pdf(str(output_path))
    except OSError as exc:
        raise RenderError(f"WeasyPrint failed to write PDF: {exc}") from exc


def render_marp(deck: DeckSpec, template: TemplatePackage, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    css_path = output_path.with_suffix(".css")
    css_path.write_text(build_marp_css(template), encoding="utf-8")
    output_path.write_text(build_marp_markdown(deck, template), encoding="utf-8")


def build_html_document(deck: DeckSpec, template: TemplatePackage) -> str:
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
    width, height = template.slide_size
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
  overflow: hidden;
  background: var(--color-background);
  color: var(--color-text);
  page-break-after: always;
  break-after: page;
}}
.slide:last-child {{ page-break-after: auto; break-after: auto; }}
.region {{ position: absolute; overflow: hidden; }}
.eyebrow {{ color: var(--color-accent-alt); font-size: var(--size-eyebrow); text-transform: uppercase; letter-spacing: .08em; font-weight: 700; }}
h1, h2, h3, p {{ margin: 0; }}
h1 {{ font-family: var(--font-heading); font-size: var(--size-title); line-height: 1.02; color: var(--color-text); }}
.section h1 {{ font-size: var(--size-section-title); }}
.subtitle {{ margin-top: .10in; color: var(--color-muted); font-size: var(--size-subtitle); line-height: 1.25; }}
.body, .body li {{ font-size: var(--size-body); line-height: 1.38; }}
.body ul {{ margin: 0; padding-left: .25in; }}
.small, .caption, .footer {{ color: var(--color-muted); font-size: var(--size-small); line-height: 1.3; }}
.card {{ background: var(--color-surface); border: 1px solid var(--color-rule); border-radius: .08in; padding: .20in; }}
.card h2 {{ font-family: var(--font-heading); font-size: .24in; margin-bottom: .10in; }}
.metric-value {{ font-family: var(--font-heading); font-size: var(--size-metric); line-height: 1; color: var(--color-accent); }}
.metric-label {{ margin-top: .08in; color: var(--color-muted); font-size: var(--size-small); text-transform: uppercase; letter-spacing: .04em; }}
.metric-delta {{ margin-top: .04in; font-size: var(--size-small); color: var(--color-accent-alt); }}
.quote-text {{ font-family: var(--font-heading); font-size: var(--size-quote); line-height: 1.14; }}
.chart-svg text {{ font-family: var(--font-body); fill: var(--color-muted); }}
.footer {{ position: absolute; left: 7%; right: 7%; bottom: .18in; display: flex; justify-content: space-between; }}
img.fit {{ width: 100%; height: 100%; object-fit: contain; }}
""".strip()


def build_marp_css(template: TemplatePackage) -> str:
    width, height = template.slide_size
    return f"""
/* @theme {template.theme_name} */
@import 'default';
:root {{
{_css_variables(template)}
}}
section {{
  position: relative;
  width: {width:.3f}in;
  height: {height:.3f}in;
  overflow: hidden;
  background: var(--color-background);
  color: var(--color-text);
  font-family: var(--font-body);
  padding: 0;
}}
.region {{ position: absolute; overflow: hidden; }}
.eyebrow {{ color: var(--color-accent-alt); font-size: var(--size-eyebrow); text-transform: uppercase; letter-spacing: .08em; font-weight: 700; }}
h1, h2, h3, p {{ margin: 0; }}
h1 {{ font-family: var(--font-heading); font-size: var(--size-title); line-height: 1.02; color: var(--color-text); }}
section.section h1 {{ font-size: var(--size-section-title); }}
.subtitle {{ margin-top: .10in; color: var(--color-muted); font-size: var(--size-subtitle); line-height: 1.25; }}
.body, .body li {{ font-size: var(--size-body); line-height: 1.38; }}
.body ul {{ margin: 0; padding-left: .25in; }}
.small, .caption, .footer {{ color: var(--color-muted); font-size: var(--size-small); line-height: 1.3; }}
.card {{ background: var(--color-surface); border: 1px solid var(--color-rule); border-radius: .08in; padding: .20in; }}
.card h2 {{ font-family: var(--font-heading); font-size: .24in; margin-bottom: .10in; }}
.metric-value {{ font-family: var(--font-heading); font-size: var(--size-metric); line-height: 1; color: var(--color-accent); }}
.metric-label {{ margin-top: .08in; color: var(--color-muted); font-size: var(--size-small); text-transform: uppercase; letter-spacing: .04em; }}
.metric-delta {{ margin-top: .04in; font-size: var(--size-small); color: var(--color-accent-alt); }}
.quote-text {{ font-family: var(--font-heading); font-size: var(--size-quote); line-height: 1.14; }}
.chart-svg text {{ font-family: var(--font-body); fill: var(--color-muted); }}
.footer {{ position: absolute; left: 7%; right: 7%; bottom: .18in; display: flex; justify-content: space-between; }}
img.fit {{ width: 100%; height: 100%; object-fit: contain; }}
""".strip() + "\n"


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


def _render_native_slide(
    presentation: Any,
    slide: Any,
    deck: DeckSpec,
    slide_spec: SlideSpec,
    template: TemplatePackage,
    index: int,
) -> None:
    symbols = _pptx_symbols()
    if template.kind != "pptx" or bool(template.manifest.get("apply_background")):
        _add_background(presentation, slide, template, symbols)
    _add_accent_rule(presentation, slide, template, symbols)
    regions = _regions(template, slide_spec.role)
    role = slide_spec.role

    if role in {"cover", "section"}:
        _add_text(slide, presentation, template, regions.get("eyebrow"), [slide_spec.eyebrow or deck.subtitle], "eyebrow", symbols)
        _add_text(slide, presentation, template, regions.get("title"), [slide_spec.title], "title", symbols)
        _add_text(slide, presentation, template, regions.get("subtitle") or regions.get("body"), _body_lines(slide_spec, include_subtitle=True), "subtitle", symbols)
    elif role == "statement":
        _add_text(slide, presentation, template, regions.get("title"), [slide_spec.title], "title", symbols)
        _add_text(slide, presentation, template, regions.get("body"), _body_lines(slide_spec, include_subtitle=True), "body", symbols)
    elif role in {"content", "close"}:
        _add_text(slide, presentation, template, regions.get("title"), [slide_spec.title], "title", symbols)
        _add_text(slide, presentation, template, regions.get("body"), _body_lines(slide_spec, include_subtitle=True), "body", symbols, bullet=len(slide_spec.body) > 1)
        if slide_spec.takeaway and regions.get("aside"):
            _add_card(slide, presentation, template, regions["aside"], symbols)
            _add_text(slide, presentation, template, _inset(regions["aside"], 0.04), [slide_spec.takeaway], "small", symbols)
    elif role == "two-column":
        _add_text(slide, presentation, template, regions.get("title"), [slide_spec.title], "title", symbols)
        columns = _two_blocks(slide_spec)
        _render_native_block(slide, presentation, template, columns[0], regions.get("left_title"), regions.get("left_body"), symbols)
        _render_native_block(slide, presentation, template, columns[1], regions.get("right_title"), regions.get("right_body"), symbols)
    elif role == "comparison":
        _add_text(slide, presentation, template, regions.get("title"), [slide_spec.title], "title", symbols)
        blocks = _comparison_blocks(slide_spec)
        for block, key in zip(blocks, ("left_card", "right_card")):
            region = regions.get(key)
            if region:
                _add_card(slide, presentation, template, region, symbols)
                inner = _inset(region, 0.035)
                title_region = (inner[0], inner[1], inner[2], 0.12)
                body_region = (inner[0], inner[1] + 0.13, inner[2], max(0.05, inner[3] - 0.13))
                _render_native_block(slide, presentation, template, block, title_region, body_region, symbols)
    elif role == "metrics":
        _add_text(slide, presentation, template, regions.get("title"), [slide_spec.title], "title", symbols)
        _render_native_metrics(slide, presentation, template, slide_spec, regions.get("metrics"), symbols)
        _add_text(slide, presentation, template, regions.get("body"), _body_lines(slide_spec), "body", symbols)
    elif role == "chart":
        _add_text(slide, presentation, template, regions.get("title"), [slide_spec.title], "title", symbols)
        if slide_spec.chart:
            _add_native_chart(slide, presentation, template, slide_spec.chart, regions.get("chart"), symbols)
        else:
            _add_text(slide, presentation, template, regions.get("chart"), _body_lines(slide_spec), "body", symbols)
        caption = slide_spec.caption or (slide_spec.chart.source if slide_spec.chart else "")
        _add_text(slide, presentation, template, regions.get("caption"), [caption], "small", symbols)
    elif role == "image":
        _add_text(slide, presentation, template, regions.get("title"), [slide_spec.title], "title", symbols)
        if slide_spec.image:
            _add_native_image(slide, presentation, template, slide_spec, regions.get("image"), symbols)
        _add_text(slide, presentation, template, regions.get("caption"), [slide_spec.caption], "small", symbols)
    elif role == "quote":
        quote = slide_spec.quote or slide_spec.title
        _add_text(slide, presentation, template, regions.get("quote"), [quote], "quote", symbols)
        _add_text(slide, presentation, template, regions.get("attribution"), [slide_spec.attribution], "small", symbols)

    _add_footer(presentation, slide, deck, template, index, symbols)


def _render_native_block(
    slide: Any,
    presentation: Any,
    template: TemplatePackage,
    block: TextBlock,
    title_region: Region | None,
    body_region: Region | None,
    symbols: dict[str, Any],
) -> None:
    _add_text(slide, presentation, template, title_region, [block.title], "subtitle", symbols)
    _add_text(slide, presentation, template, body_region, block.body, "body", symbols, bullet=len(block.body) > 1)


def _render_native_metrics(
    slide: Any,
    presentation: Any,
    template: TemplatePackage,
    slide_spec: SlideSpec,
    region: Region | None,
    symbols: dict[str, Any],
) -> None:
    metrics = slide_spec.metrics
    if not metrics or not region:
        return
    gap = 0.015
    width = (region[2] - gap * (len(metrics) - 1)) / len(metrics)
    for index, metric in enumerate(metrics):
        card_region = (region[0] + index * (width + gap), region[1], width, region[3])
        _add_card(slide, presentation, template, card_region, symbols)
        inner = _inset(card_region, 0.025)
        _add_text(slide, presentation, template, (inner[0], inner[1], inner[2], 0.10), [metric.value], "metric", symbols)
        _add_text(slide, presentation, template, (inner[0], inner[1] + 0.12, inner[2], 0.07), [metric.label], "small", symbols)
        if metric.delta:
            _add_text(slide, presentation, template, (inner[0], inner[1] + 0.19, inner[2], 0.06), [metric.delta], "small", symbols)


def _add_native_chart(
    slide: Any,
    presentation: Any,
    template: TemplatePackage,
    chart: ChartSpec,
    region: Region | None,
    symbols: dict[str, Any],
) -> None:
    if not region:
        return
    x, y, width, height = _emu_box(presentation, region)
    chart_data = symbols["CategoryChartData"]()
    chart_data.categories = list(chart.categories)
    for series in chart.series:
        chart_data.add_series(series.name, list(series.values))

    if chart.type == "bar":
        chart_type = symbols["XL_CHART_TYPE"].COLUMN_CLUSTERED
    elif chart.type == "line":
        chart_type = symbols["XL_CHART_TYPE"].LINE_MARKERS
    else:
        chart_type = symbols["XL_CHART_TYPE"].DOUGHNUT
    chart_frame = slide.shapes.add_chart(chart_type, x, y, width, height, chart_data)
    chart_obj = chart_frame.chart
    chart_obj.has_title = False
    chart_obj.has_legend = len(chart.series) > 1 or chart.type == "donut"
    if chart_obj.has_legend:
        chart_obj.legend.include_in_layout = False
    if chart.type == "donut":
        chart_obj.plots[0].hole_size = int(template.charts.get("donut", {}).get("hole_size", 58))
    if chart.type == "bar":
        chart_obj.plots[0].gap_width = int(template.charts.get("bar", {}).get("gap_width", 60))
    _theme_native_chart(chart_obj, chart, template, symbols)


def _theme_native_chart(
    chart_obj: Any,
    chart: ChartSpec,
    template: TemplatePackage,
    symbols: dict[str, Any],
) -> None:
    palette = _palette(template)
    if chart.type == "donut":
        for index, point in enumerate(chart_obj.series[0].points):
            point.format.fill.solid()
            point.format.fill.fore_color.rgb = _rgb_hex(palette[index % len(palette)], symbols)
        return
    for index, series in enumerate(chart_obj.series):
        color = _rgb_hex(palette[index % len(palette)], symbols)
        if chart.type == "line":
            series.format.line.color.rgb = color
            series.format.line.width = symbols["Pt"](float(template.charts.get("line", {}).get("width_pt", 2.25)))
        else:
            series.format.fill.solid()
            series.format.fill.fore_color.rgb = color


def _add_native_image(
    slide: Any,
    presentation: Any,
    template: TemplatePackage,
    slide_spec: SlideSpec,
    region: Region | None,
    symbols: dict[str, Any],
) -> None:
    if not region or not slide_spec.image or not slide_spec.image.path:
        return
    path = slide_spec.image.path
    if not path.is_file():
        raise RenderError(f"image not found: {path}")
    x, y, width, height = _emu_box(presentation, region)
    picture = slide.shapes.add_picture(str(path), 0, 0)
    scale = min(width / picture.width, height / picture.height)
    picture.width = int(picture.width * scale)
    picture.height = int(picture.height * scale)
    picture.left = x + int((width - picture.width) / 2)
    picture.top = y + int((height - picture.height) / 2)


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
    regions = _regions(template, slide.role)
    role = slide.role
    parts: list[str] = []
    if role in {"cover", "section"}:
        parts.append(_html_text(regions.get("eyebrow"), slide.eyebrow or deck.subtitle, "eyebrow"))
        parts.append(_html_title(regions.get("title"), slide.title))
        parts.append(_html_body(regions.get("subtitle") or regions.get("body"), _body_lines(slide, include_subtitle=True), "subtitle"))
    elif role == "statement":
        parts.append(_html_title(regions.get("title"), slide.title))
        parts.append(_html_body(regions.get("body"), _body_lines(slide, include_subtitle=True), "body"))
    elif role in {"content", "close"}:
        parts.append(_html_title(regions.get("title"), slide.title))
        parts.append(_html_body(regions.get("body"), _body_lines(slide, include_subtitle=True), "body", as_list=len(slide.body) > 1))
        if slide.takeaway and regions.get("aside"):
            parts.append(_html_card(regions["aside"], f'<p class="small">{escape(slide.takeaway)}</p>'))
    elif role == "two-column":
        parts.append(_html_title(regions.get("title"), slide.title))
        for block, title_key, body_key in zip(_two_blocks(slide), ("left_title", "right_title"), ("left_body", "right_body")):
            parts.append(_html_text(regions.get(title_key), block.title, "subtitle"))
            parts.append(_html_body(regions.get(body_key), block.body, "body", as_list=len(block.body) > 1))
    elif role == "comparison":
        parts.append(_html_title(regions.get("title"), slide.title))
        for block, key in zip(_comparison_blocks(slide), ("left_card", "right_card")):
            body = f"<h2>{escape(block.title)}</h2>" + _html_lines(block.body, "body", as_list=len(block.body) > 1)
            region = regions.get(key)
            if region:
                parts.append(_html_card(region, body))
    elif role == "metrics":
        parts.append(_html_title(regions.get("title"), slide.title))
        parts.append(_html_metrics(regions.get("metrics"), slide))
        parts.append(_html_body(regions.get("body"), _body_lines(slide), "body"))
    elif role == "chart":
        parts.append(_html_title(regions.get("title"), slide.title))
        if slide.chart:
            parts.append(_html_region(regions.get("chart"), svg_chart(slide.chart, template)))
        else:
            parts.append(_html_body(regions.get("chart"), _body_lines(slide), "body"))
        caption = slide.caption or (slide.chart.source if slide.chart else "")
        parts.append(_html_text(regions.get("caption"), caption, "caption"))
    elif role == "image":
        parts.append(_html_title(regions.get("title"), slide.title))
        if slide.image:
            parts.append(_html_image(regions.get("image"), slide))
        parts.append(_html_text(regions.get("caption"), slide.caption, "caption"))
    elif role == "quote":
        parts.append(_html_text(regions.get("quote"), slide.quote or slide.title, "quote-text"))
        parts.append(_html_text(regions.get("attribution"), slide.attribution, "small"))
    footer = _html_footer(deck, index)
    if footer:
        parts.append(footer)
    return "\n".join(part for part in parts if part)


def svg_chart(chart: ChartSpec, template: TemplatePackage) -> str:
    if chart.type == "bar":
        return _svg_bar(chart, template)
    if chart.type == "line":
        return _svg_line(chart, template)
    return _svg_donut(chart, template)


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
    parts = [_svg_open(width, height)]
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
    parts = [_svg_open(width, height)]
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
    parts = [_svg_open(width, height)]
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


def _svg_open(width: int, height: int) -> str:
    return f'<svg class="chart-svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img">'


def _html_title(region: Region | None, text: str) -> str:
    return _html_region(region, f"<h1>{escape(text)}</h1>")


def _html_text(region: Region | None, text: str, class_name: str) -> str:
    if not text:
        return ""
    return _html_region(region, f'<p class="{class_name}">{escape(text)}</p>')


def _html_body(
    region: Region | None,
    lines: tuple[str, ...],
    class_name: str,
    as_list: bool = False,
) -> str:
    if not lines:
        return ""
    return _html_region(region, _html_lines(lines, class_name, as_list=as_list))


def _html_lines(lines: tuple[str, ...], class_name: str, as_list: bool) -> str:
    if as_list:
        items = "".join(f"<li>{escape(line)}</li>" for line in lines)
        return f'<div class="{class_name}"><ul>{items}</ul></div>'
    paragraphs = "".join(f"<p>{escape(line)}</p>" for line in lines)
    return f'<div class="{class_name}">{paragraphs}</div>'


def _html_card(region: Region, body: str) -> str:
    return _html_region(region, f'<div class="card">{body}</div>')


def _html_metrics(region: Region | None, slide: SlideSpec) -> str:
    if not region or not slide.metrics:
        return ""
    gap = 1.5
    width = (100 - gap * (len(slide.metrics) - 1)) / len(slide.metrics)
    cards = []
    for index, metric in enumerate(slide.metrics):
        left = index * (width + gap)
        cards.append(
            f'<div class="card" style="position:absolute;left:{left:.3f}%;top:0;width:{width:.3f}%;height:100%;">'
            f'<div class="metric-value">{escape(metric.value)}</div>'
            f'<div class="metric-label">{escape(metric.label)}</div>'
            f'<div class="metric-delta">{escape(metric.delta)}</div>'
            "</div>"
        )
    return _html_region(region, "".join(cards))


def _html_image(region: Region | None, slide: SlideSpec) -> str:
    if not region or not slide.image:
        return ""
    src = _image_source(slide.image.src, slide.image.path)
    alt = escape(slide.image.alt or slide.title)
    return _html_region(region, f'<img class="fit" src="{escape(src)}" alt="{alt}">')


def _html_footer(deck: DeckSpec, index: int) -> str:
    if not deck.footer.enabled:
        return ""
    left = escape(deck.footer.text)
    right = escape(str(index)) if deck.footer.page_numbers else ""
    return f'<div class="footer"><span>{left}</span><span>{right}</span></div>'


def _html_region(region: Region | None, body: str) -> str:
    if not region or not body:
        return ""
    return f'<div class="region" style="{_region_style(region)}">{body}</div>'


def _region_style(region: Region) -> str:
    x, y, width, height = region
    return (
        f"left:{x * 100:.3f}%;top:{y * 100:.3f}%;"
        f"width:{width * 100:.3f}%;height:{height * 100:.3f}%;"
    )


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


def _regions(template: TemplatePackage, role: str) -> dict[str, Region]:
    role_def = template.layouts.get("roles", {}).get(role)
    if not isinstance(role_def, dict):
        raise RenderError(f"template {template.name} has no layout role {role!r}")
    raw_regions = role_def.get("regions", {})
    if not isinstance(raw_regions, dict):
        raise RenderError(f"template {template.name} role {role!r} has no regions")
    regions: dict[str, Region] = {}
    for name, value in raw_regions.items():
        if not (
            isinstance(value, list)
            and len(value) == 4
            and all(isinstance(item, (int, float)) for item in value)
        ):
            raise RenderError(f"invalid region {role}.{name} in template {template.name}")
        regions[name] = (float(value[0]), float(value[1]), float(value[2]), float(value[3]))
    return regions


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


def _pptx_symbols() -> dict[str, Any]:
    require_python_pptx()
    from pptx.chart.data import CategoryChartData
    from pptx.dml.color import RGBColor
    from pptx.enum.chart import XL_CHART_TYPE
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.util import Pt

    return {
        "CategoryChartData": CategoryChartData,
        "MSO_SHAPE": MSO_SHAPE,
        "Pt": Pt,
        "RGBColor": RGBColor,
        "XL_CHART_TYPE": XL_CHART_TYPE,
    }


def _clear_slides(presentation: Any) -> None:
    slide_id_list = presentation.slides._sldIdLst
    while len(slide_id_list):
        rel_id = slide_id_list[0].rId
        presentation.part.drop_rel(rel_id)
        del slide_id_list[0]


def _default_blank_layout(presentation: Any) -> Any:
    for layout in presentation.slide_layouts:
        if "blank" in layout.name.lower() or len(layout.placeholders) == 0:
            return layout
    raise RenderError("the default presentation has no blank layout")


def _add_background(
    presentation: Any,
    slide: Any,
    template: TemplatePackage,
    symbols: dict[str, Any],
) -> None:
    shape = slide.shapes.add_shape(
        symbols["MSO_SHAPE"].RECTANGLE,
        0,
        0,
        presentation.slide_width,
        presentation.slide_height,
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = _rgb(template, "background", symbols)
    shape.line.fill.background()


def _add_accent_rule(
    presentation: Any,
    slide: Any,
    template: TemplatePackage,
    symbols: dict[str, Any],
) -> None:
    height = _emu(float(template.elements.get("shapes", {}).get("accent_rule", {}).get("height_in", 0.04)))
    shape = slide.shapes.add_shape(
        symbols["MSO_SHAPE"].RECTANGLE,
        0,
        0,
        presentation.slide_width,
        height,
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = _rgb(template, "accent", symbols)
    shape.line.fill.background()


def _add_card(
    slide: Any,
    presentation: Any,
    template: TemplatePackage,
    region: Region,
    symbols: dict[str, Any],
) -> None:
    x, y, width, height = _emu_box(presentation, region)
    shape = slide.shapes.add_shape(symbols["MSO_SHAPE"].ROUNDED_RECTANGLE, x, y, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = _rgb(template, "surface", symbols)
    shape.line.color.rgb = _rgb(template, "rule", symbols)


def _add_text(
    slide: Any,
    presentation: Any,
    template: TemplatePackage,
    region: Region | None,
    lines: tuple[str, ...] | list[str],
    style_name: str,
    symbols: dict[str, Any],
    bullet: bool = False,
) -> None:
    clean_lines = tuple(line for line in lines if line)
    if not region or not clean_lines:
        return
    x, y, width, height = _emu_box(presentation, region)
    shape = slide.shapes.add_textbox(x, y, width, height)
    text_frame = shape.text_frame
    text_frame.clear()
    text_frame.word_wrap = True
    text_frame.margin_left = 0
    text_frame.margin_right = 0
    text_frame.margin_top = 0
    text_frame.margin_bottom = 0
    for index, line in enumerate(clean_lines):
        paragraph = text_frame.paragraphs[0] if index == 0 else text_frame.add_paragraph()
        paragraph.text = f"• {line}" if bullet else line
        font = paragraph.font
        font.name = _font_name(template, style_name)
        font.size = symbols["Pt"](_font_size(template, style_name))
        font.bold = _font_bold(template, style_name)
        font.color.rgb = _rgb(template, _font_color(template, style_name), symbols)


def _add_footer(
    presentation: Any,
    slide: Any,
    deck: DeckSpec,
    template: TemplatePackage,
    index: int,
    symbols: dict[str, Any],
) -> None:
    footer_default = bool(template.style.get("footer", {}).get("enabled_by_default", False))
    if not (deck.footer.enabled or footer_default):
        return
    text = deck.footer.text
    page = str(index) if deck.footer.page_numbers else ""
    if text:
        _add_text(slide, presentation, template, (0.07, 0.94, 0.60, 0.035), [text], "small", symbols)
    if page:
        _add_text(slide, presentation, template, (0.88, 0.94, 0.05, 0.035), [page], "small", symbols)


def _font_name(template: TemplatePackage, style_name: str) -> str:
    text_style = template.elements.get("text", {}).get(style_name, {})
    font_key = text_style.get("font", "body")
    return str(template.style.get("fonts", {}).get(font_key, "Aptos"))


def _font_size(template: TemplatePackage, style_name: str) -> float:
    if style_name == "metric":
        size_key = "metric"
    elif style_name == "quote":
        size_key = "quote"
    else:
        text_style = template.elements.get("text", {}).get(style_name, {})
        size_key = text_style.get("size", "body")
    return float(template.style.get("type_scale", {}).get(size_key, 17))


def _font_color(template: TemplatePackage, style_name: str) -> str:
    if style_name == "metric":
        return "accent"
    if style_name == "quote":
        return "text"
    text_style = template.elements.get("text", {}).get(style_name, {})
    return str(text_style.get("color", "text"))


def _font_bold(template: TemplatePackage, style_name: str) -> bool:
    text_style = template.elements.get("text", {}).get(style_name, {})
    return bool(text_style.get("bold", style_name in {"title", "metric"}))


def _rgb(template: TemplatePackage, key: str, symbols: dict[str, Any]) -> Any:
    value = _color(template, key)
    return _rgb_hex(value, symbols)


def _rgb_hex(value: str, symbols: dict[str, Any]) -> Any:
    value = value.lstrip("#")
    if len(value) != 6:
        value = "111111"
    return symbols["RGBColor"](int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def _emu_box(presentation: Any, region: Region) -> tuple[int, int, int, int]:
    return (
        int(presentation.slide_width * region[0]),
        int(presentation.slide_height * region[1]),
        int(presentation.slide_width * region[2]),
        int(presentation.slide_height * region[3]),
    )


def _emu(inches: float) -> int:
    return int(inches * 914400)


def _inset(region: Region, amount: float) -> Region:
    return (
        region[0] + amount,
        region[1] + amount,
        max(0.01, region[2] - amount * 2),
        max(0.01, region[3] - amount * 2),
    )
