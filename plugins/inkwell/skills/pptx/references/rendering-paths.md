# Rendering Paths

Inkwell treats standalone HTML as the canonical editable slide design. PDF and
PPTX are distribution exports of the approved HTML, so visual elements are
implemented and maintained once.

## Design

Use `design` to resolve a brief and template into one standalone HTML file:

```bash
python3 skills/pptx/scripts/pptx.py design brief.json \
  --template business \
  --output deck.html
```

The command also writes `deck-visual/page-NN.png` for full-size page review and
`deck.preview.png` as a navigation contact sheet. Both are rendered through the
same WeasyPrint engine used for distribution. Review or edit `deck.html`, then
export from that file. The HTML contains fixed 16:9 `<section>` slides,
flow-based content layouts, inline CSS, inline SVG charts, embedded local
images, slide-size metadata, and no runtime JavaScript.

Review every page PNG rather than approving from the contact sheet alone. Check
clipping and overlap, readable screenshot labels, title/body wrapping,
alignment, density, and font consistency. The renderer rejects HTML when one
slide fragments into more than one PDF page.

## PDF export

Use `export --format pdf` after the HTML design is accepted:

```bash
python3 skills/pptx/scripts/pptx.py export deck.html \
  --format pdf \
  --output deck.pdf
```

WeasyPrint reads the approved HTML directly. `@page` size and page-break rules
map each `<section>` to exactly one PDF page.

## PPTX export

Use `export --format pptx` when PowerPoint is needed as a distribution container:

```bash
python3 skills/pptx/scripts/pptx.py export deck.html \
  --format pptx \
  --output deck.pptx
```

Inkwell renders the approved HTML to PDF, rasterizes every page at 2x resolution,
and places one full-slide PNG on each PowerPoint slide. This preserves the
approved appearance and keeps the HTML renderer as the only element
implementation. PowerPoint text, shapes, and charts are intentionally not
editable; revise the HTML and export again.

## Marp compatibility

Marp is not part of the default design-to-distribution workflow. Use
`build --format marp` only when the user explicitly requires a Markdown-native
deck. Inkwell writes Markdown plus a sibling CSS theme:

```bash
python3 skills/pptx/scripts/pptx.py build brief.json \
  --template editorial \
  --format marp \
  --output deck.md
marp --theme deck.css deck.md --pdf
```

Marp CLI is optional and external. Verification checks the generated Markdown
and CSS structure without invoking Marp.

## Compatibility build command

`build --format html|pdf|pptx|marp` remains available for scripts written before
the staged workflow. Its PDF and PPTX paths still pass through the canonical HTML
renderer, but new workflows should use `design` followed by `export` so the HTML
can be reviewed or edited before distribution.
