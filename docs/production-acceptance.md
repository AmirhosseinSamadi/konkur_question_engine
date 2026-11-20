# Konkur Question Engine integration acceptance

2026-11-19. **The local software workflow passed supervised Draft acceptance. Full
scientific reconstruction, unattended use and live vision qualification remain open.**

The unified Windows application runs from [Launch-Konkur.cmd](../Launch-Konkur.cmd).
The [operator guide](production-studio.md) describes setup, checkpoints, key confirmation
and packaging. The [architecture](production-processing-architecture.md) describes module
responsibilities and failure recovery.

| Acceptance gate | Status | Evidence |
|---|---|---|
| Real PDF registration, upload and deduplicated processing | PASS | Browser upload of the original 1405 exam, question pages 2–26 and embedded key page 27. Upload and idempotence also checked on a different native PDF. |
| Fresh Persian OCR | PASS on one real page | Page 2 rendered and processed by local PP-OCRv5 with no cache. The full browser run reused hash-checked OCR results for the same PDF. |
| Segmentation and immutable import | PASS for draft generation | 106 candidates reached a separate review workspace with PDF coordinates and source crops. |
| Scientific preview and review | PASS in tested scope | Real Q37 piecewise expression and options, source-traced Q55 graph, a shared 1405 Reading group, and lexical, table and circuit examples from the archived 1404 workspace. |
| Key observation and explicit confirmation | PASS on text fixture | Numbered text parsing, conflicting/unreadable observations, confirmation and audit validated with an isolated fixture. |
| Automatic 1405 key extraction | BLOCKED | No reliable text rows on the scanned matrix on page 27. No real answer was attached. |
| Provider budget and failure recovery | PASS with mocks | 429, 500, 503 and timeout handling, reservations, cache, token limit and local continuation. The final per-exam ledger change was followed by the 10-test integration suite. |
| Live vision API and independent scientific accuracy | NOT TESTED | Zero live requests during this mission. The real math preview used the prior saved transcription as an explicitly selected test draft. |
| Review persistence and restart | PASS | Windows launcher restarted the service. Q37 revision 1, corresponding history, unresolved key and one archived package survived. |
| Draft ZIP with existing contract | PASS | Browser download, ZIP integrity, declared validation and exclusions inspected. |
| Existing 1404/1405 data and contract | PASS | Two original review databases compared logically. The snapshots passed SQLite integrity checks and the existing contract has the original checksum. |
| Live PostgreSQL | NOT TESTED | Three PostgreSQL-only checks skipped. The integrated local queue and review use SQLite. |

## Real performance and content inventory

| Reading | Observed value |
|---|---:|
| 1405 from browser upload to ready | 33.750 s |
| Worker elapsed, in the same run | 25.025 s |
| Reload and verify OCR inputs | 0.293 s |
| Segmentation and source crop stage | 14.336 s |
| Peak server working set during browser acceptance | 208.63 MiB |
| Draft export request and UI response | 0.974 s |
| Independent fresh OCR and registration, real page 2 | 41.488 s |
| Fresh page document/OCR stage | 39.518 s |
| Fresh OCR regions / candidates | 96 / 10 |
| Live API requests, this mission | 0 |

The 27-page archived OCR source contains 1,745 normalized regions. The browser selected
25 question pages. Segmentation proposed 106 candidates. Of those, 60 had an observed
number, with 35 distinct values and seven values repeated across candidates. Forty-six
candidates lacked a number. Ninety-three had four distinct nonempty slots. None of those
counts measures academic fidelity. Four shared contexts were detected. One real group
was saved and projected with exactly identical passage strings for each member.

Before review, 24 candidates were structurally eligible and 82 were excluded. The
acceptance script used the saved, unverified Gemini reading for real Q37 to demonstrate
a user-selected draft edit. It retained the original ambiguous circle symbols and
corrected the printed question number in the isolated test workspace. A separate Q55
graph crop was saved with source-page bounds and an asset checksum. Q55 stayed
incomplete because its number and content still needed review.

The accepted Draft ZIP has **25 questions and 81 exclusions**. It has zero approved
questions and zero applied real key answers. The archive is an acceptance artifact for
validating the handoff format. Review its exclusions, text and sources before any real
educational handoff. The fixture registered booklet type A as input metadata.

The earlier independent spatial holdout supplies the measured segmentation evidence.
It found 82.61% question recall and 78.26% correct question-and-slot association on its
23 annotated questions. The current integration does not change that segmenter. See
[holdout results](phase3b5-independent-holdout-evaluation.md). No independent real text
transcription metrics were calculated. Check for absent questions, merged boundaries,
misread numbering, scientific symbols and missing visual information before using the
drafts as educational content.

## Browser and test evidence

- **204 pytest checks passed** and three PostgreSQL-only checks were skipped. **10**
  processing checks passed again after the final budget ledger change. Ruff passed for
  source, tests, scripts and migrations. An existing Starlette test-client deprecation
  warning was reported.
- **Nine Chromium acceptance checks passed**. The test uploaded the real PDF, saved and
  restored a 1405 mathematical draft, cropped the real Q55 graph, confirmed canonical
  passage persistence, displayed the historical examples, and downloaded the ZIP. Tested
  desktop at 1536×1050 and mobile at 390×844. No external browser downloads or page errors.
- The pre-change snapshot contains the full original Python and Studio source, plus two
  consistent SQLite backups. Out of 1,883 prior file checks, 1,876 match exactly and seven
  differences are the intended Review Studio code changes. Prior PDFs, approved records,
  official answers, benchmark evidence, annotations and the receiving contract were preserved.

Outputs are under [the acceptance directory](../data/acceptance/production-integration-20261119).

- [Browser results](../data/acceptance/production-integration-20261119/release-browser/results.json)
- [Windows restart verification](../data/acceptance/production-integration-20261119/release-browser/restart-verification.json)
- [Preservation and ZIP checksum](../data/acceptance/production-integration-20261119/preservation-and-delivery.json)
- [Machine-readable candidate inventory](../data/acceptance/production-integration-20261119/quality-inventory.json)
- [Dashboard screenshot](../data/acceptance/production-integration-20261119/release-browser/dashboard-desktop.png)
- [Q37 desktop](../data/acceptance/production-integration-20261119/release-browser/review-q37-desktop.png)
- [Q37 mobile](../data/acceptance/production-integration-20261119/release-browser/review-q37-mobile.png)
- [Q55 source crop preview](../data/acceptance/production-integration-20261119/release-browser/review-q55-figure.png)
- [1404 Q33 table](../data/acceptance/production-integration-20261119/release-browser/review-table-q33.png)
- [1404 Q80 circuit](../data/acceptance/production-integration-20261119/release-browser/review-circuit-q80.png)
- [1405 acceptance Draft ZIP](../data/acceptance/production-integration-20261119/release-browser/1405-acceptance-draft.zip)

## Reproduce the browser acceptance

From the repository, use an unused workspace directory and the installed browser test
environment. The script takes the Windows server process ID to measure working set.

```powershell
.\Launch-Konkur.cmd --workspace data/my-new-acceptance --ocr-summary data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/summary.json
.cache\review-browser-env\Scripts\python.exe -B -X utf8 scripts/accept_processing_browser.py --server-pid <PID> --output data/my-new-acceptance-evidence
```

Use the application for supervised local preparation and triage. Complete the source
inventory and verify answers, boundaries, formulas and diagrams before producing a full
verified handoff. Automatic processing of the real key matrix and hands-off reliability
remain outside the demonstrated acceptance scope.
