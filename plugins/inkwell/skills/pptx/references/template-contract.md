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

## Template package schema

A built-in or user template package is a directory containing:

```text
<template>/
├── style.json
├── elements.json
├── charts.json
├── layouts.json
├── catalog.json
└── components/
    └── <visual-id>.html
```

| File | Purpose |
|---|---|
| `style.json` | Slide size, colors, fonts, type scale, footer defaults |
| `elements.json` | HTML text and shape primitives keyed to style tokens |
| `charts.json` | SVG chart palette, axes, labels, and chart defaults |
| `layouts.json` | Role-to-flow-layout mapping for semantic slide structures |
| `catalog.json` | Optional AI-selectable visual IDs, communication jobs, data kinds, component files, and complexity limits |
| `components/*.html` | Optional semantic `<template>` references with slot markers; runtime output is generated from structured data |

`layouts.json` uses `layout_model: "flow"` and maps each role to a reusable flow
such as `cover-stack`, `content-grid`, or `media-stack`. Variable content must
remain in document flow. Fixed normalized regions are not part of the current
contract because they clip variable text and silently shrink screenshot
evidence.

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

Built-in styles (`editorial`, `business`, `kami`, `technical`) and template
directories can drive the canonical HTML directly. The `kami` preset is an
Inkwell reimplementation inspired by `tw93/Kami`; its acknowledgement and MIT
notice live in `kami-acknowledgement.md`. A raw `.pptx` cannot: Inkwell does not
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
