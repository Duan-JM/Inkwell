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
- For `pptx`, treat standalone HTML as the canonical editable design. PDF and
  image-based PPTX are distribution exports of that exact HTML rendering.
- Keep PPTX slides intentionally non-editable: one full-slide image per page
  preserves the approved design without maintaining a second element renderer.
- Keep variable slide content in normal flow, flex, or grid; never put titles,
  body copy, metrics, or screenshots in fixed absolute regions.
- Treat screenshots as explicit evidence slots: use `contain`, no more than
  three panels per slide, and split dense evidence rather than shrinking it.
- Visual sign-off requires every generated page PNG at full size. A contact
  sheet is navigation evidence, not sufficient review.
- Marp is an explicit compatibility output, not part of the default
  design-to-distribution workflow.
- Raw user `.pptx` files never drive rendering. Require an Inkwell sidecar with a
  built-in `base_style` or explicit HTML style/layout tokens; never pretend to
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
