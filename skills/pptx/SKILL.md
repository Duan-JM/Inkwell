---
name: pptx
description: 'Creates PowerPoint, HTML, PDF, or Marp slide decks from an approved brief or complete requirements, with editable native PPTX when requested and coequal HTML/WeasyPrint/Marp paths. Use for "做 PPT / slide deck / PowerPoint / pptx / slide HTML / Marp". Not for Word documents or unresolved early-stage planning.'
---

# PPTX

Deliver the requested slide artifact whose narrative, visuals, and rendered output
all meet the agreed brief. Native PPTX, standalone HTML, PDF via WeasyPrint, and
Marp Markdown are first-class coequal paths.

## Outcome Contract

Path selection is explicit:

- Editable PowerPoint requested: build native `.pptx`.
- PDF fidelity requested: build through the HTML/WeasyPrint path.
- Markdown slides requested: build Marp Markdown plus generated CSS.
- Browser-viewable slides requested: build standalone HTML.

For native PPTX, text, shapes, and bar/line/donut charts should remain editable.
For HTML, PDF, and Marp, preserve the same content, style tokens, chart theme, and
semantic layouts instead of treating them as previews of another renderer.

## Production Contract

Before building, confirm or infer from an approved brief:

- audience, presentation setting, language, and slide count;
- aspect ratio and template or brand constraints;
- narrative arc and per-slide takeaway;
- required data, citations, images, diagrams, and speaker notes;
- whether the deck must be fully editable and whether PDF is also required.

If a consequential item is missing, hand off to `draft`.

## Build Rules

- Use the repository's existing presentation library and helpers when available.
- Establish theme tokens once: page size, margins, grid, type scale, colors,
  chart palette, and reusable components.
- Resolve templates through `brief.json -> style/template resolver -> shared
  semantic layout model -> requested output`.
- Do not duplicate per-style renderer logic. Built-in styles live as JSON
  packages under `assets/templates/<style>/`.
- Use one dominant idea per slide and a visible reading order.
- Prefer a chart, diagram, or structured comparison when it communicates faster
  than prose. Do not decorate slides with meaningless graphics.
- Keep data labels, units, time ranges, sources, and legends unambiguous.
- Preserve aspect ratio when placing images; crop deliberately, never stretch.
- Keep text and major shapes editable unless the user approves rasterization.
- Avoid overflow, clipped text, accidental overlap, stranded headings, and tiny
  footnotes used to hide excess content.

## Verification

Run the deterministic verifier for the chosen artifact unless the user explicitly
requests otherwise. PPTX verification reopens the deck, HTML checks sections and
no scripts, PDF checks actual PDF structure/page count, and Marp checks
frontmatter, slide separators, and the sibling CSS theme.

## Template Precedence

Templates merge in this order, with later values winning:

1. Built-in style package: `editorial`, `business`, or `technical`.
2. User PPTX sidecar manifest discovered at `<template-stem>.inkwell.json`.
3. Explicit `--template-manifest PATH`.
4. Brief footer settings.

A raw user `.pptx` is meaningful directly only for native PPTX output. For HTML,
PDF, or Marp, require a manifest with `base_style` or sufficient explicit style
tokens; do not claim to extract a faithful CSS/Marp theme from PPTX masters.

## Commands

```bash
python3 -m pip install -r skills/pptx/requirements.txt
python3 skills/pptx/scripts/pptx.py list-templates
python3 skills/pptx/scripts/pptx.py inspect template.pptx --json
python3 skills/pptx/scripts/pptx.py build brief.json --template editorial --format pptx --output deck.pptx
python3 skills/pptx/scripts/pptx.py build brief.json --template business --format html --output deck.html
python3 skills/pptx/scripts/pptx.py build brief.json --template technical --format pdf --output deck.pdf
python3 skills/pptx/scripts/pptx.py build brief.json --template editorial --format marp --output deck.md
python3 skills/pptx/scripts/pptx.py verify deck.pptx --brief brief.json
```

Marp CLI is optional and external. To render generated Marp files:

```bash
marp --theme deck.css deck.md --pdf
```

## Output

State the generated file paths, slide count, format, and any unresolved limitations.
Do not claim completion when rendering or required content is missing.
