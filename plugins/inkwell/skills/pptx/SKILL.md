---
name: pptx
description: 'Creates and revises editable PowerPoint presentations from an approved brief or complete requirements, including slide narrative, charts, diagrams, speaker-ready layout, and rendered previews. Use for "做 PPT / slide deck / PowerPoint / pptx". Not for Word documents or unresolved early-stage planning.'
---

# PPTX

Deliver an editable presentation whose narrative, visuals, and rendered output all
meet the agreed brief.

## Outcome Contract

Deliver the `.pptx` source plus a rendered preview when local tooling supports it.
Every slide must have a clear takeaway, intentional hierarchy, and editable text.
Charts and diagrams should remain editable where practical.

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
- Establish theme tokens once: page size, margins, grid, type scale, colors, and
  reusable components.
- Use one dominant idea per slide and a visible reading order.
- Prefer a chart, diagram, or structured comparison when it communicates faster
  than prose. Do not decorate slides with meaningless graphics.
- Keep data labels, units, time ranges, sources, and legends unambiguous.
- Preserve aspect ratio when placing images; crop deliberately, never stretch.
- Keep text and major shapes editable unless the user approves rasterization.
- Avoid overflow, clipped text, accidental overlap, stranded headings, and tiny
  footnotes used to hide excess content.

## Verification

Render all slides, inspect a montage and representative full-size slides, and check:
content coverage, narrative order, contrast, alignment, consistency, overflow,
image quality, chart legibility, slide count, and source-file editability.

## Output

State the generated file paths, slide count, format, and any unresolved limitations.
Do not claim completion when rendering or required content is missing.
