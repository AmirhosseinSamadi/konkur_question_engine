# Spatial evaluation of existing user annotations

Annotation identifiers are opaque. No printed-number equality or renumbering is used. The original draft JSON is preserved; explicit user verification is separate.

Review basis: separate explicit user attestation. Valid annotated questions: 32. Options: 128.

Scope: annotated question interiors. Declared pages are not assumed fully annotated. Predictions outside that scope are unassessed. IoU includes over-wide margins, merged content and any extra pages. Ambiguous matches remain separate.

| Metric | baseline | improved |
|---|---|---|
| Question detection precision (annotated ROI scope) | 50.00% | 64.00% |
| Question detection recall (annotated questions) | 34.38% | 50.00% |
| Strict question boundary accuracy (IoU>=0.8) | 12.50% | 18.75% |
| Option detection precision (annotated ROI scope) | 71.11% | 77.59% |
| Option detection recall | 25.00% | 35.16% |
| Strict option boundary accuracy (IoU>=0.8) | 5.47% | 7.81% |
| Conditional parent association | 100.00% | 100.00% |
| End-to-end correct parent and option position | 17.97% | 27.34% |

Detection requires IoU>=0.5; strict boundaries require minimum per-page IoU>=0.8. Conditional association excludes undetected questions/options. End-to-end accuracy retains all annotated options. These are geometric measures, not text accuracy.

See annotation-audit.json for missing fields and border warnings; per-question-matches.json for original IDs, overlaps and decisions. [Visual comparison](overlays.html). Extraction and canonical records are unchanged.
