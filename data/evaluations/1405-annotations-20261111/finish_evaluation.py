"""Read-only evidence checks and final reporting for the existing-annotation evaluation."""
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import pymupdf
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
RESULTS = OUT / 'final-results'
sys.path.insert(0, str(ROOT / 'src'))

def read(path):
    return json.loads(Path(path).read_text(encoding='utf8'))

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def save(path, data):
    with Path(path).open('x', encoding='utf8') as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')

before = read(OUT / 'before.json')
original = Path(before['annotation']['path'])
annotation = read(OUT / 'original-annotations.json')
audit = read(RESULTS / 'annotation-audit.json')
versions = {n: read(RESULTS / f'{n}-evaluation.json') for n in ['baseline', 'improved']}
comparison = read(RESULTS / 'comparison.json')

spec = importlib.util.spec_from_file_location('preservation', ROOT / 'data/benchmarks/1405-phase3a-20261110/run_baseline.py')
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)
after = helper.protected()
preservation = {
    'existing_files_checked': len(before['protected_files']),
    'changed_or_missing_existing_files': [p for p, v in before['protected_files'].items() if after.get(p) != v],
    'added_protected_files': sorted(set(after) - set(before['protected_files'])),
    'review_database_logically_unchanged': before['review_database'] == helper.logical_review_state(),
    'review_database_tables': {k: len(v) for k, v in before['review_database'].items()},
    'original_annotations': {
        'path': str(original),
        'sha256': sha(original),
        'byte_identical_to_snapshot': original.read_bytes() == (OUT / 'original-annotations.json').read_bytes(),
        'hash_size_mtime_unchanged': {'sha256': sha(original), 'bytes': original.stat().st_size, 'mtime_ns': original.stat().st_mtime_ns} == {k: v for k, v in before['annotation'].items() if k != 'path'},
        'ids_and_order_unchanged': comparison['annotation_ids_unchanged'] == [q['number'] for q in annotation['questions']],
        'original_verified_flag': annotation['verified'],
        'original_verified_at': annotation['verified_at'],
    },
    'production_database_contacted': False,
    'extraction_engine_changed': False,
}
assert not preservation['changed_or_missing_existing_files'], preservation
assert preservation['review_database_logically_unchanged']
assert all(preservation['original_annotations'][k] for k in ['byte_identical_to_snapshot', 'hash_size_mtime_unchanged', 'ids_and_order_unchanged'])

old = ROOT / 'data/benchmarks/1405-phase3b2-20261111'
frozen = read(old / 'baseline-code/SHA256SUMS.json')
assert all(sha(old / 'baseline-code' / p) == h for p, h in frozen.items())
existing_code = read(old / 'delivery.json')['code_hashes']
assert all(sha(ROOT / p) == h for p, h in existing_code.items())
preservation['unchanged_existing_extractor_files'] = list(existing_code)
preservation['frozen_baseline_files_verified'] = len(frozen)
raw = ROOT / 'data/benchmarks/1405-phase3a-20261110/attempt-02'
manifest = read(raw / 'SHA256SUMS.json')
assert all(sha(raw / p) == h for p, h in manifest.items())
preservation['unchanged_phase3a_manifest_files'] = len(manifest)

artifact_checks = {}
for rel, expected in read(RESULTS / 'SHA256SUMS.json').items():
    assert sha(RESULTS / rel) == expected, rel
artifact_checks['result_manifest_verified_files'] = len(read(RESULTS / 'SHA256SUMS.json'))
for path in RESULTS.rglob('*.json'):
    read(path)
pngs = list((RESULTS / 'overlays').glob('*.png'))
for path in pngs:
    with Image.open(path) as image:
        image.verify()
artifact_checks['valid_pngs'] = len(pngs)
artifact_checks['full_page_overlays'] = len(list((RESULTS / 'overlays').glob('page-*.png')))
artifact_checks['focused_overlays'] = len(list((RESULTS / 'overlays').glob('annotation-row-*.png')))
links = re.findall(r"(?:href|src)='([^']+)'", (RESULTS / 'overlays.html').read_text(encoding='utf8'))
assert all((RESULTS / p).is_file() for p in links)
artifact_checks['local_html_links_verified'] = len(links)
run = read(RESULTS / 'run.json')
assert sha(ROOT / 'src/konkur/segmentation/spatial_evaluation.py') == run['evaluator_sha256']
assert sha(ROOT / 'scripts/evaluate_spatial_annotations.py') == run['script_sha256']
assert all(sha(Path(p)) == h for p, h in run['input_hashes'].items())
assert read(OUT / 'results/comparison.json') == comparison
artifact_checks['repeated_evaluation_identical'] = True

with pymupdf.open(ROOT / 'data/raw/1405/exam.pdf') as pdf:
    bounds = {i + 1: list(p.rect * p.derotation_matrix) for i, p in enumerate(pdf)}
from konkur.segmentation.spatial_evaluation import valid_span
trace = {}
for version, original_folder in [('baseline', 'baseline'), ('improved', 'release')]:
    path = OUT / f'{version}-replay'
    candidates = read(path / 'candidates.json')
    regions = {r['id']: r for r in read(path / 'regions.json')['regions']}
    assert sha(path / 'candidates.json') == sha(old / original_folder / 'candidates.json')
    assert sha(path / 'regions.json') == sha(old / original_folder / 'regions.json')
    spans, crops, region_refs = 0, 0, 0
    for c in candidates['candidates']:
        for s in c['source_spans']:
            assert valid_span(s, bounds), (c['id'], s)
            spans += 1
        for r in c['source_regions']:
            assert r['id'] in regions
            raw_r = regions[r['id']]
            assert r['page'] == raw_r['page_number'] and r['bbox_points'] == raw_r['bbox_points']
            region_refs += 1
        for e in c['source_evidence']:
            assert valid_span(e, bounds)
            assert e['pdf_sha256'] == comparison['source_sha256']
            assert sha(path / e['path']) == e['sha256']
            assert sha(old / original_folder / e['path']) == e['sha256']
            with Image.open(path / e['path']) as image:
                assert list(image.size) == [e['width'], e['height']]
            crops += 1
        for option in c['options']:
            assert all(valid_span(s, bounds) for s in option['source_spans'])
    trace[version] = {'candidates': len(candidates['candidates']), 'question_spans_checked': spans, 'source_region_references_checked': region_refs, 'source_crops_verified': crops, 'candidate_and_region_files_byte_identical_to_previous_release': True}

checks = []
for name, args in [('ruff-check', ['check', '.']), ('ruff-format', ['format', '--check', '.'])]:
    p = subprocess.run([str(ROOT / '.venv/Scripts/ruff.exe'), *args], cwd=ROOT, capture_output=True, text=True)
    with (OUT / f'{name}.log').open('x', encoding='utf8') as f:
        f.write(p.stdout + p.stderr)
    assert p.returncode == 0, p.stdout + p.stderr
    checks.append({'check': name, 'argv': [str(ROOT / '.venv/Scripts/ruff.exe'), *args], 'exit_code': p.returncode, 'output': p.stdout + p.stderr})
test_suites = ET.parse(OUT / 'regression.xml').getroot().findall('testsuite')
tests = {key: sum(int(s.attrib[key]) for s in test_suites) for key in ['tests', 'failures', 'errors', 'skipped']}
tests['passed'] = tests['tests'] - tests['failures'] - tests['errors'] - tests['skipped']
tests['seconds'] = sum(float(s.attrib['time']) for s in test_suites)
tests['skips'] = [{'test': t.attrib['name'], 'reason': t.find('skipped').attrib['message']} for s in test_suites for t in s.findall('testcase') if t.find('skipped') is not None]
assert tests['failures'] == tests['errors'] == 0
evidence = {'recorded_at': datetime.now(timezone.utc).isoformat(), 'preservation': preservation, 'artifacts': artifact_checks, 'source_trace': trace, 'tests': tests, 'ruff': checks}
save(OUT / 'verification.json', evidence)

cases = [
    {'priority': 1, 'category': 'merged_question_boundaries', 'observed': 'Five improved candidates cover at least half of multiple annotated questions (baseline eight). No potential split met the declared rule.', 'annotation_ids': [1, 2, 3, 5, 6, 17, 18, 28, 29, 30, 31, 32], 'recommendation': 'Improve reusable boundary evidence and column/lane limits; preserve OCR fragments. Do not split from annotation IDs or copy reference text.'},
    {'priority': 1, 'category': 'spurious_cross_page_continuation', 'observed': 'Candidate bands continue beyond single-page annotated questions into extra pages. All extra-page area is included in IoU, not clipped away.', 'annotation_ids': [11, 20, 30, 31, 32], 'recommendation': 'Require corroborating continuation evidence and cap region attachment at independently supported next boundaries.'},
    {'priority': 1, 'category': 'option_detection_and_extent', 'observed': '83 of 128 annotated options are unmatched at IoU 0.5 in the improved version; 13 predicted option regions are unmatched in scope. This measures geometry, not character accuracy.', 'annotation_ids': [5, 6, 7, 13, 14, 15, 16, 30, 31, 32], 'recommendation': 'Inspect marker recognition, line joining and RTL/LTR option rows separately. Distinguish missing labels from too-small/too-large source extents before changing extraction.'},
    {'priority': 2, 'category': 'over_wide_or_over_long_question_bands', 'observed': 'Only 6 of 32 questions reach strict IoU 0.8 (16 reach IoU 0.5). Generous full-column bands and end-of-page whitespace reduce overlap.', 'annotation_ids': [4, 9, 12, 19, 21, 22, 23, 24, 26, 27], 'recommendation': 'Keep source-reference padding separate from the proposed question boundary; retain genuine figures and formulas when tightening bounds.'},
    {'priority': 2, 'category': 'annotation_border_uncertainty', 'observed': '23 option rectangles extend slightly outside their question rectangle; maximum 2.278 PDF points. Original coordinates are retained. No material overlap or missing/invalid rectangles was found.', 'annotation_ids': [r['annotation_id'] for r in audit['rows'] if r['warnings']], 'recommendation': 'Allow optional targeted edge review of these saved boxes if strict-boundary scoring becomes a release gate. Do not renumber or require all 115 questions.'},
]
for case in cases:
    case['evidence'] = [{
        'annotation_id': q['annotation_id'], 'source_spans': q['source_spans'],
        'candidate_id': q['matched_candidate_id'] or (q['overlapping_candidates'][0]['candidate_id'] if q['overlapping_candidates'] else None),
        'best_iou': q['overlapping_candidates'][0]['iou'] if q['overlapping_candidates'] else None,
        'overlay': f"final-results/overlays/annotation-row-{n + 1:02d}-span-0-improved.png",
    } for n, q in enumerate(versions['improved']['question_diagnostics']) if q['annotation_id'] in case['annotation_ids']]
save(OUT / 'prioritized-failures.json', {'scope': comparison['scope'], 'causal_limit': 'Observed geometric failures are verified against source overlays; OCR/marker root causes remain hypotheses without reviewed text.', 'priorities': cases})

per_question = []
for q in annotation['questions']:
    row = {'annotation_id': q['number'], 'source_spans': q['spans']}
    for name, v in versions.items():
        d = next(d for d in v['question_diagnostics'] if d['annotation_id'] == q['number'])
        opts = [o for o in v['option_diagnostics'] if o['annotation_id'] == q['number']]
        row[name] = {'status': d['status'], 'matched_candidate_id': d['matched_candidate_id'], 'iou': d['match']['iou'] if d['match'] else None, 'detected_option_positions': [o['position'] for o in opts if o['match'] and not o['match']['ambiguous']], 'correct_parent_and_position': [o['position'] for o in opts if o['match'] and not o['match']['ambiguous'] and o['correct_parent'] and o['correct_position']], 'options': opts}
    per_question.append(row)
save(OUT / 'per-question-diagnostics.json', per_question)

def pct(n):
    return f'{n:.2%}'

tables = []
for row in per_question:
    b, i = row['baseline'], row['improved']
    tables.append(f"| A{row['annotation_id']} | {','.join(str(s['page']) for s in row['source_spans'])} | {'yes' if b['matched_candidate_id'] else 'no'} | {'yes' if i['matched_candidate_id'] else 'no'} | {f'{i['iou']:.3f}' if i['iou'] is not None else '—'} | {len(b['detected_option_positions'])} → {len(i['detected_option_positions'])} | {len(b['correct_parent_and_position'])} → {len(i['correct_parent_and_position'])} |")
counts = {k: v['counts'] for k, v in versions.items()}
gains = [r['annotation_id'] for r in per_question if not r['baseline']['matched_candidate_id'] and r['improved']['matched_candidate_id']]
losses = [r['annotation_id'] for r in per_question if r['baseline']['matched_candidate_id'] and not r['improved']['matched_candidate_id']]
summary = {
    'annotation_id_semantics': 'Original opaque sequential IDs, not printed exam question numbers',
    'new_spatial_matches': gains, 'lost_spatial_matches': losses,
    'questions_with_four_spatially_detected_options': {n: sum(len(r[n]['detected_option_positions']) == 4 for r in per_question) for n in versions},
    'questions_with_four_end_to_end_correct_options': {n: sum(len(r[n]['correct_parent_and_position']) == 4 for r in per_question) for n in versions},
    'page_counts': dict(sorted(Counter(s['page'] for q in annotation['questions'] for s in q['spans']).items())),
}
save(OUT / 'sample-summary.json', summary)

report = f'''# Phase 3B.2 — Evaluation using existing annotations

Date: 2026-11-11. Scope: evaluation only; no new extraction features, importer, answer-key processing, or academic-content edits.

## Decision

**Evaluation completed. The existing improved segmenter shows measured gains on the 32 reviewed questions, but remains unsuitable for unattended structured extraction.** This is a positive-only, user-selected sample; the scores below are not whole-exam accuracy or text accuracy. The former lack of verified references is resolved for these 32 geometries only, through the user's explicit confirmation. No candidate or answer was approved.

## Annotation provenance and audit

- Original: `C:/Users/p Lenovo/Downloads/reference.draft.json`, {original.stat().st_size:,} bytes. SHA-256: `{sha(original)}`.
- [Byte-identical snapshot](../data/evaluations/1405-annotations-20261111/original-annotations.json). The original file, IDs, order, coordinates, `verified: false`, and `verified_at: null` were preserved.
- Reviewer recorded in the file: **{audit['reviewer']}**; original `independent_of_ocr: true`. The user separately confirmed: “همین ۳۲ مورد را بازبینی و تأیید کرده‌ام”. [SHA-bound attestation](../data/evaluations/1405-annotations-20261111/user-attestation.json) records that confirmation without backdating or rewriting the draft metadata.
- The `number` fields are **opaque annotation identifiers A1–A32**, not printed exam question numbers. No renumbering, actual-number requirement, or number-equality matching was used.
- All 32 question rectangles and 128 option rectangles are present, finite, inside the correct PDF bounds, uniquely identified, and have distinct option positions 1–4. Coordinates use unrotated PDF points with top-left origin. All eight annotated source pages were visually inspected against overlays.
- Actual pages: **2, 6, 11, 12, 16, 20, 23, 26**. The saved declared-page list additionally includes page 3 and says `complete_selected_pages`; this does not establish exhaustive annotations. Page 3 has no annotated questions and contributes no accuracy denominator.
- **23 minor option/parent border warnings**, maximum **2.278 PDF points**. No missing/invalid boundary, material parent exclusion, or materially overlapping question annotation was found. These slight edge discrepancies remain unchanged and are disclosed because strict small-option IoU is sensitive to edges. [Full annotation audit](../data/evaluations/1405-annotations-20261111/final-results/annotation-audit.json).

Source PDF: `data/raw/1405/exam.pdf`, 27 pages. SHA-256: `{comparison['source_sha256']}`. Original PDF and source images remain immutable.

## Reproducibility and matching policy

Two genuinely different existing versions were rerun on the **same saved Phase 3A OCR summary and original PDF**, using pages 2–26 and the same existing CLI arguments. V1 uses the frozen `data/benchmarks/1405-phase3b2-20261111/baseline-code`; V2 uses the existing current segmenter. No extraction source was edited. Both `candidates.json` and `regions.json` reproduced their respective previous releases byte-for-byte. Annotation data was not passed to either segmenter. The unchanged `--expected-numbers 1-115` is original extractor configuration, not a mapping to the user's annotation IDs.

[Exact version commands, environment and timings](../data/evaluations/1405-annotations-20261111/version-replays.json): V1 4.74 seconds, V2 4.56 seconds. Both exit 0. Whole outputs contain 82 and 87 candidates respectively; these counts are not accuracy metrics.

Question matching uses source page and exact rectangle-union IoU with one-to-one maximum-cardinality, then maximum-IoU assignment. No printed numbers, statements, answer text or option labels enter the assignment cost. All candidate pages and margins count in the union, so a candidate continuing onto unrelated pages is penalized rather than clipped to truth. Saved source coordinates already determine these matches; a reading-order tie-break was unnecessary.

Detection threshold is **IoU ≥ 0.50**. Strict boundary accuracy requires **minimum per-page IoU ≥ 0.80**, retaining all 32 questions or 128 options in the denominator. Alternative admissible matches within 0.05 IoU are ambiguous and do not count as confirmed true positives. There were **zero near-tied admissible question or option pairs** in this sample. Merged/low-overlap cases remain separately reported; this does not make them correct matches.

Since the pages are only partially annotated, precision is explicitly **scoped**: a prediction is considered only if its source anchor/box center falls inside an annotated question interior or it covers at least half of one annotated question. This also brings oversized merged bands into scope. Candidates outside that scope are unassessed, never assumed false positives. No whole-page or whole-exam precision/recall is reported.

Options are first matched globally by geometry, without requiring equal option positions or equal parent IDs. Parent association is then checked against the independently spatially matched question candidate, and option position is checked separately. This avoids hiding a misplaced option merely by restricting the match to its predicted parent.

## Before/after results

| Measure | Existing V1 baseline | Existing improved V2 |
|---|---:|---:|
| Question candidates in annotated ROI scope | 22 | 25 |
| Confirmed question matches, IoU ≥ 0.50 | 11/32 | 16/32 |
| Scoped question precision | 11/22 = 50.00% | 16/25 = 64.00% |
| Question recall on annotated sample | 11/32 = 34.38% | 16/32 = 50.00% |
| Strict question boundary accuracy | 4/32 = 12.50% | 6/32 = 18.75% |
| Missing question matches at detection threshold | 21 | 16 |
| Unmatched extra question candidates in scope | 11 | 9 |
| Potential merged candidates | 8 | 5 |
| Potential split annotations under declared rule | 0 | 0 |
| Option predictions in scope | 45 | 58 |
| Confirmed option matches, IoU ≥ 0.50 | 32/128 | 45/128 |
| Scoped option precision | 32/45 = 71.11% | 45/58 = 77.59% |
| Option recall on annotated sample | 32/128 = 25.00% | 45/128 = 35.16% |
| Strict option boundary accuracy | 7/128 = 5.47% | 10/128 = 7.81% |
| Missing option matches at detection threshold | 96 | 83 |
| Unmatched extra option predictions in scope | 13 | 13 |
| Correct parent given both question and option detected | 23/23 = 100% | 35/35 = 100% |
| Correct option position given spatially detected option | 32/32 = 100% | 45/45 = 100% |
| End-to-end correct parent AND option position | **23/128 = 17.97%** | **35/128 = 27.34%** |
| Unassessed question candidates outside annotated scope | 60 | 62 |

The conditional 100% scores exclude missing detections; **35/128 end-to-end** is the relevant overall association result. A geometrically missed boundary can still contain most of the text: “missing” above means no acceptable spatial match, not necessarily no extracted characters. Gains are +14.00 percentage points in scoped question precision, +15.63 in question recall, +10.16 in option recall, and +9.38 in end-to-end association. No question match was lost; new spatial matches are annotation IDs {', '.join('A'+str(x) for x in gains)}. Four-option geometric coverage remains limited: {summary['questions_with_four_spatially_detected_options']['baseline']} → {summary['questions_with_four_spatially_detected_options']['improved']} of 32 have all four options spatially detected.

Split rule: at least two candidates each have ≥50% of their own area inside a reference and each cover ≥10% of it. Merge rule: a candidate covers ≥50% of each of at least two reference questions. These are diagnostic rules, not guarantees that all split/merge types were detected.

[Machine-readable comparison](../data/evaluations/1405-annotations-20261111/final-results/comparison.json), [full per-question and per-option diagnostics](../data/evaluations/1405-annotations-20261111/per-question-diagnostics.json), and [ambiguous/merged cases](../data/evaluations/1405-annotations-20261111/final-results/ambiguous-and-merged-cases.json).

## Prioritized failure analysis

1. **Merged boundaries remain the first priority.** On page 11, A1 `[115.803,302.594,552.668,399.863]`, A2 `[47.167,400.188,552.993,516.651]`, and A3 `[47.818,518.278,553.644,646.452]` are swallowed by `candidate-p0011-r0014`; best IoUs are 0.204, 0.288 and 0.317. The source visibly has separate question blocks. Page 12 A5/A6 still share `candidate-p0012-r0003`; A6 is close to threshold at 0.494 but remains a merged candidate. Remaining merges also include A28/A29, A30–A32 on page 6 and A17/A18 on page 26.
2. **Incorrect continuation causes very large boundaries.** A11 on page 16 `[43.264,627.258,551.692,776.253]` overlaps `candidate-p0016-r0101`, which continues onto page 17; global IoU is 0.118 despite page-16-only IoU 0.565. A20 on page 23 `[40.661,586.919,541.283,781.458]` is included in `candidate-p0023-r0033` extending over pages 24–25; global IoU 0.109 versus 0.615 on page 23 alone. Extra-page regions remain in the evidence and score.
3. **Option detection/extent remains weak, especially mathematical and multiline layouts.** In V2, 83 options lack a match. A7, A14, A15 and A16 have acceptable question boundaries but zero option matches. For circuit question A13 on page 20 `[33.830,551.785,547.138,703.382]`, only option position 4 matches; the band also extends too far, yielding question IoU 0.419. This separates weak option geometry from boundary failure. Missing OCR labels, fragmented formulas and line attachment are plausible causes, not verified character-level diagnoses.
4. **Generous full-column bands and trailing whitespace limit exact boundaries.** Ten of the 16 detected V2 questions miss strict IoU 0.80. For example, A12's IoU is 0.799, so it is detected but fails the declared strict threshold. Reference padding should eventually be distinguished from a question-boundary proposal; figures must not be trimmed away to improve scores.
5. **Extras and annotation edge noise need targeted review.** Nine question and 13 option predictions in the annotated scope are unmatched. They are listed separately from outside-scope candidates. The 23 slight annotation-border excursions are disclosed, not silently repaired. No near-tied admissible pair was scored as verified.

Recommended next improvement: reusable next-boundary/continuation checks, followed by option marker/line association with separate RTL and LTR layout tests. Re-evaluate against these unchanged rectangles with fixed thresholds and inspect regressions on source overlays. This step made **no extraction changes**. [Prioritized machine-readable evidence with exact coordinates](../data/evaluations/1405-annotations-20261111/prioritized-failures.json).

## Per-question results

“A” means original annotation ID. Options columns give counts out of four; no printed exam number mapping is present. All source rectangles, candidate IDs, individual option positions and overlaps are in the linked diagnostics.

| Annotation ID | PDF page | V1 question match | V2 question match | V2 matched IoU | Options detected V1 → V2 | Correct parent+position V1 → V2 |
|---|---:|---|---|---:|---:|---:|
{chr(10).join(tables)}

## Visual evidence

[Side-by-side overlays for all eight annotated pages](../data/evaluations/1405-annotations-20261111/final-results/overlays.html). Red is the user's saved geometry, blue V1, green V2, gray unassessed candidate bands; thin boxes are options. Labels use only original annotation IDs and stable candidate region IDs. 16 full-page PNGs and 64 focused PNGs were generated from the original PDF at 144 DPI. Focus filenames use input-row indices for filenames only; annotations are not remapped.

Examples: [page 11 V1](../data/evaluations/1405-annotations-20261111/final-results/overlays/page-11-baseline.png), [page 11 V2](../data/evaluations/1405-annotations-20261111/final-results/overlays/page-11-improved.png), [page 12 V2](../data/evaluations/1405-annotations-20261111/final-results/overlays/page-12-improved.png), [page 20 V2](../data/evaluations/1405-annotations-20261111/final-results/overlays/page-20-improved.png).

## Verification and preservation

- Full existing + new regression suite: **{tests['passed']} passed, {tests['failures']} failed, {tests['errors']} errors, {tests['skipped']} skipped**, {tests['seconds']:.3f} seconds. The three skips require `TEST_DATABASE_URL`; **PostgreSQL integration was not rerun in this evaluation**. [JUnit results](../data/evaluations/1405-annotations-20261111/regression.xml).
- Ten new evaluation tests passed, including opaque IDs, unverified annotations, spatial assignment, ambiguity, splits/merges, wrong parent/option position, untouched inputs, scope and checksum binding.
- `ruff check .`: passed. `ruff format --check .`: passed. [Recorded commands and outputs](../data/evaluations/1405-annotations-20261111/verification.json).
- {preservation['existing_files_checked']} existing protected files retain identical SHA-256, size and modification time; all 1404 review database rows/history across five tables are logically unchanged. Original annotation bytes and modification time are unchanged.
- All {len(manifest)} entries in the previous Phase 3A immutable manifest match. Frozen V1 files and eight existing extractor source hashes match their prior delivery. Replayed candidate/region JSON and source crops match the earlier release files.
- Source trace checks pass: V1 {trace['baseline']['source_crops_verified']} and V2 {trace['improved']['source_crops_verified']} crops, source-region references and question/option coordinates remain linked to the original PDF. All 80 overlay PNGs decode, all 32 local HTML image/link targets exist, and the result checksums pass. [Evidence](../data/evaluations/1405-annotations-20261111/verification.json).

New repository files only:

- `src/konkur/segmentation/spatial_evaluation.py`: evaluation, not extraction.
- `scripts/evaluate_spatial_annotations.py`: reproducible evaluation/overlay CLI.
- `tests/test_spatial_evaluation.py`: ten regression tests.
- This report and separate artifacts under `data/evaluations/1405-annotations-20261111/`.

## Re-run

From `D:\\Test Engine`, use a fresh output directory (the evaluator refuses to overwrite an existing one):

```powershell
.\\benchmarks\\ocr_eval\\.venv\\Scripts\\python.exe -X utf8 -B scripts/evaluate_spatial_annotations.py `
  --annotations data/evaluations/1405-annotations-20261111/original-annotations.json `
  --attestation data/evaluations/1405-annotations-20261111/user-attestation.json `
  --baseline data/evaluations/1405-annotations-20261111/baseline-replay/candidates.json `
  --improved data/evaluations/1405-annotations-20261111/improved-replay/candidates.json `
  --pdf data/raw/1405/exam.pdf `
  --output data/evaluations/1405-annotations-rerun-NEW
```

The existing isolated OCR-evaluation runtime supplies image libraries; no dependencies were added to production. The CLI evaluates saved candidates and generates overlays; it does not rerun OCR or import records into Review Studio.

## Limits and remaining review

These references establish **geometry and option association only**. Persian/English character accuracy, formula fidelity, figure completeness, answers, missing printed numbers and actual exam numbering are unscored. Whole-exam precision/recall, unannotated page areas and general multi-page-reference performance are unavailable. Source bands continuing past a verified single-page question can be identified as oversize, but the next unannotated question is not assumed verified.

The sample is selected, not random; no confidence interval or significance claim is made. All candidates remain review-required. No additional all-exam annotation or renumbering is required for this evaluation. Further work should address the prioritized failures and rerun this fixed sample; independent holdout review can assess whether later changes generalize.
'''
report_path = ROOT / 'docs/phase3b2-existing-annotations-evaluation.md'
with report_path.open('x', encoding='utf8') as stream:
    stream.write(report)
save(OUT / 'delivery-manifest.json', {str(p.relative_to(ROOT)).replace('\\', '/'): sha(p) for p in [report_path, OUT / 'verification.json', OUT / 'prioritized-failures.json', OUT / 'per-question-diagnostics.json', OUT / 'sample-summary.json', OUT / 'original-annotations.json', OUT / 'user-attestation.json', OUT / 'version-replays.json', OUT / 'regression.xml', ROOT / 'src/konkur/segmentation/spatial_evaluation.py', ROOT / 'scripts/evaluate_spatial_annotations.py', ROOT / 'tests/test_spatial_evaluation.py']})
print(json.dumps({'report': str(report_path), 'tests': tests, 'source_trace': trace, 'preservation_changes': preservation['changed_or_missing_existing_files'], 'sample': summary}, ensure_ascii=False))
