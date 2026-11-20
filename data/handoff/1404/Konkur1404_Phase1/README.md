# Konkur 1404 exchange — phase 1

Python 3.9+; standard library only. No network, database, or bank.html edits.

## Reproduce

Run from this package directory (PowerShell, Windows CMD, macOS or Linux):

```text
python tools/engine.py export --source originals/questions_1404.json --archive originals/konkur1404_COMPLETE.zip --select archive --out reproduced
python tools/engine.py validate reproduced/exchange.import-ready.json --assets reproduced --expected 115
python -m unittest discover -s tools -p test_engine.py -v
```

Use a new output directory for each run. Existing output directories are refused.
`--select` is mandatory: it selects the whole archive or standalone document;
there is no silent record merge or overwrite. Standalone mode preserves missing
options as null in `exchange.all.json`, reports errors and excludes those records
from `exchange.import-ready.json`. It never invents option text.
Exit status: 0 structurally valid; 1 validation failed; 2 input/processing error.
On error an incomplete new output directory may remain; use a new name to retry.

## Deliverables

- `export/exchange.import-ready.json`: exchange array, 115 structurally valid records.
- `export/books/1404/`: runtime image assets; copy `books` beside bank.html.
- `export/exchange.all.json`: complete converted candidate records (same 115 here).
- `export/validation.json`: structural checks, including all record identities, options,
  key states, MathJax delimiter pairing and referenced image existence.
- `export/quality.json`: unresolved editorial concerns and image fallback notices.
- `export/source_comparison.json`: explicit source selection and differing fields.
- `export/provenance.json`: untouched chosen source records including OCR, page,
  flags, structured figures, table data and original image references.
- `export/asset_manifest.json`: deployed image mapping and SHA-256 checksums.
- `export/input_manifest.json`: source hashes and documented exam mapping.
- `export/source_images/`: all question crops and available source pages for review.
- `originals/`: byte-preserved downloaded JSON, original COMPLETE ZIP and DATA_MODEL.md.

The requested `/mnt/data/...` locations do not exist on this Windows host. Inputs
were found in the user's Downloads and in the referenced chat's attachment cache.
COMPLETE is explicitly selected because its metadata documents later visual
transcription of questions 26–115. The standalone file still has null options for
those 90 questions. Differences are retained for review, not merged.

## Contract and importer mapping

Each record has `field`, `level`, `year`, `number`, nullable `chapter`, `text`,
four nonempty string `options`, `answer` (1–4, unique nonempty array, or null),
`key_status`, nullable `explanation`, `note`, `images` (relative path strings);
`code` and `ctx` are optional. `field=ce`, `level=msc` are based on the explicit
computer engineering master's title and exam code 1277, not the cs sample in chat.
All chapters remain null: no unverified course/chapter mapping is assigned.

Friend's converter maps `[field,level,year,number] -> src`, `options -> opts`,
`answer -> ans`, `explanation -> expl`. Keep `text`, `code`, `note`, `ctx`.
`independent` maps to `nokey:true`; conflict retains the official answer and note.
Null answers remain unresolved and must not be converted to a guessed answer.
This package does not modify bank.html or run its importer. Its null-answer
behavior is not verified against a live bank.html implementation.

MathJax uses `\(...\)` and `\[...\]` after JSON parsing; JSON serialization
escapes backslashes normally. Paired source `$...$` and `$$...$$` are converted;
no OCR formula is inferred. Delimiter checks cannot prove LaTeX rendering or
mathematical correctness. Raw less-than signs in math are preserved; the final
bank renderer must sanitize content, as described in the supplied handoff.

## Quality limits

All source answers are cross-checked against the included official-answer-key
JSON (a source artifact, not an independently authenticated official PDF).
Q31 keeps official answer 3 with `key_status=conflict`. Q79 and Q112 retain
their source concerns in quality/provenance reports and notes; do not treat
structural validation as subject-matter approval.

Reading passages 11–25 lack source passage transcriptions. Available full page
scans are included in `ctx`, clearly marked as page images, rather than fabricated
passage text. For essential figures/tables/structured figure context, full question
crops supplement the transcribed text. They may repeat question/option text;
they are not newly isolated figure crops. These fallbacks are reported individually.
All other source question crops are available for review under `export/source_images/`.

The validator is a contract/asset/delimiter checker, not an HTML sanitizer,
LaTeX compiler, OCR verifier or proof checker. Review flagged contents before
publication. Unchanged originals allow a future corrected export without data loss.
