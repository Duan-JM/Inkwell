"""Shared semantic deck model and brief validation."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


ROLES: tuple[str, ...] = (
    "cover",
    "section",
    "statement",
    "content",
    "two-column",
    "comparison",
    "metrics",
    "chart",
    "image",
    "quote",
    "visual",
    "close",
)

VISUAL_TEMPLATES: tuple[str, ...] = (
    "architecture",
    "architecture-board",
    "class",
    "er",
    "flowchart",
    "layer-stack",
    "quadrant",
    "sequence",
    "state-machine",
    "swimlane",
    "timeline",
    "tree",
    "venn",
)

VISUAL_ITEM_LIMITS = {
    "architecture": 9,
    "architecture-board": 16,
    "class": 9,
    "er": 9,
    "flowchart": 9,
    "layer-stack": 8,
    "quadrant": 12,
    "sequence": 6,
    "state-machine": 9,
    "swimlane": 12,
    "timeline": 8,
    "tree": 12,
    "venn": 3,
}

ROLE_ALIASES = {
    "two_column": "two-column",
    "two column": "two-column",
    "statement/content": "statement",
    "statement-content": "statement",
    "closing": "close",
    "end": "close",
}


class BriefError(ValueError):
    """Raised when a deck brief does not match the Inkwell schema."""


@dataclass(frozen=True)
class FooterSpec:
    enabled: bool = False
    text: str = ""
    page_numbers: bool = False


@dataclass(frozen=True)
class TextBlock:
    title: str
    body: tuple[str, ...] = ()


@dataclass(frozen=True)
class MetricSpec:
    label: str
    value: str
    delta: str = ""


@dataclass(frozen=True)
class ChartSeries:
    name: str
    values: tuple[float, ...]


@dataclass(frozen=True)
class ChartSpec:
    type: str
    categories: tuple[str, ...]
    series: tuple[ChartSeries, ...]
    title: str = ""
    unit: str = ""
    source: str = ""


@dataclass(frozen=True)
class ImageSpec:
    src: str
    alt: str = ""
    label: str = ""
    kind: str = "screenshot"
    fit: str = "contain"
    position: str = "center center"
    path: Path | None = None


@dataclass(frozen=True)
class VisualItemSpec:
    id: str
    label: str
    detail: str = ""
    group: str = ""
    value: float | None = None
    x: float | None = None
    y: float | None = None
    values: tuple[float, ...] = ()


@dataclass(frozen=True)
class VisualConnectionSpec:
    source: str
    target: str
    label: str = ""


@dataclass(frozen=True)
class VisualSpec:
    template: str
    items: tuple[VisualItemSpec, ...]
    connections: tuple[VisualConnectionSpec, ...] = ()


@dataclass(frozen=True)
class SlideSpec:
    role: str
    title: str
    eyebrow: str = ""
    subtitle: str = ""
    body: tuple[str, ...] = ()
    takeaway: str = ""
    notes: str = ""
    columns: tuple[TextBlock, ...] = ()
    items: tuple[TextBlock, ...] = ()
    metrics: tuple[MetricSpec, ...] = ()
    chart: ChartSpec | None = None
    image: ImageSpec | None = None
    images: tuple[ImageSpec, ...] = ()
    visual: VisualSpec | None = None
    quote: str = ""
    attribution: str = ""
    caption: str = ""

    def nonempty_text(self) -> str:
        parts: list[str] = [self.title, self.subtitle, self.takeaway, self.quote]
        parts.extend(self.body)
        parts.extend(block.title for block in self.columns)
        parts.extend(text for block in self.columns for text in block.body)
        parts.extend(block.title for block in self.items)
        parts.extend(text for block in self.items for text in block.body)
        parts.extend(metric.value for metric in self.metrics)
        if self.visual:
            parts.extend(item.label for item in self.visual.items)
            parts.extend(item.detail for item in self.visual.items)
        return " ".join(part for part in parts if part).strip()


@dataclass(frozen=True)
class DeckSpec:
    title: str
    slides: tuple[SlideSpec, ...]
    subtitle: str = ""
    audience: str = ""
    language: str = ""
    aspect_ratio: str = "16:9"
    footer: FooterSpec = field(default_factory=FooterSpec)
    source_path: Path | None = None


def normalize_role(value: str) -> str:
    key = value.strip().lower().replace("_", "-")
    key = ROLE_ALIASES.get(key, key)
    if key not in ROLES:
        raise BriefError(
            f"unknown slide role {value!r}; expected one of: {', '.join(ROLES)}"
        )
    return key


def load_brief(path: Path) -> DeckSpec:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BriefError(f"{path}: invalid JSON: {exc.msg}") from exc
    return parse_brief(data, source_path=path)


def parse_brief(data: Any, source_path: Path | None = None) -> DeckSpec:
    if not isinstance(data, dict):
        raise BriefError("brief root must be a JSON object")
    _reject_unknown(
        data,
        {
            "title",
            "subtitle",
            "audience",
            "language",
            "aspect_ratio",
            "footer",
            "slides",
        },
        "brief",
    )
    title = _required_string(data, "title", "brief")
    slides_value = data.get("slides")
    if not isinstance(slides_value, list) or not slides_value:
        raise BriefError("brief.slides must be a non-empty array")

    aspect_ratio = _optional_string(data, "aspect_ratio", "16:9")
    if aspect_ratio != "16:9":
        raise BriefError("brief.aspect_ratio currently supports only '16:9'")

    footer = _parse_footer(data.get("footer"))
    base_dir = source_path.parent if source_path else Path.cwd()
    slides = tuple(
        _parse_slide(slide, index + 1, base_dir) for index, slide in enumerate(slides_value)
    )
    return DeckSpec(
        title=title,
        subtitle=_optional_string(data, "subtitle"),
        audience=_optional_string(data, "audience"),
        language=_optional_string(data, "language"),
        aspect_ratio=aspect_ratio,
        footer=footer,
        slides=slides,
        source_path=source_path,
    )


def _parse_footer(value: Any) -> FooterSpec:
    if value is None:
        return FooterSpec()
    if not isinstance(value, dict):
        raise BriefError("brief.footer must be an object")
    _reject_unknown(
        value,
        {"enabled", "text", "page_numbers", "show_slide_numbers"},
        "brief.footer",
    )
    text = _optional_string(value, "text")
    page_numbers = bool(
        value.get("page_numbers", value.get("show_slide_numbers", False))
    )
    enabled = bool(value.get("enabled", bool(text or page_numbers)))
    return FooterSpec(enabled=enabled, text=text, page_numbers=page_numbers)


def _parse_slide(value: Any, number: int, base_dir: Path) -> SlideSpec:
    where = f"slides[{number}]"
    if not isinstance(value, dict):
        raise BriefError(f"{where} must be an object")
    _reject_unknown(
        value,
        {
            "role",
            "eyebrow",
            "title",
            "subtitle",
            "body",
            "takeaway",
            "notes",
            "columns",
            "items",
            "metrics",
            "chart",
            "image",
            "images",
            "visual",
            "quote",
            "attribution",
            "caption",
        },
        where,
    )
    role = normalize_role(_required_string(value, "role", where))
    title = _required_string(value, "title", where)
    body = _text_lines(value.get("body"), f"{where}.body")
    columns = tuple(_parse_text_block(item, f"{where}.columns[{i + 1}]") for i, item in enumerate(_optional_list(value, "columns", where)))
    items = tuple(_parse_text_block(item, f"{where}.items[{i + 1}]") for i, item in enumerate(_optional_list(value, "items", where)))
    metrics = tuple(_parse_metric(item, f"{where}.metrics[{i + 1}]") for i, item in enumerate(_optional_list(value, "metrics", where)))
    chart = _parse_chart(value.get("chart"), f"{where}.chart")
    visual = _parse_visual(value.get("visual"), f"{where}.visual")
    image = _parse_image(value.get("image"), f"{where}.image", base_dir)
    image_items: list[ImageSpec] = []
    for index, item in enumerate(_optional_list(value, "images", where)):
        parsed_image = _parse_image(
            item,
            f"{where}.images[{index + 1}]",
            base_dir,
        )
        if parsed_image is None:
            raise BriefError(f"{where}.images[{index + 1}] must be an image object")
        image_items.append(parsed_image)
    images = tuple(image_items)
    if image and images:
        raise BriefError(f"{where} must use image or images, not both")
    if len(images) > 3:
        raise BriefError(
            f"{where}.images supports at most three panels; split dense evidence "
            "across adjacent slides"
        )
    resolved_images = images or ((image,) if image else ())
    if role == "image" and not resolved_images:
        raise BriefError(f"{where} image slides require image or images")
    if role == "visual" and visual is None:
        raise BriefError(f"{where} visual slides require visual")

    if role == "two-column" and columns and len(columns) != 2:
        raise BriefError(f"{where}.columns must contain exactly two blocks")
    if role == "comparison" and items and len(items) != 2:
        raise BriefError(f"{where}.items must contain exactly two blocks")

    slide = SlideSpec(
        role=role,
        title=title,
        eyebrow=_optional_string(value, "eyebrow"),
        subtitle=_optional_string(value, "subtitle"),
        body=body,
        takeaway=_optional_string(value, "takeaway"),
        notes=_optional_string(value, "notes"),
        columns=columns,
        items=items,
        metrics=metrics,
        chart=chart,
        image=image,
        images=resolved_images,
        visual=visual,
        quote=_optional_string(value, "quote"),
        attribution=_optional_string(value, "attribution"),
        caption=_optional_string(value, "caption"),
    )
    if not slide.nonempty_text():
        raise BriefError(f"{where} must contain non-empty text")
    return slide


def _parse_text_block(value: Any, where: str) -> TextBlock:
    if not isinstance(value, dict):
        raise BriefError(f"{where} must be an object")
    _reject_unknown(value, {"title", "body"}, where)
    return TextBlock(
        title=_required_string(value, "title", where),
        body=_text_lines(value.get("body"), f"{where}.body"),
    )


def _parse_metric(value: Any, where: str) -> MetricSpec:
    if not isinstance(value, dict):
        raise BriefError(f"{where} must be an object")
    _reject_unknown(value, {"label", "value", "delta"}, where)
    return MetricSpec(
        label=_required_string(value, "label", where),
        value=_required_string(value, "value", where),
        delta=_optional_string(value, "delta"),
    )


def _parse_chart(value: Any, where: str) -> ChartSpec | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise BriefError(f"{where} must be an object")
    _reject_unknown(
        value,
        {"type", "title", "categories", "series", "unit", "source"},
        where,
    )
    chart_type = _required_string(value, "type", where).lower()
    if chart_type not in {"bar", "line", "donut", "candlestick", "waterfall"}:
        raise BriefError(
            f"{where}.type must be bar, line, donut, candlestick, or waterfall"
        )
    categories_raw = value.get("categories")
    if not isinstance(categories_raw, list) or not categories_raw:
        raise BriefError(f"{where}.categories must be a non-empty array")
    categories = tuple(_coerce_string(item, f"{where}.categories") for item in categories_raw)
    series_raw = value.get("series")
    if not isinstance(series_raw, list) or not series_raw:
        raise BriefError(f"{where}.series must be a non-empty array")
    series: list[ChartSeries] = []
    for index, item in enumerate(series_raw, start=1):
        item_where = f"{where}.series[{index}]"
        if not isinstance(item, dict):
            raise BriefError(f"{item_where} must be an object")
        _reject_unknown(item, {"name", "values"}, item_where)
        values_raw = item.get("values")
        if not isinstance(values_raw, list) or not values_raw:
            raise BriefError(f"{item_where}.values must be a non-empty array")
        values = tuple(_coerce_number(v, f"{item_where}.values") for v in values_raw)
        if len(values) != len(categories):
            raise BriefError(
                f"{item_where}.values must match category count "
                f"({len(categories)})"
            )
        series.append(
            ChartSeries(
                name=_required_string(item, "name", item_where),
                values=values,
            )
        )
    if chart_type == "donut" and len(series) != 1:
        raise BriefError(f"{where}.series must contain one series for donut charts")
    if chart_type == "candlestick":
        if len(categories) > 30:
            raise BriefError(f"{where}.categories supports at most 30 candlesticks")
        names = {series_item.name.lower() for series_item in series}
        if names != {"open", "high", "low", "close"}:
            raise BriefError(
                f"{where}.series for candlestick charts must be named "
                "open, high, low, and close"
            )
        by_name = {
            series_item.name.lower(): series_item.values
            for series_item in series
        }
        for index, _category in enumerate(categories):
            open_value = by_name["open"][index]
            high = by_name["high"][index]
            low = by_name["low"][index]
            close = by_name["close"][index]
            if high < max(open_value, close) or low > min(open_value, close):
                raise BriefError(
                    f"{where} candlestick {index + 1} must keep high above "
                    "open/close and low below open/close"
                )
    if chart_type == "waterfall" and len(series) != 1:
        raise BriefError(
            f"{where}.series must contain one series for waterfall charts"
        )
    if chart_type == "waterfall" and len(categories) > 8:
        raise BriefError(f"{where}.categories supports at most 8 waterfall bars")
    return ChartSpec(
        type=chart_type,
        categories=categories,
        series=tuple(series),
        title=_optional_string(value, "title"),
        unit=_optional_string(value, "unit"),
        source=_optional_string(value, "source"),
    )


def _parse_visual(value: Any, where: str) -> VisualSpec | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise BriefError(f"{where} must be an object")
    _reject_unknown(value, {"template", "items", "connections"}, where)
    template = _required_string(value, "template", where).lower()
    if template not in VISUAL_TEMPLATES:
        raise BriefError(
            f"{where}.template must be one of: {', '.join(VISUAL_TEMPLATES)}"
        )
    raw_items = value.get("items")
    if not isinstance(raw_items, list) or not raw_items:
        raise BriefError(f"{where}.items must be a non-empty array")
    item_limit = VISUAL_ITEM_LIMITS[template]
    if len(raw_items) > item_limit:
        raise BriefError(
            f"{where}.items supports at most {item_limit} items for {template}"
        )
    items: list[VisualItemSpec] = []
    ids: set[str] = set()
    for index, item in enumerate(raw_items, start=1):
        item_where = f"{where}.items[{index}]"
        if not isinstance(item, dict):
            raise BriefError(f"{item_where} must be an object")
        _reject_unknown(
            item,
            {"id", "label", "detail", "group", "value", "x", "y", "values"},
            item_where,
        )
        item_id = _required_string(item, "id", item_where)
        if item_id in ids:
            raise BriefError(f"{item_where}.id must be unique")
        ids.add(item_id)
        raw_values = item.get("values", [])
        if not isinstance(raw_values, list):
            raise BriefError(f"{item_where}.values must be an array")
        x = _optional_number(item, "x", item_where)
        y = _optional_number(item, "y", item_where)
        if x is not None and not 0 <= x <= 1:
            raise BriefError(f"{item_where}.x must be between 0 and 1")
        if y is not None and not 0 <= y <= 1:
            raise BriefError(f"{item_where}.y must be between 0 and 1")
        items.append(
            VisualItemSpec(
                id=item_id,
                label=_required_string(item, "label", item_where),
                detail=_optional_string(item, "detail"),
                group=_optional_string(item, "group"),
                value=_optional_number(item, "value", item_where),
                x=x,
                y=y,
                values=tuple(
                    _coerce_number(number, f"{item_where}.values")
                    for number in raw_values
                ),
            )
        )
    connections: list[VisualConnectionSpec] = []
    for index, connection in enumerate(
        _optional_list(value, "connections", where),
        start=1,
    ):
        connection_where = f"{where}.connections[{index}]"
        if not isinstance(connection, dict):
            raise BriefError(f"{connection_where} must be an object")
        _reject_unknown(connection, {"from", "to", "label"}, connection_where)
        source = _required_string(connection, "from", connection_where)
        target = _required_string(connection, "to", connection_where)
        if source not in ids or target not in ids:
            raise BriefError(
                f"{connection_where} must reference ids declared in {where}.items"
            )
        connections.append(
            VisualConnectionSpec(
                source=source,
                target=target,
                label=_optional_string(connection, "label"),
            )
        )
    return VisualSpec(
        template=template,
        items=tuple(items),
        connections=tuple(connections),
    )


def _parse_image(value: Any, where: str, base_dir: Path) -> ImageSpec | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise BriefError(f"{where} must be an object")
    _reject_unknown(
        value,
        {"src", "alt", "label", "kind", "fit", "position"},
        where,
    )
    src = _required_string(value, "src", where)
    parsed = urlparse(src)
    if parsed.scheme or parsed.netloc:
        raise BriefError(
            f"{where}.src must be a local path relative to the brief; "
            "remote URLs and data URIs are not supported"
        )
    path = Path(src)
    if path.is_absolute():
        raise BriefError(f"{where}.src must be relative to the brief")
    resolved_base = base_dir.resolve()
    path = (resolved_base / path).resolve()
    if not path.is_relative_to(resolved_base):
        raise BriefError(f"{where}.src must stay within the brief directory")
    kind = _optional_string(value, "kind", "screenshot").lower()
    if kind not in {"screenshot", "photo", "document", "logo"}:
        raise BriefError(
            f"{where}.kind must be screenshot, photo, document, or logo"
        )
    default_fit = "cover" if kind == "photo" else "contain"
    fit = _optional_string(value, "fit", default_fit).lower()
    if fit not in {"contain", "cover"}:
        raise BriefError(f"{where}.fit must be contain or cover")
    return ImageSpec(
        src=src,
        alt=_optional_string(value, "alt"),
        label=_optional_string(value, "label"),
        kind=kind,
        fit=fit,
        position=_optional_string(value, "position", "center center"),
        path=path,
    )


def _optional_list(data: dict[str, Any], key: str, where: str) -> list[Any]:
    value = data.get(key, [])
    if value is None:
        return []
    if not isinstance(value, list):
        raise BriefError(f"{where}.{key} must be an array")
    return value


def _text_lines(value: Any, where: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        text = value.strip()
        return (text,) if text else ()
    if isinstance(value, list):
        lines = tuple(_coerce_string(item, where).strip() for item in value)
        return tuple(line for line in lines if line)
    raise BriefError(f"{where} must be a string or array of strings")


def _required_string(data: dict[str, Any], key: str, where: str) -> str:
    if key not in data:
        raise BriefError(f"{where}.{key} is required")
    value = data[key]
    text = _coerce_string(value, f"{where}.{key}").strip()
    if not text:
        raise BriefError(f"{where}.{key} must be non-empty")
    return text


def _optional_string(data: dict[str, Any], key: str, default: str = "") -> str:
    value = data.get(key, default)
    if value is None:
        return default
    return _coerce_string(value, key)


def _coerce_string(value: Any, where: str) -> str:
    if not isinstance(value, str):
        raise BriefError(f"{where} must be a string")
    return value


def _coerce_number(value: Any, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise BriefError(f"{where} values must be numbers")
    return float(value)


def _optional_number(
    value: dict[str, Any],
    key: str,
    where: str,
) -> float | None:
    raw = value.get(key)
    if raw is None:
        return None
    return _coerce_number(raw, f"{where}.{key}")


def _reject_unknown(data: dict[str, Any], allowed: set[str], where: str) -> None:
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise BriefError(f"{where} has unsupported fields: {', '.join(unknown)}")
