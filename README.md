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
| `pptx` | Produce an editable PowerPoint presentation and its supporting assets |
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
Use word to format this proposal as a client-ready DOCX.
Use check to compare the final files with the approved brief.
Use diagnose to find why the exported PDF has an extra blank page.
```

`draft` is the recommended entry point when audience, format, content structure, or
visual requirements are still unclear. `pptx` and `word` should produce editable
source files, not only previews. `check` reports evidence and blockers without
silently rewriting the artifact. `diagnose` proves a cause before proposing a fix.

## Develop

```bash
make regenerate       # rebuild plugin mirrors and marketplace metadata
make test             # validate skills, generated files, and scripts
make package          # create dist/inkwell.zip
```

Source files live under `skills/`. Files under `plugins/inkwell/` and marketplace
metadata are generated; do not edit them directly.

## License

[Apache License 2.0](LICENSE)
