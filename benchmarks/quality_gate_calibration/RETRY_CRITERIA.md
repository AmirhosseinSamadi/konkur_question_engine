# Selective retry recommendations — provisional, not calibrated

No requests, retry executor, queue or automatic correction is included. These are triage
recommendations pending verified human labels, not measured rule effectiveness.

| Warning category | Default action | One targeted retry eligibility |
|---|---|---|
| Internal/cross-output content contradiction | Human source review; retain every reading | Only after a reviewer confirms a localized substantive extraction failure |
| Missing/empty options or statement | Inspect source and raw OCR/field mapping first | Only genuinely unrecoverable transcription of a readable existing region; not an adapter/mapping omission |
| Unmapped OCR content | Offline mapping/association review | No request for mapping alone |
| Repetitive math | Human source review of the affected expression | Only independently confirmed loss/corruption of content, with an adequate source crop |
| Decoded JSON controls | Inspect saved raw/structured payload and parser offline | Not for serialization alone; only confirmed missing readable content that cannot be recovered faithfully offline |
| Source-box/order or option association disagreement | Review geometry/source order offline | Never on this rule alone; a new transcription does not establish ordering |
| Peer visual coverage or missing asset file | Recover/inspect original figure asset offline | Never to replace a genuine figure with descriptive text |
| Outside-profile commands, delimiter/brace/root syntax, marker inside math | Informational formatting/profile review; retain original | No request for ordinary formatting or renderer configuration |
| Table structure | Compare cells/row/column order against source | No request for shape alone; only a separately confirmed localized content failure |

Some categories can indicate both formatting and substantive corruption. A human label
and evidence decide eligibility, not severity or model confidence alone. All scientific
conflicts and confirmed/uncertain substantive warnings remain for human review. A warning
may be informational after source review; this document does not change existing gate
severities, record statuses or any production behavior.

## Prerequisites for any future explicitly authorized run

- Maximum **one targeted request globally**, also at most one per question/region.
- Explicit request budget **1**; input **2000 tokens**, output maximum **2048**, combined **4048**.
  Require a trustworthy offline input-token upper bound; otherwise do not send. No token-count API.
- Current project/model Free Tier and positive quota confirmed; no billing enablement.
- A reviewer has selected an adequate original source crop, recorded its checksum,
  PDF/page/coordinates and confirmed it does not cut notation. Bad model boxes are not crop authority.
- Try offline recovery first. No call for formatting-only differences, consensus checking,
  validating a prior response or an already cached identical input/model/prompt.
- One attempt; application, SDK and transport retries disabled; no fallback.
- Stop on authentication, quota, billing, access or service errors.
- Preserve old and new readings without substitutions. Require human review even if a retry agrees.

Only after verified sample labels exist can categories be ranked empirically by reviewed
warning precision, confirmed critical-error yield and retry relevance. Correlated/duplicated
warnings and repeat engine outputs must not count as independent scientific errors.
