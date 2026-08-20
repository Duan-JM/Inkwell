---
name: diagnose
description: 'Finds root causes for broken document rendering, pagination, font substitution, image loss, chart corruption, export mismatch, or Office compatibility. Use for "定位原因 / diagnose / blank page / font changed / export broken". Not for broad design review or creating a new document.'
---

# Diagnose

Prove why a document behaves incorrectly and identify the smallest reliable fix.

## Outcome Contract

Finish with a reproducible symptom, evidence-backed root cause, affected scope, and
a minimal fix with a verification method. If the evidence is insufficient, state
the remaining hypotheses and the next discriminating test.

## Diagnostic Loop

1. Record the exact symptom, expected behavior, application and version, operating
   system, input format, output format, and reproduction steps.
2. Preserve the original artifact. Work from a copy and capture the failing output.
3. Reduce the problem along independent axes: content, styles, fonts, media,
   pagination, renderer, export path, and target application.
4. Change one variable at a time. Compare source structure and rendered output
   before and after each test.
5. Confirm the cause by making the symptom disappear under the predicted condition
   and reappear when that condition is restored.
6. Apply or recommend the narrowest fix, then rerun the original reproduction.

## Common Evidence

- font inventory and substitution in the source and exported PDF;
- page, section, paragraph, and keep-with-next settings;
- slide bounds, text metrics, crop values, and unsupported effects;
- relationship files, missing media, corrupted archives, and invalid XML;
- renderer logs, application warnings, generated previews, and environment versions;
- differences between Office, LibreOffice, browser, and headless render paths.

## Hard Rules

- Do not overwrite the only copy of a user artifact.
- Do not jump from correlation to cause.
- Do not apply broad formatting changes before isolating the failing condition.
- Separate source defects from renderer limitations and environment differences.
- Redact private document content from logs and reports.

## Output

Report: Symptom, Reproduction, Evidence, Root Cause, Scope, Fix, Verification, and
Remaining Risk.
