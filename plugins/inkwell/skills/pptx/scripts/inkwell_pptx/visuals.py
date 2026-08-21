"""Render structured visual templates as self-contained inline SVG."""

from __future__ import annotations

from collections import defaultdict
from html import escape
import math

from .model import VisualConnectionSpec, VisualItemSpec, VisualSpec
from .templates import TemplatePackage


def render_visual_svg(
    visual: VisualSpec,
    template: TemplatePackage,
) -> str:
    renderers = {
        "architecture": _network,
        "architecture-board": _bands,
        "class": _network,
        "er": _network,
        "flowchart": _network,
        "layer-stack": _bands,
        "quadrant": _quadrant,
        "sequence": _sequence,
        "state-machine": _network,
        "swimlane": _swimlane,
        "timeline": _timeline,
        "tree": _tree,
        "venn": _venn,
    }
    content = renderers[visual.template](visual, template)
    return (
        f'<svg class="visual-svg" data-visual-template="{visual.template}" '
        'xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 500" '
        'role="img">'
        f"{_defs(template)}{content}</svg>"
    )


def _network(visual: VisualSpec, template: TemplatePackage) -> str:
    positions = _grid_positions(visual.items)
    parts = _connections(visual.connections, positions, template)
    for item in visual.items:
        x, y = positions[item.id]
        parts.append(_node(item, x, y, template))
    return "".join(parts)


def _bands(visual: VisualSpec, template: TemplatePackage) -> str:
    groups: dict[str, list[VisualItemSpec]] = defaultdict(list)
    for item in visual.items:
        groups[item.group or "Layer"].append(item)
    backgrounds: list[str] = []
    nodes: list[str] = []
    positions: dict[str, tuple[float, float]] = {}
    band_height = min(92.0, 390.0 / max(1, len(groups)))
    for row, (group, items) in enumerate(groups.items()):
        y = 40 + row * (band_height + 10)
        backgrounds.append(
            f'<rect x="40" y="{y:.1f}" width="920" height="{band_height:.1f}" '
            f'rx="8" fill="{_color(template, "surface_alt")}"/>'
        )
        backgrounds.append(
            f'<text x="60" y="{y + 25:.1f}" font-size="15" '
            f'fill="{_color(template, "accent")}">{escape(group)}</text>'
        )
        slot_width = 720 / max(1, len(items))
        for column, item in enumerate(items):
            x = 230 + column * slot_width + slot_width / 2
            center_y = y + band_height / 2
            positions[item.id] = (x, center_y)
            nodes.append(
                _node(
                    item,
                    x,
                    center_y,
                    template,
                    width=max(120, slot_width - 18),
                    height=band_height - 24,
                )
            )
    return "".join(
        backgrounds
        + _connections(visual.connections, positions, template)
        + nodes
    )


def _quadrant(visual: VisualSpec, template: TemplatePackage) -> str:
    parts = [
        f'<line x1="500" y1="40" x2="500" y2="450" stroke="{_color(template, "rule")}"/>',
        f'<line x1="70" y1="245" x2="930" y2="245" stroke="{_color(template, "rule")}"/>',
    ]
    for index, item in enumerate(visual.items):
        x_value = item.x if item.x is not None else ((index % 3) + 1) / 4
        y_value = item.y if item.y is not None else ((index // 3) + 1) / 3
        x = 90 + max(0, min(1, x_value)) * 820
        y = 430 - max(0, min(1, y_value)) * 370
        parts.extend(
            [
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="12" fill="{_color(template, "accent")}"/>',
                f'<text x="{x + 18:.1f}" y="{y + 5:.1f}" font-size="16" '
                f'fill="{_color(template, "text")}">{escape(item.label)}</text>',
            ]
        )
    return "".join(parts)


def _timeline(visual: VisualSpec, template: TemplatePackage) -> str:
    count = len(visual.items)
    parts = [
        f'<line x1="80" y1="250" x2="920" y2="250" '
        f'stroke="{_color(template, "rule")}" stroke-width="3"/>'
    ]
    for index, item in enumerate(visual.items):
        x = 100 + index * (800 / max(1, count - 1))
        above = index % 2 == 0
        text_y = 185 if above else 325
        parts.extend(
            [
                f'<circle cx="{x:.1f}" cy="250" r="10" fill="{_color(template, "accent")}"/>',
                f'<line x1="{x:.1f}" y1="250" x2="{x:.1f}" '
                f'y2="{210 if above else 290}" stroke="{_color(template, "rule")}"/>',
                f'<text x="{x:.1f}" y="{text_y}" text-anchor="middle" '
                f'font-size="17" fill="{_color(template, "text")}">{escape(item.label)}</text>',
                f'<text x="{x:.1f}" y="{text_y + 22}" text-anchor="middle" '
                f'font-size="12" fill="{_color(template, "muted")}">{escape(item.detail)}</text>',
            ]
        )
    return "".join(parts)


def _swimlane(visual: VisualSpec, template: TemplatePackage) -> str:
    groups: dict[str, list[VisualItemSpec]] = defaultdict(list)
    for item in visual.items:
        groups[item.group or "Lane"].append(item)
    backgrounds: list[str] = []
    nodes: list[str] = []
    positions: dict[str, tuple[float, float]] = {}
    lane_height = 400 / max(1, len(groups))
    for row, (group, items) in enumerate(groups.items()):
        y = 35 + row * lane_height
        backgrounds.append(
            f'<rect x="40" y="{y:.1f}" width="920" '
            f'height="{lane_height - 8:.1f}" fill="{_color(template, "surface")}"/>'
        )
        backgrounds.append(
            f'<text x="60" y="{y + 25:.1f}" font-size="14" '
            f'fill="{_color(template, "accent")}">{escape(group)}</text>'
        )
        step = 760 / max(1, len(items))
        for column, item in enumerate(items):
            x = 220 + column * step
            center_y = y + lane_height / 2
            positions[item.id] = (x, center_y)
            nodes.append(_node(item, x, center_y, template, width=140, height=50))
    return "".join(
        backgrounds
        + _connections(visual.connections, positions, template)
        + nodes
    )


def _sequence(visual: VisualSpec, template: TemplatePackage) -> str:
    positions: dict[str, float] = {}
    parts: list[str] = []
    count = len(visual.items)
    for index, item in enumerate(visual.items):
        x = 100 + index * (800 / max(1, count - 1))
        positions[item.id] = x
        parts.extend(
            [
                f'<rect x="{x - 65:.1f}" y="35" width="130" height="48" rx="6" '
                f'fill="{_color(template, "surface_alt")}"/>',
                f'<text x="{x:.1f}" y="65" text-anchor="middle" font-size="15" '
                f'fill="{_color(template, "text")}">{escape(item.label)}</text>',
                f'<line x1="{x:.1f}" y1="83" x2="{x:.1f}" y2="455" '
                f'stroke="{_color(template, "rule")}" stroke-dasharray="5 5"/>',
            ]
        )
    for index, connection in enumerate(visual.connections):
        y = 125 + index * 46
        x1 = positions[connection.source]
        x2 = positions[connection.target]
        parts.extend(
            [
                f'<line x1="{x1:.1f}" y1="{y}" x2="{x2:.1f}" y2="{y}" '
                f'stroke="{_color(template, "accent")}" stroke-width="2"/>',
                _arrow(x2, y, 1 if x2 >= x1 else -1, template),
                f'<text x="{(x1 + x2) / 2:.1f}" y="{y - 8}" '
                f'text-anchor="middle" font-size="13" '
                f'fill="{_color(template, "muted")}">{escape(connection.label)}</text>',
            ]
        )
    return "".join(parts)


def _venn(visual: VisualSpec, template: TemplatePackage) -> str:
    centers = ((410, 240), (590, 240), (500, 345))
    parts: list[str] = []
    for index, item in enumerate(visual.items[:3]):
        x, y = centers[index]
        opacity = 0.18 + index * 0.04
        parts.extend(
            [
                f'<circle cx="{x}" cy="{y}" r="145" '
                f'fill="{_color(template, "accent")}" fill-opacity="{opacity:.2f}" '
                f'stroke="{_color(template, "accent")}"/>',
                f'<text x="{x}" y="{y - 90}" text-anchor="middle" '
                f'font-size="18" fill="{_color(template, "text")}">{escape(item.label)}</text>',
            ]
        )
    return "".join(parts)


def _tree(visual: VisualSpec, template: TemplatePackage) -> str:
    children: dict[str, list[str]] = defaultdict(list)
    targets = {connection.target for connection in visual.connections}
    for connection in visual.connections:
        children[connection.source].append(connection.target)
    roots = [item.id for item in visual.items if item.id not in targets]
    queue = [(item_id, 0) for item_id in (roots or [visual.items[0].id])]
    levels: dict[int, list[str]] = defaultdict(list)
    visited: set[str] = set()
    while queue:
        item_id, level = queue.pop(0)
        if item_id in visited:
            continue
        visited.add(item_id)
        levels[level].append(item_id)
        queue.extend((child, level + 1) for child in children[item_id])
    for item in visual.items:
        if item.id not in visited:
            levels[max(levels, default=0) + 1].append(item.id)
    positions: dict[str, tuple[float, float]] = {}
    level_count = max(levels, default=0) + 1
    for level, item_ids in levels.items():
        y = 90 if level_count == 1 else 80 + level * (340 / (level_count - 1))
        for index, item_id in enumerate(item_ids):
            x = 500 if len(item_ids) == 1 else 120 + index * (760 / (len(item_ids) - 1))
            positions[item_id] = (x, y)
    item_by_id = {item.id: item for item in visual.items}
    parts = _connections(visual.connections, positions, template)
    parts.extend(
        _node(item_by_id[item_id], x, y, template)
        for item_id, (x, y) in positions.items()
    )
    return "".join(parts)


def _grid_positions(
    items: tuple[VisualItemSpec, ...],
) -> dict[str, tuple[float, float]]:
    columns = min(3, max(1, math.ceil(math.sqrt(len(items)))))
    rows = math.ceil(len(items) / columns)
    positions: dict[str, tuple[float, float]] = {}
    for index, item in enumerate(items):
        column = index % columns
        row = index // columns
        x = 500 if columns == 1 else 100 + column * (800 / (columns - 1))
        y = 250 if rows == 1 else 80 + row * (340 / (rows - 1))
        positions[item.id] = (x, y)
    return positions


def _connections(
    connections: tuple[VisualConnectionSpec, ...],
    positions: dict[str, tuple[float, float]],
    template: TemplatePackage,
) -> list[str]:
    parts: list[str] = []
    for connection in connections:
        x1, y1 = positions[connection.source]
        x2, y2 = positions[connection.target]
        distance = math.hypot(x2 - x1, y2 - y1)
        if distance:
            ux = (x2 - x1) / distance
            uy = (y2 - y1) / distance
        else:
            ux, uy = 1.0, 0.0
        start_offset = min(85, distance / 3)
        end_offset = min(92, distance / 3)
        start_x = x1 + ux * start_offset
        start_y = y1 + uy * start_offset
        end_x = x2 - ux * end_offset
        end_y = y2 - uy * end_offset
        parts.extend(
            [
                f'<line x1="{start_x:.1f}" y1="{start_y:.1f}" '
                f'x2="{end_x:.1f}" y2="{end_y:.1f}" '
                f'stroke="{_color(template, "accent")}" '
                'stroke-width="2"/>',
                _vector_arrow(end_x, end_y, ux, uy, template),
            ]
        )
        if connection.label:
            parts.append(
                f'<text x="{(x1 + x2) / 2:.1f}" '
                f'y="{(y1 + y2) / 2 - 8:.1f}" text-anchor="middle" '
                f'font-size="13" fill="{_color(template, "muted")}">'
                f"{escape(connection.label)}</text>"
            )
    return parts


def _vector_arrow(
    x: float,
    y: float,
    ux: float,
    uy: float,
    template: TemplatePackage,
) -> str:
    base_x = x - ux * 11
    base_y = y - uy * 11
    perpendicular_x = -uy * 5
    perpendicular_y = ux * 5
    return (
        f'<path d="M {x:.1f} {y:.1f} '
        f'L {base_x + perpendicular_x:.1f} {base_y + perpendicular_y:.1f} '
        f'L {base_x - perpendicular_x:.1f} {base_y - perpendicular_y:.1f} Z" '
        f'fill="{_color(template, "accent")}"/>'
    )


def _node(
    item: VisualItemSpec,
    x: float,
    y: float,
    template: TemplatePackage,
    *,
    width: float = 170,
    height: float = 72,
) -> str:
    return (
        f'<g data-node-id="{escape(item.id)}">'
        f'<rect x="{x - width / 2:.1f}" y="{y - height / 2:.1f}" '
        f'width="{width:.1f}" height="{height:.1f}" rx="8" '
        f'fill="{_color(template, "surface")}" '
        f'stroke="{_color(template, "rule")}"/>'
        f'<text x="{x:.1f}" y="{y - 2:.1f}" text-anchor="middle" '
        f'font-size="16" fill="{_color(template, "text")}">'
        f"{escape(item.label)}</text>"
        f'<text x="{x:.1f}" y="{y + 18:.1f}" text-anchor="middle" '
        f'font-size="11" fill="{_color(template, "muted")}">'
        f"{escape(item.detail)}</text></g>"
    )


def _arrow(
    x: float,
    y: float,
    direction: int,
    template: TemplatePackage,
) -> str:
    offset = 9 * direction
    return (
        f'<path d="M {x:.1f} {y:.1f} L {x - offset:.1f} {y - 5:.1f} '
        f'L {x - offset:.1f} {y + 5:.1f} Z" '
        f'fill="{_color(template, "accent")}"/>'
    )


def _defs(template: TemplatePackage) -> str:
    name = str(template.style.get("fonts", {}).get("body", "sans-serif"))
    return f"<style>text{{font-family:'{escape(name)}',sans-serif;}}</style>"


def _color(template: TemplatePackage, token: str) -> str:
    defaults = {
        "surface": "#FAF9F5",
        "surface_alt": "#EEF2F7",
        "text": "#141413",
        "muted": "#6B6A64",
        "accent": "#1B365D",
        "rule": "#E5E3D8",
    }
    return str(template.style.get("colors", {}).get(token, defaults[token]))
