# PPTX Template Contract

Inkwell uses a single semantic deck model for native PPTX, HTML, PDF, and Marp.
The resolver converts `brief.json` into normalized slides, merges a template
package, and sends that model to one renderer. Renderers do not implement
style-specific branches.

## Brief schema

The accepted brief schema is `deck-schema.json`. Required top-level fields are:

- `title`: deck title.
- `slides`: ordered slides.

Supported optional top-level fields are `subtitle`, `audience`, `language`,
`aspect_ratio`, and `footer`. `aspect_ratio` is currently `16:9`.

Each slide requires `role` and `title`. Valid roles are:

`cover`, `section`, `statement`, `content`, `two-column`, `comparison`,
`metrics`, `chart`, `image`, `quote`, and `close`.

Role aliases are not part of the persisted schema. Agents should normalize user
language before writing the brief.

Image sources must be local paths relative to the brief and must remain inside the
brief directory. Absolute paths, parent-directory traversal, remote URLs, and data
URIs are rejected so all four render paths use the same explicit asset boundary.

## Template package schema

A built-in template package lives at:

```text
skills/pptx/assets/templates/<name>/
```

It contains four JSON files:

| File | Purpose |
|---|---|
| `style.json` | Slide size, colors, fonts, type scale, footer defaults |
| `elements.json` | Text and shape primitives keyed to style tokens |
| `charts.json` | Shared chart palette, axes, labels, and chart defaults |
| `layouts.json` | Role-to-region maps using normalized slide coordinates |

All coordinates in `layouts.json` are normalized `[x, y, width, height]` values
from `0` to `1`, relative to the current slide size.

## Precedence

Template resolution merges sources in this order, with later sources winning:

1. Built-in defaults for the selected style.
2. User PPTX sidecar manifest discovered at `<template-stem>.inkwell.json`.
3. Explicit `--template-manifest PATH`.
4. Brief-level footer settings.

For built-in style names (`editorial`, `business`, `technical`), all four output
paths are supported. For a raw `.pptx`, native PPTX output may use the file as a
base presentation. HTML, PDF, and Marp require a sidecar or explicit manifest with
sufficient `style`, `elements`, `charts`, and `layouts` sections; Inkwell does not
pretend to extract faithful CSS or Marp themes from arbitrary PowerPoint masters.

## User PPTX manifest

Sidecars use JSON:

```json
{
  "name": "client-template",
  "base_style": "business",
  "role_layouts": {
    "cover": "Title Slide",
    "content": "Title and Content",
    "chart": "Title and Content",
    "close": "Title Only"
  },
  "blank_layout": "Blank",
  "style": {},
  "elements": {},
  "charts": {},
  "layouts": {}
}
```

`base_style` is optional and defaults to `business` for user PPTX templates.
`role_layouts` maps semantic roles to exact PowerPoint layout names. Missing role
mappings may be inferred from layout names/placeholders only when reliable. If a
role cannot be mapped, Inkwell may use a blank layout with shared primitives only
when an unambiguous blank layout exists. Otherwise it fails with an actionable
message instead of selecting an arbitrary layout.
