<div align="center">
  <h1>Inkwell</h1>
  <p><b>Turn rough ideas into documents ready to share.</b></p>
  <a href="https://github.com/Duan-JM/Inkwell/actions/workflows/check.yml"><img src="https://img.shields.io/github/actions/workflow/status/Duan-JM/Inkwell/check.yml?style=flat-square" alt="Build status"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue.svg?style=flat-square" alt="License"></a>
</div>

## Why

Inkwell is a focused skill collection for document work. It separates discussion,
production, inspection, and diagnosis so an agent can choose the smallest workflow
that fits the request instead of mixing every concern into one oversized prompt.

| Skill | Use it for |
|---|---|
| `draft` | Turn an incomplete idea into an approved, production-ready document brief |
| `pptx` | Design slides once as HTML, then distribute them as PDF or PowerPoint |
| `word` | Produce a polished, editable Word document |
| `check` | Verify content coverage, design consistency, layout, and deliverables |
| `diagnose` | Find the root cause of rendering, pagination, font, or export problems |

## Install

**Claude Code**

```bash
/plugin marketplace add Duan-JM/Inkwell
/plugin install inkwell@inkwell
```

**Codex plugin marketplace**

```bash
codex plugin marketplace add Duan-JM/Inkwell
codex plugin add inkwell@inkwell
```

**Compatible agents**

```bash
npx skills add Duan-JM/Inkwell/plugins/inkwell -a universal -g -y
```

## Use

Skills trigger from natural-language requests. You can also name one explicitly:

```text
Use draft to turn these notes into a 10-slide product review brief.
Use pptx to design this brief as an editable HTML deck.
Use pptx to export the approved HTML as PDF and PowerPoint.
Use pptx to generate Marp Markdown and CSS when Markdown slides are required.
Use word to format this proposal as a client-ready DOCX.
Use check to compare the final files with the approved brief.
Use diagnose to find why the exported PDF has an extra blank page.
```

`draft` is the recommended entry point when audience, format, content structure, or
visual requirements are still unclear. `pptx` creates one editable standalone HTML
design, full-size PNGs for every page, and a contact-sheet preview. After
page-by-page review, the same HTML exports to PDF via WeasyPrint or to a visually
identical, image-based PowerPoint. Marp remains an explicit compatibility path
for Markdown slide workflows. `word` should produce editable source files, not
only previews. `check` reports evidence and blockers without silently rewriting
the artifact. `diagnose` proves a cause before proposing a fix.

The PPTX skill CLI is available for deterministic builds:

```bash
python3 -m pip install -r skills/pptx/requirements.txt
python3 skills/pptx/scripts/pptx.py list-templates
python3 skills/pptx/scripts/pptx.py design brief.json --template business --output deck.html
python3 skills/pptx/scripts/pptx.py design brief.json --template kami --output deck.html
python3 skills/pptx/scripts/pptx.py export deck.html --format pdf --output deck.pdf
python3 skills/pptx/scripts/pptx.py export deck.html --format pptx --output deck.pptx
# Compatibility command:
python3 skills/pptx/scripts/pptx.py build brief.json --template editorial --format marp --output deck.md
```

The `kami` package includes 18 AI-selectable, style-consistent HTML visual
templates for architecture, process, sequence, hierarchy, relationship, and
chart communication jobs. Diagram briefs use structured items and connections;
the canonical HTML renderer emits self-contained inline SVG before PDF or
image-based PPTX distribution.

## Develop

```bash
python3 -m pip install -r requirements.txt
make regenerate       # rebuild plugin mirrors and marketplace metadata
make test             # validate skills, generated files, and scripts
make visual           # render three HTML decks, page PNGs, and contact sheets
make package          # create dist/inkwell.zip
```

The CI check uploads the generated HTML files, full-size page PNGs, and contact
sheets as the `inkwell-visual-previews` artifact for visual review.

Source files live under `skills/`. Files under `plugins/inkwell/` and marketplace
metadata are generated; do not edit them directly.

## Acknowledgements

Special thanks to [@tw93](https://github.com/tw93) and
[tw93/Kami](https://github.com/tw93/Kami). The built-in `kami` slide preset and
visual catalog reimplement Kami's restrained editorial design principles and
diagram taxonomy for Inkwell's HTML-first rendering workflow. The MIT notice is preserved in
[`skills/pptx/references/kami-acknowledgement.md`](skills/pptx/references/kami-acknowledgement.md);
Kami fonts, showcase assets, example copy, and renderer source are not
redistributed.

## License

[Apache License 2.0](LICENSE)
