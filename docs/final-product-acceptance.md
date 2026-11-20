# Final product acceptance · 1405 Computer Engineering MSc

**Decision — READY FOR SUPERVISED USE.** A local reviewer can account for the printed questions, correct a draft against the source, keep a key observation unverified, and export a validated Draft ZIP. The English live extraction gate remains open. Mathematical and key verification still require a reviewer. The 31-row acceptance ZIP is a software QA artifact.

The evidence directory is [final-stabilization](../data/acceptance/final-stabilization/). All test jobs, edits, images and ZIPs were isolated from existing workspaces. Booklet type A was checked against cover control 135A. The source PDF SHA-256 is `1c3ef609bcf5c6c7b2a4339f78c6f3af9676ab6c8d01f97b649c8941b8511e6c`.

## Functionality checklist

| Gate | Result | Observed evidence |
|---|---|---|
| Account for printed numbers | PASS | Visually inspected the cover, all 25 question-page number margins and page 27. All 115 printed numbers have a page, approximate anchor and editable review destination. |
| Recover absent / merged questions | PASS | 16 separate source-intake drafts retain the original full-page reference and a local band. Q37 was reconstructed and saved from an empty intake draft. Ambiguous and surplus OCR candidates remain inspectable and excluded from export. |
| Live integrated extraction | PARTIAL | Five authorized generations, four real responses reaching Studio, one HTTP 400. The corrected English path remains untested. |
| Scientific review | PASS for supervised editing | Chromium displayed Persian RTL, English LTR, fractions, piecewise expressions, tables, a circuit, and disagreeing OCR/model readings. Both an unresolved image placeholder and a missing asset file displayed explicit warnings. |
| Scanned key | PASS for manual intake; automatic extraction unavailable | Page 27 produced zero parsed entries. A literal cell was saved with page, source hash, reviewer and revision. It remained unverified after restart. |
| Draft correction, save and restart | PASS | Q69's corrected printed number and editable text survived an application restart. Q55's reviewed formula and separate source figure were persisted with two question revisions. |
| ZIP and local import compatibility | PASS | 31 distinct historical IDs, 124 choices, one decoded PNG, zero schema or contract errors. All 31 entries retained draft status, unresolved keys and nullable explanations. |
| Receiving-platform execution | NOT TESTED | Validation used a separately opened ZIP and the checked-in receiving schema. No receiving-platform services or records were accessed. |
| Preservation | PASS | 1,780 baseline file hashes matched. Every row in both protected original review databases matched the existing online backups, including both review histories. Both SQLite integrity checks returned OK. |
| Unattended final delivery | BLOCKED | An unreviewed draft may contain mathematical substitutions, wrong option text, misplaced visual boxes or an unresolved printed number. Automatic key extraction failed on the supplied scan. |

## Coverage and outstanding editorial work

The cover states 115 questions, numbered 1–115. Matching used page and marker geometry. The original 106 machine candidates contain 99 single-question matches, six merges covering 14 questions, and one unmatched section header on page 6. Two printed numbers have no machine candidate. Q31 is on page 7 and Q46 is on page 10.

Of the 99 single matches, 34 OCR labels agree with print, 22 labels disagree, and 43 are absent. Seven OCR label values recur. Three adjacent crop-edge overlaps retain both references in the trace. All true merged groups are Q37–38, Q64–65, Q87–88, Q94–95, Q104–107 and Q109–110. These figures concern question identity and source location. Statement, option, figure and exact-boundary fidelity require separate review.

The coverage queue contains 122 records including the originals and 16 recovery drafts. Review progress uses 115 printed questions. The final 31-row ZIP leaves **84 printed questions outside the package**. Its exclusion report contains 91 workspace records, including retained non-exportable OCR evidence. Each source-intake draft starts with empty text and zero options. Correct the printed number on singly matched OCR drafts before exporting. [Page-by-page findings](../data/acceptance/final-stabilization/coverage.md) · [Every candidate, marker and crop hash](../data/acceptance/final-stabilization/source-coverage.json)

## Actual Free Tier runs

The operator explicitly confirmed current project/model Free Tier quota and authorized five images with a 24,000-token total limit. All generations used `gemini-3.5-flash-lite`, one per selected crop, with zero retries or fallbacks. There were also two model metadata checks and five token-count requests. The shared ledger reserved 17,092 tokens. The four successes reported 5,897 total tokens. The failed generation provided no actual usage or billing amount.

| Source | Generation | Input / output tokens | Duration | Comparison with the printed source |
|---|---|---:|---:|---|
| Q3 · English | HTTP 400 | Unavailable | 3.22 s | Metadata and token counting succeeded. The provider returned a request error. No usable reading was produced for English. |
| Q28 · mathematics | HTTP 200 | 1,225 / 341 | 9.39 s | Four choices returned. Printed numerals, including ۸ and ۲, became symbols such as λ and γ. Rendering succeeds for several scientifically wrong expressions. |
| Q55 · Fourier diagram | HTTP 200 | 1,210 / 261 | 7.42 s | The model inserted magnitude bars around the squared transform. The proposed figure box missed substantial graph content. QA restored the source expression and cropped the actual graph, including its axes and labels. |
| Q69 · Persian prose | HTTP 200 | 1,222 / 190 | 7.25 s | Four named choices were available. The reading included the printed question label inside the statement. QA separated the label from the prose and corrected the number in the editable draft. |
| Q112 · functional dependencies | HTTP 200 | 1,210 / 238 | 7.52 s | The four dependencies arrived as aligned TeX. Some option wording was reformulated, including the typography of “3NF”. The result remains unapproved. |

After the 400, the adapter switched to the stable endpoint used by the earlier successful benchmark and sent a compact inline schema. Full Pydantic validation remains local. The provider-specific cause of the first failure cannot be isolated because both request changes preceded the four subsequent successes. The English image was excluded from those generations. Response reuse in later checks used the actual four model envelopes, with matching crop checksums and no new live generation. [Original failure and local recovery](../data/acceptance/final-stabilization/live-result.json) · [Real runs and Studio delivery](../data/acceptance/final-stabilization/remaining-live-result.json) · [Model readings in Chromium](../data/acceptance/final-stabilization/browser/live-ui-results.json)

The qualitative observations identify visible discrepancies. No independently verified transcription set was available for a scientific accuracy estimate. Shapes in a model response are proposals. In particular, a figure description or box cannot replace the source graph. [Printed Q55 graph in the exported PNG](../data/acceptance/final-stabilization/import-compatibility/images/1405/draft-3a10a9cc0b184e7711e2a75f4569f315b0566a56106e72bef77f686493c3c805-f0ac72afd3bf815ebbec.png)

## Official key and safeguards

The supplied key page carries a distributor watermark. Checking its origin against the issuing authority remains an editorial task. The scan includes numeric choices, a conditional positive-effect entry at Q33, withdrawn items and a multiple-choice entry. The numeric array in the import contract cannot communicate every printed scoring condition.

The normal Studio lets the reviewer open a selected key page and record its literal cell without confirming it. Q37's “۴” was saved in a separate acceptance workspace as an observation only. The QA run established no official mappings. Scanned-cell confirmation requires the printed number, source page, matching literal and slots, reviewer, notes and explicit official provenance. Withdrawal has a distinct control. A later contradictory observation suppresses the previous confirmed answer until reviewed again. A traced synthetic key tested successful confirmation and conflict handling; no synthetic answer was applied to the real exam. [Key page](../data/acceptance/final-stabilization/browser/key-source-page.png) · [Persisted observation](../data/acceptance/final-stabilization/browser/restarted-scanned-key-review.png)

## Reproduction and release evidence

Start the normal launcher from the repository with `.\Launch-Konkur.cmd`. Open `http://127.0.0.1:8877`. Select source pages `2-26` and embedded key page `27`. For cached local processing, pass `--ocr-summary data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/summary.json`. The CLI also accepts repeatable `--vision-image-sha256` selectors. Authorization and token budgets are separate from crop selection.

To reopen the exact supervised draft evidence, launch with `--workspace data/acceptance/final-stabilization/live` and open the exam workspace `/exams/c2e8ad5ce2367a5c58b26e9255b81603/`. The original historical workspaces retain their prior data. [Operator instructions](production-studio.md)

The deliverable ZIP contains one source graph, a stable content path, the matching placeholder and package provenance. A second reader reopened it, checked CRC, validated each row against the checked-in JSON Schema, enforced distinct IDs, decoded the PNG, and reran the current contract validator against the extracted files. Additional checks verified unresolved keys, nullable explanations and the publication policy. The data retain 31 contract warnings. ZIP SHA-256 `3d130387068131e7b489cf4134c498c32a761f0eb9a971e7b487ed6a9794c6ea`. [Draft ZIP](../data/acceptance/final-stabilization/1405-supervised-acceptance-draft.zip) · [Independent package checks](../data/acceptance/final-stabilization/import-compatibility/results.json) · [Draft and crop history](../data/acceptance/final-stabilization/figure-and-restart.json) · [Protected-data checks](../data/acceptance/final-stabilization/preservation.json)

**Browser evidence.** [Coverage queue](../data/acceptance/final-stabilization/browser/coverage-queue.png) · [Q37 desktop](../data/acceptance/final-stabilization/browser/review-q37-desktop.png) · [Q37 mobile](../data/acceptance/final-stabilization/browser/review-q37-mobile.png) · [Corrected Q55 with graph](../data/acceptance/final-stabilization/browser/corrected-q55-with-source-graph.png) · [Q28 alternative reading](../data/acceptance/final-stabilization/browser/live-q28.png) · [English](../data/acceptance/final-stabilization/browser/review-english-q11.png) · [Table](../data/acceptance/final-stabilization/browser/review-table-q33.png) · [Circuit](../data/acceptance/final-stabilization/browser/review-circuit-q80.png). The English/table/circuit rendering regressions used the preserved 1404 viewer. Q37's piecewise draft used the explicitly labelled archived reading with its unresolved circles. All QA edits were made in separate workspaces; scientific approval remains with the human reviewer.

## Performance and regression results

| Isolated run | End-to-end wall time | Document / OCR stage | Segmentation | Vision |
|---|---:|---:|---:|---|
| Fresh database, fresh OCR on all 25 question pages | 612.44 s from upload to ready | 577.45 s | 21.62 s | Four real readings served from their exact-image cache. Outbound connections blocked. |
| Fresh browser workspace, archived OCR, local-only processing | 37.91 s from upload to visible ready state | 0.33 s | 17.70 s | Disabled |
| Archived OCR and four cached real readings, new job in the isolated live workspace | 24.66 s worker time | 0.27 s | 13.37 s | Four exact cache hits; network disabled |
| Four live generations after the transport change, archived OCR | 66.70 s from upload through processing | 0.43 s | 16.95 s | 31.58 s total generation-call time; reported separately above |

The cold input produced 1,451 OCR regions on pages 2–26. The archived source summary contains 1,745 regions across all 27 pages; the same 25 pages were selected for segmentation. Both paths produced the same printed-question mapping. The cold workspace had no prior jobs, reviews or page checkpoints. The four successful response envelopes were the only seeded cache. The browser run sampled 230.3 MiB peak server working set and timed its draft export at 0.95 s. These are individual workstation runs, with different timing boundaries and optional stages. [Cold run](../data/acceptance/final-stabilization/release-cold-result.json) · [Cached browser run](../data/acceptance/final-stabilization/browser/results.json) · [Exact-image replay](../data/acceptance/final-stabilization/cached-live-release.json)

The full Python suite finished with **209 passed, 3 skipped, zero failures** and one Starlette deprecation warning. The skipped tests require a disposable PostgreSQL database. No PostgreSQL integration result is claimed for this run. Ruff passed across source, tests, scripts and migrations. The changed browser scripts passed JavaScript syntax checks.

Real Chromium checks covered the local flow at 1536×1050 and 390×844, the four stored live readings, question-number correction, PDF upload and source-image cropping, key observation persistence, explicit missing-image errors and two application restarts across isolated workspaces. Real Q55 and Q69 were checked in a reopened live-result workspace, and Q37's saved draft and observation survived reopening the cached workspace. The complete-release request for the incomplete exam was rejected. [Regression results](../data/acceptance/final-stabilization/release-tests.xml) · [Reload, source intake and complete-export refusal](../data/acceptance/final-stabilization/restart-and-coverage.json)
