# Slide Template Contract

Inkwell resolves `brief.json` and one style package into a canonical standalone
HTML deck. The approved HTML is then exported to PDF or image-based PPTX.
Renderers do not implement style-specific branches, and there is no parallel
native PowerPoint element system.

## Brief schema

The accepted brief schema is `deck-schema.json`. Required top-level fields are:

- `title`: deck title.
- `slides`: ordered slides.

Supported optional top-level fields are `subtitle`, `audience`, `language`,
`aspect_ratio`, and `footer`. `aspect_ratio` is currently `16:9`.

Each slide requires `role` and `title`. Valid roles are:

`cover`, `section`, `statement`, `content`, `two-column`, `comparison`,
`metrics`, `chart`, `image`, `quote`, and `close`.
`visual` is also supported for structured diagrams selected from a template
package catalog.

Role aliases are not part of the persisted schema. Agents should normalize user
language before writing the brief.

Image sources must be local paths relative to the brief and must remain inside
the brief directory. Absolute paths, parent-directory traversal, remote URLs,
and data URIs are rejected so the canonical HTML is self-contained and cannot
embed arbitrary local files.

An image slide accepts either `image` for backward-compatible single-image
briefs or `images` for one to three explicit panels; do not provide both.
Each image may define `kind` (`screenshot`, `photo`, `document`, or `logo`),
`fit` (`contain` or `cover`), `position`, `alt`, and `label`. Screenshots,
documents, and logos default to `contain`; photos default to `cover`. More than
three panels are rejected so dense evidence must be split across slides.

## HTML-native style package schema

New built-in or user styles use one canonical HTML visual definition:

```text
assets/style/<style>/
├── manifest.json
├── catalog.json
├── diagrams/
│   └── <visual-id>.html
├── fonts/
├── images/
└── templates/
    └── <deck-template>.html
```

| File | Purpose |
|---|---|
| `manifest.json` | Style identity, canonical template path, supported semantic roles, version, and attribution |
| `catalog.json` | Optional AI-selectable visual IDs, communication jobs, data kinds, diagram files, and complexity limits |
| `diagrams/*.html` | Standalone editable diagram templates; runtime output is generated from structured brief data rather than parsing these files |
| `fonts/` | Redistributable local fonts used by this style; restricted fonts remain documented fallbacks rather than bundled binaries |
| `images/` | Style-owned logos and other reusable image assets |
| `templates/*.html` | Canonical editable deck and its complete CSS; Kami intentionally ships only `slide.html` |

The generic renderer reads the `<style>` block directly from the canonical
template and emits semantic slide markup for the roles declared by
`manifest.json`. Colors, fonts, type scale, components, charts, and layout CSS
must not be repeated in JSON. Variable content remains in document flow; fixed
normalized regions are forbidden because they clip variable text and silently
shrink screenshot evidence.

`business`, `editorial`, and `technical` still use the legacy four-file JSON
adapter for compatibility. Do not copy that structure when adding a new style;
migrate those styles separately when canonical HTML templates exist.

For diagram slides, use `role: visual` and provide:

```json
{
  "visual": {
    "template": "architecture",
    "items": [
      {"id": "edge", "label": "Edge", "group": "Access"},
      {"id": "api", "label": "API", "group": "Runtime"}
    ],
    "connections": [
      {"from": "edge", "to": "api", "label": "route"}
    ]
  }
}
```

Item IDs must be unique and connections must reference declared items. The
renderer turns this data into self-contained inline SVG; component HTML files
are authoring references, not a second rendering implementation. Supported
advanced chart types include `candlestick` and `waterfall`.

## Precedence

Template resolution merges sources in this order, with later sources winning:

1. Built-in defaults for the selected style.
2. Auto-discovered `<template-stem>.inkwell.json` sidecar.
3. Explicit `--template-manifest PATH`.
4. Brief-level footer settings.

Built-in styles (`editorial`, `business`, `kami`, `technical`) and style
directories can drive the canonical HTML directly. Kami is the first
HTML-native package; its `slide.html` is the only visual source of truth. The
`kami` preset is an
Inkwell integration of `tw93/Kami`; its acknowledgement, source revision, and
MIT notice live in `kami-acknowledgement.md`. A raw `.pptx` cannot: Inkwell does not
extract HTML styles from PowerPoint masters. A `.pptx` path is accepted only
with a sidecar or explicit manifest containing a built-in `base_style` or
sufficient explicit style and layout tokens. The PowerPoint file itself is
ignored during rendering.

## User manifest

A manifest can adapt a built-in style without duplicating a full template:

```json
{
  "name": "client-template",
  "base_style": "business",
  "style": {
    "colors": {
      "accent": "#1B365D"
    }
  },
  "elements": {},
  "charts": {},
  "layouts": {}
}
```

`base_style` defaults to `business` only after a valid manifest is present.
Legacy `role_layouts` and `blank_layout` keys may still appear in inspected
PowerPoint sidecars, but they do not affect HTML, PDF, or image-based PPTX
rendering. New custom templates should use a template directory rather than a
PowerPoint master.
