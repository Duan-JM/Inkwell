# Inkwell Skill Resolver

Choose one primary skill from the user's current objective. A workflow may hand off
to another skill, but do not load all skills preemptively.

| Skill | Trigger | Do not use for |
|---|---|---|
| `draft` | Requirements, audience, outline, content inventory, visual direction, or output format are unresolved | Producing the final PPTX or DOCX |
| `pptx` | The requested final artifact is an HTML-designed slide deck distributed as HTML, PDF, image-based PowerPoint, or explicit Marp Markdown | General document planning, editable PowerPoint elements, or a prose-first Word file |
| `word` | The requested final editable artifact is a Word document | Slide decks or layout debugging without a production request |
| `check` | A draft or final artifact must be compared with requirements and design constraints | Quietly fixing the artifact or diagnosing an unknown technical cause |
| `diagnose` | Rendering, pagination, font, image, compatibility, or export behavior is broken | Broad quality review or new artifact creation |

## Routing Notes

- If the user asks for a deck but key requirements are missing, start with `draft`
  and hand off to `pptx` after the brief is approved.
- If slide requirements are already decision-complete, route directly to `pptx`,
  create the canonical HTML design first, and export PDF or image-based PPTX only
  after the design is accepted. Use Marp only when explicitly requested.
- If the symptom is known but the cause is not, use `diagnose`; if the artifact is
  healthy and needs acceptance review, use `check`.
- If a request combines production and verification, produce with `pptx` or `word`,
  then run the `check` acceptance contract before delivery.
