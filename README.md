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
| `pptx` | Produce PowerPoint, HTML, PDF, or Marp slide decks from one template system |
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
Use pptx to build the approved deck as an editable PowerPoint.
Use pptx to build this slide brief as standalone HTML.
Use pptx to export the deck as a WeasyPrint PDF.
Use pptx to generate Marp Markdown and CSS.
Use word to format this proposal as a client-ready DOCX.
Use check to compare the final files with the approved brief.
Use diagnose to find why the exported PDF has an extra blank page.
```

`draft` is the recommended entry point when audience, format, content structure, or
visual requirements are still unclear. `pptx` chooses the requested slide path:
native editable PPTX for PowerPoint editing, standalone HTML for browser delivery,
HTML/WeasyPrint for PDF fidelity, and Marp Markdown plus CSS for Markdown slide
workflows. `word` should produce editable source files, not only previews. `check`
reports evidence and blockers without silently rewriting the artifact. `diagnose`
proves a cause before proposing a fix.

The PPTX skill CLI is available for deterministic builds:

```bash
python3 -m pip install -r skills/pptx/requirements.txt
python3 skills/pptx/scripts/pptx.py list-templates
python3 skills/pptx/scripts/pptx.py build brief.json --template editorial --format pptx --output deck.pptx
python3 skills/pptx/scripts/pptx.py build brief.json --template business --format html --output deck.html
python3 skills/pptx/scripts/pptx.py build brief.json --template technical --format pdf --output deck.pdf
python3 skills/pptx/scripts/pptx.py build brief.json --template editorial --format marp --output deck.md
```

## Develop

```bash
python3 -m pip install -r requirements.txt
make regenerate       # rebuild plugin mirrors and marketplace metadata
make test             # validate skills, generated files, and scripts
make package          # create dist/inkwell.zip
```

Source files live under `skills/`. Files under `plugins/inkwell/` and marketplace
metadata are generated; do not edit them directly.

## License

[Apache License 2.0](LICENSE)
