# Rendering Paths

Inkwell treats native PPTX, HTML, PDF, and Marp as first-class outputs. The path is
selected by requested artifact semantics, not by a single preview pipeline.

## Native PPTX

Use `--format pptx` when the user requests editable PowerPoint. Text, shapes, and
bar/line/donut charts are native editable PowerPoint objects. A raw user `.pptx`
may be opened as the base presentation so its masters and layouts are preserved.
Sidecar manifests can map semantic roles to layout names and override shared
style, element, chart, and layout tokens.

## HTML

Use `--format html` when the user requests a browser-viewable slide deck or a
portable source for PDF rendering. Output is one standalone HTML file with CSS
variables from the resolved style tokens, fixed 16:9 `<section>` slides, semantic
layout classes, inline SVG charts, local image references or data URIs, and no
runtime JavaScript.

## PDF

Use `--format pdf` when the user requests PDF fidelity. Inkwell generates the HTML
deck and calls the WeasyPrint Python API. The HTML includes `@page` size and page
break rules so each slide maps to one PDF page. If WeasyPrint is missing or its
native dependencies are unavailable, the CLI reports the dependency failure
clearly.

## Marp

Use `--format marp` when the user requests Markdown slides. Inkwell writes the
Markdown file and a sibling generated CSS file, for example `deck.md` and
`deck.css`. Frontmatter references a deterministic theme name. The Markdown uses
semantic classes and HTML snippets that share the same layout and chart model as
the other renderers.

Marp CLI is intentionally optional and is not installed by Inkwell. To render the
generated files, run:

```bash
marp --theme deck.css deck.md --pdf
```

Verification of `--format marp` checks source structure and the CSS sibling
without requiring the Marp CLI.
