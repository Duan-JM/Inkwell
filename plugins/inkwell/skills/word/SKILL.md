---
name: word
description: 'Creates and revises polished editable Word documents with semantic styles, page-aware layout, tables, figures, headers, footers, references, and rendered QA. Use for "做 Word / DOCX / proposal / report / formal document". Not for slide decks or unresolved document planning.'
---

# Word

Deliver an editable `.docx` that reads clearly on screen, prints reliably, and
preserves a coherent style system.

## Outcome Contract

Deliver the `.docx` source plus a PDF or page-image preview when local tooling
supports it. The document must use semantic styles and stable page structure rather
than ad hoc formatting.

## Production Contract

Confirm or infer from an approved brief:

- audience, purpose, language, and expected length;
- page size, margins, columns, and print requirements;
- section structure and heading hierarchy;
- required cover, table of contents, headers, footers, numbering, tables, figures,
  citations, appendices, and brand elements;
- accessibility and compatibility expectations.

If the structure or artifact contract is unresolved, hand off to `draft`.

## Build Rules

- Reuse existing DOCX helpers, templates, and styles before creating new ones.
- Define named paragraph and character styles; do not format repeated elements one
  paragraph at a time.
- Use real headings, lists, captions, page breaks, section breaks, table headers,
  and fields where the format supports them.
- Keep tables within the content width and repeat header rows across pages.
- Keep figures proportional, captioned, and tied to the surrounding explanation.
- Control widows, orphans, stranded headings, blank pages, and excessive whitespace
  without brittle runs of empty paragraphs.
- Use headers, footers, page numbers, and section-specific layout consistently.
- Never embed confidential source material or machine-local paths in metadata.

## Verification

Render the document and inspect every page for content coverage, hierarchy, table
splits, clipped content, image quality, page transitions, numbering, headers,
footers, font substitution, and unexpected blank pages. Reopen the source when
possible to confirm it is structurally valid and editable.

## Output

State generated file paths, page count if rendered, and any compatibility or font
limitations. Do not present an unrendered source as visually verified.
