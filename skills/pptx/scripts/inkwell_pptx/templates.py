"""Template registry, manifest resolution, and PPTX inspection."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from pathlib import Path
from typing import Any

from .model import ROLES, normalize_role
from .pptxlib import require_python_pptx


SKILL_DIR = Path(__file__).resolve().parents[2]
STYLE_DIR = SKILL_DIR / "assets" / "style"
# Backward-compatible import for callers that used the old registry constant.
ASSETS_DIR = STYLE_DIR
DEFAULT_USER_BASE_STYLE = "business"


class TemplateError(ValueError):
    """Raised when a template or manifest cannot be resolved safely."""


@dataclass(frozen=True)
class TemplatePackage:
    name: str
    kind: str
    style: dict[str, Any]
    elements: dict[str, Any]
    charts: dict[str, Any]
    layouts: dict[str, Any]
    catalog: tuple[dict[str, Any], ...] = ()
    source_dir: Path | None = None
    source_template: Path | None = None
    base_pptx: Path | None = None
    manifest_path: Path | None = None
    sidecar_path: Path | None = None
    manifest: dict[str, Any] = field(default_factory=dict)
    role_layouts: dict[str, str] = field(default_factory=dict)
    blank_layout: str = ""
    warnings: tuple[str, ...] = ()

    @property
    def theme_name(self) -> str:
        slug = re.sub(r"[^a-z0-9-]+", "-", self.name.lower()).strip("-")
        return f"inkwell-{slug or 'template'}"

    @property
    def slide_size(self) -> tuple[float, float]:
        slide = self.style.get("slide", {})
        return (
            float(slide.get("width_in", 13.333)),
            float(slide.get("height_in", 7.5)),
        )


def builtin_template_names() -> tuple[str, ...]:
    if not STYLE_DIR.exists():
        return ()
    return tuple(
        sorted(path.name for path in STYLE_DIR.iterdir() if path.is_dir())
    )


def list_templates() -> list[dict[str, Any]]:
    templates: list[dict[str, Any]] = []
    for name in builtin_template_names():
        package = load_builtin_template(name)
        templates.append(
            {
                "name": package.name,
                "display_name": package.style.get("display_name", package.name),
                "description": package.style.get("description", ""),
                "roles": list(package.layouts.get("roles", {}).keys()),
                "formats": ["pptx", "html", "pdf", "marp"],
                "visual_templates": list(package.catalog),
                "source_templates": _list_source_templates(package.source_dir),
            }
        )
    return templates


def load_builtin_template(name: str) -> TemplatePackage:
    if name not in builtin_template_names():
        raise TemplateError(
            f"unknown template style {name!r}; available styles: "
            f"{', '.join(builtin_template_names())}"
        )
    directory = STYLE_DIR / name
    if (directory / "manifest.json").is_file():
        return _load_html_native_template(directory, kind="builtin")
    style = _read_json(directory / "style.json")
    elements = _read_json(directory / "elements.json")
    charts = _read_json(directory / "charts.json")
    layouts = _read_json(directory / "layouts.json")
    catalog = _load_catalog(directory)
    _validate_package(name, style, elements, charts, layouts)
    _validate_catalog(name, directory, catalog)
    return TemplatePackage(
        name=name,
        kind="builtin",
        source_dir=directory,
        style=style,
        elements=elements,
        charts=charts,
        layouts=layouts,
        catalog=catalog,
    )


def resolve_template(
    template_ref: str,
    output_format: str,
    manifest_path: Path | None = None,
) -> TemplatePackage:
    if template_ref in builtin_template_names():
        package = load_builtin_template(template_ref)
        manifest = _load_manifest_stack(None, manifest_path)
        if manifest:
            package = apply_manifest(package, manifest, manifest_path=manifest_path)
        return package

    path = Path(template_ref).expanduser()
    if not path.exists():
        raise TemplateError(
            f"unknown template {template_ref!r}; use one of "
            f"{', '.join(builtin_template_names())} or a .pptx path"
        )
    if path.is_dir():
        package = _load_directory_template(path)
        manifest = _load_manifest_stack(None, manifest_path)
        if manifest:
            package = apply_manifest(package, manifest, manifest_path=manifest_path)
        return package
    if path.suffix.lower() != ".pptx":
        raise TemplateError(
            f"template path must be a .pptx or a template directory: {path}"
        )

    sidecar = discover_sidecar(path)
    manifest = _load_manifest_stack(sidecar, manifest_path)
    if not _manifest_sufficient_for_non_native(manifest):
        raise TemplateError(
            "A raw .pptx cannot define the canonical HTML design. Provide a "
            "sidecar <template>.inkwell.json or --template-manifest with explicit "
            "style/layout tokens or a base_style. The PowerPoint master itself "
            "is not used during export."
        )

    base_style = str(manifest.get("base_style", DEFAULT_USER_BASE_STYLE))
    package = load_builtin_template(base_style)
    name = str(manifest.get("name", path.stem))
    package = TemplatePackage(
        name=name,
        kind="manifest",
        source_dir=package.source_dir,
        source_template=package.source_template,
        base_pptx=None,
        style=package.style,
        elements=package.elements,
        charts=package.charts,
        layouts=package.layouts,
        catalog=package.catalog,
        sidecar_path=sidecar,
        manifest_path=manifest_path or sidecar,
        manifest=manifest,
    )
    return apply_manifest(package, manifest, manifest_path=manifest_path or sidecar)


def apply_manifest(
    package: TemplatePackage,
    manifest: dict[str, Any],
    manifest_path: Path | None,
) -> TemplatePackage:
    role_layouts = dict(package.role_layouts)
    role_values = manifest.get("role_layouts", manifest.get("roles", {}))
    if role_values:
        if not isinstance(role_values, dict):
            raise TemplateError("template manifest role_layouts must be an object")
        for key, value in role_values.items():
            role_layouts[normalize_role(str(key))] = str(value)

    warnings = list(package.warnings)
    blank_layout = str(manifest.get("blank_layout", package.blank_layout or ""))
    return TemplatePackage(
        name=str(manifest.get("name", package.name)),
        kind=package.kind,
        source_dir=package.source_dir,
        source_template=package.source_template,
        base_pptx=package.base_pptx,
        manifest_path=manifest_path or package.manifest_path,
        sidecar_path=package.sidecar_path,
        manifest=deep_merge(package.manifest, manifest),
        role_layouts=role_layouts,
        blank_layout=blank_layout,
        warnings=tuple(warnings),
        style=deep_merge(package.style, _dict_value(manifest, "style")),
        elements=deep_merge(package.elements, _dict_value(manifest, "elements")),
        charts=deep_merge(package.charts, _dict_value(manifest, "charts")),
        layouts=deep_merge(package.layouts, _dict_value(manifest, "layouts")),
        catalog=package.catalog,
    )


def discover_sidecar(pptx_path: Path) -> Path | None:
    sidecar = pptx_path.with_suffix(".inkwell.json")
    return sidecar if sidecar.is_file() else None


def inspect_pptx(
    pptx_path: Path,
    manifest_path: Path | None = None,
) -> dict[str, Any]:
    pptx = require_python_pptx()
    presentation = pptx.Presentation(str(pptx_path))
    sidecar = discover_sidecar(pptx_path)
    manifest = _load_manifest_stack(sidecar, manifest_path)
    layouts = _collect_layout_infos(presentation)
    inferred = infer_role_mappings(layouts)
    blanks = _blank_layouts(layouts)
    manifest_roles = _manifest_role_layouts(manifest)
    warnings: list[str] = []

    for role, name in manifest_roles.items():
        if not any(layout["name"] == name for layout in layouts):
            warnings.append(f"manifest maps {role} to missing layout {name!r}")
    for role in ROLES:
        if role not in manifest_roles and role not in inferred:
            if len(blanks) == 1:
                warnings.append(
                    f"{role} has no reliable mapping; safe blank fallback is available"
                )
            elif len(blanks) > 1:
                warnings.append(
                    f"{role} has no reliable mapping and multiple blank layouts exist"
                )
            else:
                warnings.append(
                    f"{role} has no reliable mapping and no blank layout exists"
                )

    return {
        "template": str(pptx_path),
        "slide_size": {
            "width_emu": int(presentation.slide_width),
            "height_emu": int(presentation.slide_height),
            "width_in": round(int(presentation.slide_width) / 914400, 3),
            "height_in": round(int(presentation.slide_height) / 914400, 3),
        },
        "layouts": layouts,
        "inferred_mappings": inferred,
        "manifest_mappings": manifest_roles,
        "blank_layouts": blanks,
        "sidecar": {
            "discovered": str(sidecar) if sidecar else None,
            "explicit": str(manifest_path) if manifest_path else None,
            "used": str(manifest_path or sidecar) if (manifest_path or sidecar) else None,
        },
        "warnings": warnings,
    }


def select_pptx_layout(presentation: Any, template: TemplatePackage, role: str) -> Any:
    layouts = _collect_layout_infos(presentation)
    role = normalize_role(role)
    if role in template.role_layouts:
        return _layout_by_name(presentation, template.role_layouts[role], role)

    inferred = infer_role_mappings(layouts)
    if role in inferred:
        return _layout_by_name(presentation, inferred[role]["layout_name"], role)

    blank_name = template.blank_layout
    if blank_name:
        return _layout_by_name(presentation, blank_name, role)

    blanks = _blank_layouts(layouts)
    if len(blanks) == 1:
        return _layout_by_name(presentation, blanks[0]["name"], role)
    if len(blanks) > 1:
        raise TemplateError(
            f"role {role!r} is not mapped and multiple blank layouts are present; "
            "add role_layouts or blank_layout to the template manifest"
        )
    raise TemplateError(
        f"role {role!r} is not mapped and no unambiguous blank layout exists; "
        "add role_layouts to the template manifest"
    )


def infer_role_mappings(layouts: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    patterns: dict[str, tuple[str, ...]] = {
        "cover": ("cover", "title slide"),
        "section": ("section", "divider"),
        "statement": ("statement", "title only"),
        "content": ("title and content", "content"),
        "two-column": ("two column", "two content", "columns"),
        "comparison": ("comparison", "compare"),
        "metrics": ("metric", "kpi"),
        "chart": ("chart", "graph"),
        "image": ("image", "picture", "photo"),
        "quote": ("quote", "testimonial"),
        "close": ("close", "closing", "thank"),
    }
    result: dict[str, dict[str, Any]] = {}
    for role, role_patterns in patterns.items():
        matches = [
            layout for layout in layouts
            if any(pattern in layout["name"].lower() for pattern in role_patterns)
        ]
        if len(matches) == 1:
            match = matches[0]
            result[role] = {
                "layout_index": match["index"],
                "layout_name": match["name"],
                "confidence": "name",
            }
    for role, matches in _placeholder_role_candidates(layouts).items():
        if role in result or len(matches) != 1:
            continue
        match = matches[0]
        result[role] = {
            "layout_index": match["index"],
            "layout_name": match["name"],
            "confidence": "placeholders",
        }
    return result


def _placeholder_role_candidates(
    layouts: list[dict[str, Any]]
) -> dict[str, list[dict[str, Any]]]:
    candidates: dict[str, list[dict[str, Any]]] = {role: [] for role in ROLES}
    for layout in layouts:
        tags = _placeholder_tags(layout)
        title_count = sum("title" in tag for tag in tags)
        subtitle_count = sum("subtitle" in tag for tag in tags)
        body_count = sum(
            any(marker in tag for marker in ("body", "object", "content"))
            for tag in tags
        )
        chart_count = sum("chart" in tag for tag in tags)
        picture_count = sum(
            any(marker in tag for marker in ("picture", "image", "media"))
            for tag in tags
        )
        if title_count >= 1 and subtitle_count >= 1 and body_count <= 1:
            candidates["cover"].append(layout)
        if title_count >= 1 and body_count == 1:
            candidates["content"].append(layout)
        if title_count >= 1 and body_count >= 2:
            candidates["two-column"].append(layout)
        if title_count >= 1 and body_count == 0 and subtitle_count == 0:
            candidates["statement"].append(layout)
        if title_count >= 1 and chart_count >= 1:
            candidates["chart"].append(layout)
        if title_count >= 1 and picture_count >= 1:
            candidates["image"].append(layout)
    return candidates


def _placeholder_tags(layout: dict[str, Any]) -> list[str]:
    tags: list[str] = []
    for placeholder in layout.get("placeholders", []):
        tags.append(str(placeholder.get("type", "")).lower())
        tags.append(str(placeholder.get("name", "")).lower())
    return tags


def deep_merge(base: Any, override: Any) -> Any:
    if isinstance(base, dict) and isinstance(override, dict):
        merged = dict(base)
        for key, value in override.items():
            merged[key] = deep_merge(merged.get(key), value)
        return merged
    if override is None:
        return base
    return override


def _load_directory_template(path: Path) -> TemplatePackage:
    if (path / "manifest.json").is_file():
        return _load_html_native_template(path, kind="directory")
    style = _read_json(path / "style.json")
    elements = _read_json(path / "elements.json")
    charts = _read_json(path / "charts.json")
    layouts = _read_json(path / "layouts.json")
    catalog = _load_catalog(path)
    name = str(style.get("name", path.name))
    _validate_package(name, style, elements, charts, layouts)
    _validate_catalog(name, path, catalog)
    return TemplatePackage(
        name=name,
        kind="directory",
        source_dir=path,
        style=style,
        elements=elements,
        charts=charts,
        layouts=layouts,
        catalog=catalog,
    )


def _load_html_native_template(path: Path, kind: str) -> TemplatePackage:
    manifest_path = path / "manifest.json"
    manifest = _read_json(manifest_path)
    name = str(manifest.get("name", path.name))
    template_value = manifest.get("template")
    if not isinstance(template_value, str) or not template_value:
        raise TemplateError(f"{manifest_path} requires a template path")
    source_template = (path / template_value).resolve()
    if not source_template.is_relative_to(path.resolve()):
        raise TemplateError(f"{manifest_path} template must stay inside the style directory")
    if not source_template.is_file() or source_template.suffix.lower() != ".html":
        raise TemplateError(f"{manifest_path} template is missing: {source_template}")

    roles_value = manifest.get("roles")
    if not isinstance(roles_value, list) or not all(
        isinstance(role, str) for role in roles_value
    ):
        raise TemplateError(f"{manifest_path} roles must be an array of strings")
    missing = [role for role in ROLES if role not in roles_value]
    if missing:
        raise TemplateError(f"{manifest_path} missing roles: {', '.join(missing)}")

    source = source_template.read_text(encoding="utf-8")
    style, charts = _derive_html_style(source, manifest, source_template)
    catalog = _load_catalog(path)
    _validate_catalog(name, path, catalog)
    return TemplatePackage(
        name=name,
        kind=kind,
        source_dir=path,
        source_template=source_template,
        manifest_path=manifest_path,
        manifest=manifest,
        style=style,
        elements={},
        charts=charts,
        layouts={
            "layout_model": "flow",
            "roles": {role: {"flow": role} for role in roles_value},
        },
        catalog=catalog,
    )


def _derive_html_style(
    source: str,
    manifest: dict[str, Any],
    source_template: Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    variables = {
        name: value.strip()
        for name, value in re.findall(r"--([a-z0-9-]+)\s*:\s*([^;]+);", source)
    }
    page_match = re.search(
        r"@page\s*\{[^}]*\bsize:\s*([0-9.]+)(mm|in)\s+([0-9.]+)(mm|in)",
        source,
        re.DOTALL | re.IGNORECASE,
    )
    if not page_match:
        raise TemplateError(f"{source_template} must define a two-dimensional @page size")

    def inches(value: str, unit: str) -> float:
        amount = float(value)
        return amount / 25.4 if unit.lower() == "mm" else amount

    def variable(name: str, fallback: str) -> str:
        return variables.get(name, fallback)

    def font_name(name: str, fallback: str) -> str:
        value = variable(name, fallback)
        reference = re.fullmatch(r"var\(--([a-z0-9-]+)\)", value)
        if reference:
            value = variable(reference.group(1), fallback)
        quoted = re.search(r'["\']([^"\']+)["\']', value)
        return quoted.group(1) if quoted else value.split(",", 1)[0].strip()

    colors = {
        "background": variable("parchment", "#F5F4ED"),
        "surface": variable("ivory", "#FAF9F5"),
        "surface_alt": variable("brand-tint", "#EEF2F7"),
        "text": variable("near-black", "#141413"),
        "muted": variable("stone", "#6B6A64"),
        "accent": variable("brand", "#1B365D"),
        "accent_alt": variable("olive", "#504E49"),
        "rule": variable("border-soft", "#E5E3D8"),
        "inverse_text": variable("ivory", "#FAF9F5"),
    }
    palette = [
        variables[key]
        for key in sorted(variables)
        if re.fullmatch(r"chart-[1-9][0-9]*", key)
    ]
    style = {
        "name": manifest.get("name"),
        "display_name": manifest.get("display_name", manifest.get("name")),
        "description": manifest.get("description", ""),
        "version": manifest.get("version", "1.0"),
        "slide": {
            "aspect_ratio": manifest.get("aspect_ratio", "16:9"),
            "width_in": inches(page_match.group(1), page_match.group(2)),
            "height_in": inches(page_match.group(3), page_match.group(4)),
        },
        "colors": colors,
        "fonts": {
            "heading": font_name("serif", "Georgia"),
            "body": font_name("sans", "Georgia"),
            "mono": font_name("mono", "Menlo"),
        },
        "attribution": manifest.get("attribution", {}),
    }
    return style, {"palette": palette or [colors["accent"], colors["accent_alt"]]}


def _validate_package(
    name: str,
    style: dict[str, Any],
    elements: dict[str, Any],
    charts: dict[str, Any],
    layouts: dict[str, Any],
) -> None:
    for label, value in {
        "style": style,
        "elements": elements,
        "charts": charts,
        "layouts": layouts,
    }.items():
        if not isinstance(value, dict):
            raise TemplateError(f"{name} {label}.json must be a JSON object")
    colors = style.get("colors", {})
    fonts = style.get("fonts", {})
    if not isinstance(colors, dict) or not {"background", "text", "accent"} <= set(colors):
        raise TemplateError(f"{name} style.json is missing required color tokens")
    if not isinstance(fonts, dict) or not {"heading", "body"} <= set(fonts):
        raise TemplateError(f"{name} style.json is missing heading/body fonts")
    roles = layouts.get("roles")
    if not isinstance(roles, dict):
        raise TemplateError(f"{name} layouts.json must define roles")
    missing = [role for role in ROLES if role != "visual" and role not in roles]
    if missing:
        raise TemplateError(f"{name} layouts.json missing roles: {', '.join(missing)}")


def _load_catalog(directory: Path) -> tuple[dict[str, Any], ...]:
    path = directory / "catalog.json"
    if not path.is_file():
        return ()
    data = _read_json(path)
    entries = data.get("visual_templates")
    if not isinstance(entries, list):
        raise TemplateError(f"{path} must define visual_templates as an array")
    if not all(isinstance(entry, dict) for entry in entries):
        raise TemplateError(f"{path} visual_templates must contain objects")
    return tuple(entries)


def _list_source_templates(directory: Path | None) -> list[str]:
    if directory is None:
        return []
    template_dir = directory / "templates"
    if not template_dir.is_dir():
        return []
    return sorted(
        str(path.relative_to(directory))
        for path in template_dir.glob("*.html")
        if path.is_file()
    )


def _validate_catalog(
    name: str,
    directory: Path,
    catalog: tuple[dict[str, Any], ...],
) -> None:
    seen: set[str] = set()
    for index, entry in enumerate(catalog, start=1):
        entry_id = entry.get("id")
        diagram = entry.get("diagram")
        component = entry.get("component")
        if not isinstance(entry_id, str) or not entry_id:
            raise TemplateError(f"{name} catalog entry {index} requires id")
        if entry_id in seen:
            raise TemplateError(f"{name} catalog has duplicate id {entry_id!r}")
        seen.add(entry_id)
        if diagram is not None and (not isinstance(diagram, str) or not diagram):
            raise TemplateError(
                f"{name} catalog entry {entry_id!r} diagram must be a filename"
            )
        if diagram is None and (not isinstance(component, str) or not component):
            raise TemplateError(
                f"{name} catalog entry {entry_id!r} requires diagram or component"
            )
        asset_dir = (directory / ("diagrams" if diagram is not None else "components")).resolve()
        asset_path = (asset_dir / str(diagram or component)).resolve()
        if not asset_path.is_relative_to(asset_dir):
            raise TemplateError(
                f"{name} catalog asset must stay in {asset_dir.name}/"
            )
        if not asset_path.is_file():
            raise TemplateError(
                f"{name} catalog asset is missing: {asset_path}"
            )


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise TemplateError(f"missing template file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise TemplateError(f"{path}: invalid JSON: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise TemplateError(f"{path} must contain a JSON object")
    return data


def _load_manifest_stack(
    sidecar_path: Path | None,
    explicit_path: Path | None,
) -> dict[str, Any]:
    manifest: dict[str, Any] = {}
    if sidecar_path:
        manifest = deep_merge(manifest, _read_json(sidecar_path))
    if explicit_path:
        manifest = deep_merge(manifest, _read_json(explicit_path))
    return manifest


def _dict_value(data: dict[str, Any], key: str) -> dict[str, Any]:
    value = data.get(key, {})
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise TemplateError(f"template manifest {key} must be an object")
    return value


def _manifest_sufficient_for_non_native(manifest: dict[str, Any]) -> bool:
    if not manifest:
        return False
    base_style = manifest.get("base_style")
    if isinstance(base_style, str) and base_style in builtin_template_names():
        return True
    style = manifest.get("style")
    layouts = manifest.get("layouts")
    if not isinstance(style, dict) or not isinstance(layouts, dict):
        return False
    colors = style.get("colors")
    fonts = style.get("fonts")
    roles = layouts.get("roles")
    return (
        isinstance(colors, dict)
        and {"background", "text", "accent"} <= set(colors)
        and isinstance(fonts, dict)
        and {"heading", "body"} <= set(fonts)
        and isinstance(roles, dict)
        and "cover" in roles
    )


def _manifest_role_layouts(manifest: dict[str, Any]) -> dict[str, str]:
    role_values = manifest.get("role_layouts", manifest.get("roles", {}))
    if not isinstance(role_values, dict):
        return {}
    result: dict[str, str] = {}
    for key, value in role_values.items():
        result[normalize_role(str(key))] = str(value)
    return result


def _collect_layout_infos(presentation: Any) -> list[dict[str, Any]]:
    layouts: list[dict[str, Any]] = []
    for index, layout in enumerate(presentation.slide_layouts):
        placeholders: list[dict[str, Any]] = []
        for placeholder in layout.placeholders:
            fmt = placeholder.placeholder_format
            placeholders.append(
                {
                    "idx": int(fmt.idx),
                    "type": str(fmt.type),
                    "name": placeholder.name,
                }
            )
        layouts.append(
            {
                "index": index,
                "name": layout.name,
                "placeholder_count": len(placeholders),
                "placeholders": placeholders,
            }
        )
    return layouts


def _blank_layouts(layouts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {"index": layout["index"], "name": layout["name"]}
        for layout in layouts
        if layout["placeholder_count"] == 0 or "blank" in layout["name"].lower()
    ]


def _layout_by_name(presentation: Any, name: str, role: str) -> Any:
    for layout in presentation.slide_layouts:
        if layout.name == name:
            return layout
    raise TemplateError(
        f"role {role!r} maps to layout {name!r}, but that layout was not found"
    )
