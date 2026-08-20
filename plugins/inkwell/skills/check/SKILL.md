---
name: check
description: 'Reviews PPTX, DOCX, PDF, and rendered pages against an approved brief, required content, design language, layout quality, and delivery constraints. Use for "检查 / review / QA / 是否符合设计". Not for silently editing files or root-causing an unknown rendering failure.'
---

# Check

Return an evidence-based acceptance decision for a document artifact.

## Outcome Contract

Compare the artifact with the approved brief and source material. Report a clear
result: `pass`, `pass with notes`, or `fail`, with blocking findings separated from
optional polish.

## Inspection Order

1. Confirm the expected deliverables exist, open, and match the requested formats.
2. Build a requirement matrix from the brief and trace each required fact, section,
   visual, brand rule, and output constraint to the artifact.
3. Inspect the editable source structure: styles, text editability, charts, images,
   notes, sections, and metadata as applicable.
4. Render the complete artifact. Inspect every page or slide, then zoom into dense,
   image-heavy, data-heavy, first, and last pages.
5. Compare repeated elements for consistency and check cross-format parity when
   both editable source and PDF are required.

## Acceptance Dimensions

| Dimension | Block when |
|---|---|
| Content | Required facts, sections, evidence, or calls to action are missing or wrong |
| Structure | The narrative order obscures the intended message or hierarchy |
| Visuals | A required chart, diagram, table, or image is absent, misleading, or illegible |
| Layout | Content clips, overlaps, overflows, breaks badly, or creates accidental blank pages |
| Design | Typography, color, spacing, and components contradict the approved direction |
| Delivery | Required files, editability, dimensions, naming, or compatibility are missing |

## Hard Rules

- Cite the page or slide and the violated requirement for every blocker.
- Distinguish observed defects from subjective preferences.
- Do not treat source-file validity as proof of visual correctness; render it.
- Do not rewrite the artifact unless the user explicitly changes the task to fixing.
- Route reproducible but unexplained technical failures to `diagnose`.

## Output

Provide the verdict, requirement coverage, blockers, non-blocking notes, and the
smallest concrete next action for each blocker.
