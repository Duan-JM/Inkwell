# Kami Style

This directory contains the slide-specific subset imported from
[`tw93/Kami`](https://github.com/tw93/Kami) at commit
`8bf6f46f74b5b640fa5612736a5cd24c724b7eca`.

```text
kami/
├── diagrams/   Standalone editable diagram and chart templates
├── fonts/      Redistributable local font assets and their license
├── images/     Style-owned image assets
└── templates/  Canonical deck starting points
```

Only `templates/slide.html` is imported. Resume, letter, portfolio, report,
landing-page, Marp, demo, showcase, and renderer assets are intentionally
excluded.

`manifest.json` exposes the style identity, supported semantic roles, source
template, and attribution. `catalog.json` maps communication jobs to diagrams.
All visual tokens, components, and flow-layout rules live in `slide.html`; Kami
does not maintain parallel `style.json`, `elements.json`, `charts.json`, or
`layouts.json` definitions.
