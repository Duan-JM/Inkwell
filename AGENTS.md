# Inkwell Agent Guide

## Project

Inkwell is a document workflow skill collection. The five skills are `draft`,
`pptx`, `word`, `check`, and `diagnose`.

## Repository Map

- `VERSION`: single source of truth for the release version.
- `skills/RESOLVER.md`: routing table for the collection.
- `skills/*/SKILL.md`: source skill entrypoints.
- `scripts/build_metadata.py`: generates plugin mirrors and marketplace metadata.
- `scripts/verify_skills.py`: validates source skill structure and routing.
- `scripts/package-skill.sh`: builds the distributable archive.
- `plugins/inkwell/`, `.claude-plugin/marketplace.json`, and
  `.agents/plugins/marketplace.json`: generated distribution surfaces.

## Commands

```bash
make regenerate
make test
make package
```

## Working Rules

- Edit files under `skills/`, then run `make regenerate`.
- Keep adaptive decisions in skills and deterministic checks in scripts.
- For `pptx`, keep native PPTX, standalone HTML, PDF via WeasyPrint, and Marp
  Markdown/CSS as coequal rendering paths fed by the same style tokens and
  semantic layout model.
- Raw user `.pptx` templates may drive native PPTX directly. For HTML, PDF, and
  Marp, require an explicit Inkwell manifest or built-in style; never pretend to
  extract a faithful web theme from arbitrary PowerPoint masters.
- Every skill description must state both its trigger and its exclusion boundary.
- Keep `skills/RESOLVER.md` synchronized with skill names and routing.
- `draft` defines the artifact contract; production skills must honor it or state
  why an approved constraint cannot be met.
- `check` evaluates; it does not silently modify a deliverable.
- `diagnose` establishes a reproducible root cause before changing files.
- Generated files must never become independent sources of truth.
- Do not commit user documents, temporary renders, extracted images, or private
  brand assets.

## Adding or Changing a Skill

1. Update `skills/<name>/SKILL.md` and `skills/RESOLVER.md`.
2. Put optional detail in `references/` and deterministic helpers in `scripts/`.
3. Run `make regenerate`, then `make test` and `make package`.
