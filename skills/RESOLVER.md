# Inkwell Skill Resolver

Choose one primary skill from the user's current objective. A workflow may hand off
to another skill, but do not load all skills preemptively.

| Skill | Trigger | Do not use for |
|---|---|---|
| `draft` | Requirements, audience, outline, content inventory, visual direction, or output format are unresolved | Producing the final PPTX or DOCX |
| `pptx` | The requested final artifact is a slide deck: editable PowerPoint, standalone HTML slides, PDF slides, or Marp Markdown | General document planning or a prose-first Word file |
| `word` | The requested final editable artifact is a Word document | Slide decks or layout debugging without a production request |
| `check` | A draft or final artifact must be compared with requirements and design constraints | Quietly fixing the artifact or diagnosing an unknown technical cause |
| `diagnose` | Rendering, pagination, font, image, compatibility, or export behavior is broken | Broad quality review or new artifact creation |

## Routing Notes

- If the user asks for a deck but key requirements are missing, start with `draft`
  and hand off to `pptx` after the brief is approved.
- If slide requirements are already decision-complete, route directly to `pptx`
  and choose native PPTX, HTML, PDF/WeasyPrint, or Marp based on the requested
  output semantics.
- If the symptom is known but the cause is not, use `diagnose`; if the artifact is
  healthy and needs acceptance review, use `check`.
- If a request combines production and verification, produce with `pptx` or `word`,
  then run the `check` acceptance contract before delivery.
