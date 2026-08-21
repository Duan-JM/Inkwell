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
    "close",
)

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
    if chart_type not in {"bar", "line", "donut"}:
        raise BriefError(f"{where}.type must be bar, line, or donut")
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
    return ChartSpec(
        type=chart_type,
        categories=categories,
        series=tuple(series),
        title=_optional_string(value, "title"),
        unit=_optional_string(value, "unit"),
        source=_optional_string(value, "source"),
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


def _reject_unknown(data: dict[str, Any], allowed: set[str], where: str) -> None:
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise BriefError(f"{where} has unsupported fields: {', '.join(unknown)}")
