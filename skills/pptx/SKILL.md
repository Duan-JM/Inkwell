---
name: pptx
description: 'Designs slide decks as editable standalone HTML, then exports the approved design to PDF or image-based PowerPoint; also supports explicit Marp compatibility output. Use for "做 PPT / slide deck / PowerPoint / pptx / slide HTML / Marp". Not for editable PowerPoint elements, Word documents, or unresolved early-stage planning.'
---

# PPTX

Deliver a reviewed HTML slide design whose narrative and visuals meet the agreed
brief, then export that exact design for distribution. HTML is the only editable
design surface. PDF and PPTX are derivatives, not parallel element renderers.

## Outcome Contract

The default workflow has two stages:

1. Design: build standalone HTML, one PNG per page, and a contact sheet for review.
2. Distribute: export the approved HTML to PDF or image-based PPTX.

PPTX intentionally contains one full-slide image per page. Text, shapes, and
charts are not editable in PowerPoint; edit the canonical HTML and export again.
Use Marp Markdown plus generated CSS only when the user explicitly requests a
Markdown-native deck.

## Production Contract

Before building, confirm or infer from an approved brief:

- audience, presentation setting, language, and slide count;
- aspect ratio and template or brand constraints;
- narrative arc and per-slide takeaway;
- required data, citations, images, diagrams, and speaker notes;
- whether PDF, image-based PPTX, or explicit Marp output is required.

If editable PowerPoint elements are a hard requirement, state that this skill
does not provide them instead of silently switching to a second renderer.

If a consequential item is missing, hand off to `draft`.

## Build Rules

- Use the repository's existing presentation library and helpers when available.
- Establish theme tokens once: page size, margins, grid, type scale, colors,
  chart palette, and reusable components.
- Resolve templates through `brief.json -> style/template resolver -> canonical
  HTML design -> requested distribution output`.
- Do not duplicate per-style renderer logic. New built-in styles are
  HTML-native packages under `assets/style/<style>/`: `manifest.json` points to
  the canonical HTML template, whose CSS is consumed directly by the generic
  renderer. The older JSON adapter remains only for legacy built-ins.
- Use one dominant idea per slide and a visible reading order.
- Keep variable text in flex, grid, or normal document flow. Absolute positioning
  is reserved for non-variable decoration; never put titles, body copy, metrics,
  or screenshots in fixed clipping regions.
- Prefer a chart, diagram, or structured comparison when it communicates faster
  than prose. Do not decorate slides with meaningless graphics.
- Keep data labels, units, time ranges, sources, and legends unambiguous.
- Preserve aspect ratio when placing images; crop deliberately, never stretch.
- Assign an image job before placement. Product screenshots and documents use
  stable padded `contain` frames; photos may use `cover` with an intentional
  focal position.
- Use one primary evidence shape per slide. Keep screenshot comparisons to two
  readable panels when possible and never more than three; split denser evidence
  across adjacent slides instead of shrinking a montage.
- Keep the HTML design editable; PPTX export is intentionally rasterized.
- Avoid overflow, clipped text, accidental overlap, stranded headings, and tiny
  footnotes used to hide excess content.

## Verification

Run the deterministic verifier for the chosen artifact unless the user explicitly
requests otherwise. HTML checks metadata, sections, and no scripts. PDF checks
actual PDF structure and page count. PPTX verification requires exactly one
full-slide image per page. Marp checks frontmatter, separators, and sibling CSS.

The `design` command writes `<stem>-visual/page-NN.png` plus the contact sheet.
Inspect every page PNG at full size; the contact sheet alone is not approval.
Check clipping and overlap, screenshot-label readability, title/body wrapping,
alignment, density, and font consistency before exporting.

## Template Precedence

Templates merge in this order, with later values winning:

1. Built-in style package: `editorial`, `business`, `kami`, or `technical`.
2. User PPTX sidecar manifest discovered at `<template-stem>.inkwell.json`.
3. Explicit `--template-manifest PATH`.
4. Brief footer settings.

A raw user `.pptx` never drives rendering. It may be accompanied by a manifest
with `base_style` or sufficient explicit HTML style/layout tokens, but the
PowerPoint master and layouts are not used. Prefer a template directory for new
custom styles.

The `kami` style integrates the restrained editorial system published by
[`tw93/Kami`](https://github.com/tw93/Kami). See
`references/kami-acknowledgement.md` for the special thanks and MIT notice.
Its source asset is `assets/style/kami/templates/slide.html`; use that file as
the canonical starting point and the renderer's only Kami visual definition,
then keep variable content in flow and export the approved rendering through
Inkwell. The style also
exposes an AI-selectable diagram catalog in `assets/style/kami/catalog.json`.
Select by communication job rather than appearance:

| Communication job | Template |
|---|---|
| Bounded systems or a dense system landscape | `architecture`, `architecture-board` |
| Process, decisions, states, or handoffs | `flowchart`, `state-machine`, `swimlane` |
| Time-ordered interactions or milestones | `sequence`, `timeline` |
| Hierarchy, layers, data entities, or classes | `tree`, `layer-stack`, `er`, `class` |
| Positioning or overlap | `quadrant`, `venn` |
| Comparison, trend, composition, market range, or cumulative bridge | `bar-chart`, `line-chart`, `donut-chart`, `candlestick`, `waterfall` |

Use `role: visual` with structured `visual.items` and `visual.connections` for
diagram templates. Use `role: chart` with structured `chart` data for chart
templates. Keep ordinary diagrams near nine nodes; use `architecture-board`
only when grouped density is itself the point.

Before authoring a Kami deck, read the relevant upstream-derived references in
`references/kami/`: `writing.md` and the Slides section of `anti-patterns.md`
for every deck; the Deck Recipe in `design.md` when changing layout; and
`diagrams.md` plus `mermaid.md` when a visual is required. Apply
`brand-profile.md` only when the user has supplied a Kami brand profile.
Inkwell's artifact and verification contracts override upstream build commands.

## Commands

```bash
python3 -m pip install -r skills/pptx/requirements.txt
python3 skills/pptx/scripts/pptx.py list-templates
python3 skills/pptx/scripts/pptx.py inspect template.pptx --json
python3 skills/pptx/scripts/pptx.py design brief.json --template business --output deck.html
python3 skills/pptx/scripts/pptx.py export deck.html --format pdf --output deck.pdf
python3 skills/pptx/scripts/pptx.py export deck.html --format pptx --output deck.pptx
# Compatibility commands:
python3 skills/pptx/scripts/pptx.py build brief.json --template editorial --format html --output deck.html
python3 skills/pptx/scripts/pptx.py build brief.json --template editorial --format marp --output deck.md
python3 skills/pptx/scripts/pptx.py verify deck.pptx --brief brief.json
```

Marp CLI is optional and external. To render generated Marp files:

```bash
marp --theme deck.css deck.md --pdf
```

## Output

State the HTML, page-visual directory, contact sheet, and exported file paths,
slide count, format, and any unresolved limitations. Explicitly state that PPTX
elements are not editable. Do not claim completion when rendering, page-level
visual review, or required content is missing.
