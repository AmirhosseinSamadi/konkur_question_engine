"""Konkur exchange v1. Python 3.9+, standard library only; never executes source HTML."""
import argparse
import hashlib
import html
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path, PurePosixPath


def load(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))


def save(p, value):
    Path(p).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_path(root, name):
    p = PurePosixPath(name)
    if p.is_absolute() or '..' in p.parts or '\\' in name or ':' in name:
        raise ValueError('Unsafe relative path: ' + name)
    target = (root / name).resolve()
    target.relative_to(root.resolve())
    return target


def mathjax(s):
    # Only paired, unescaped source dollar delimiters; never guess OCR equations.
    s = re.sub(r'(?<!\\)\$\$(.+?)(?<!\\)\$\$', lambda m: '\\[' + m[1] + '\\]', s, flags=re.S)
    return re.sub(r'(?<![\\$])\$(?!\$)(.+?)(?<!\\)\$', lambda m: '\\(' + m[1] + '\\)', s, flags=re.S)


def validate(records, root, expected=115):
    errors, warnings, seen = [], [], set()
    def err(i, msg): errors.append({'record': i, 'message': msg})
    if not isinstance(records, list):
        return {'count': 0, 'errors': [{'message': 'Expected an array'}], 'warnings': []}
    if len(records) != expected: err(None, 'Expected %s records; got %s' % (expected, len(records)))
    for i, q in enumerate(records):
        if not isinstance(q, dict): err(i, 'Expected object'); continue
        for k in ('field', 'level', 'year', 'number', 'chapter', 'text', 'options', 'answer', 'key_status', 'images'):
            if k not in q: err(i, 'Missing ' + k)
        if q.get('field') not in ('cs', 'ce', 'it'): err(i, 'Invalid field')
        if q.get('level') not in ('msc', 'phd'): err(i, 'Invalid level')
        for k in ('year', 'number'):
            if type(q.get(k)) is not int or q[k] < 1: err(i, 'Invalid ' + k)
        if type(q.get('year')) is int and not 1000 <= q['year'] <= 9999: err(i, 'Year must have four digits')
        identity = tuple(str(q.get(k)) for k in ('field', 'level', 'year', 'number'))
        if identity in seen: err(i, 'Duplicate identity: ' + '-'.join(identity))
        seen.add(identity)
        if q.get('chapter') is not None and (not isinstance(q['chapter'], str) or not re.fullmatch(r'[a-z0-9_-]+/c\d+', q['chapter'])): err(i, 'Invalid chapter')
        if not isinstance(q.get('text'), str) or not q['text'].strip(): err(i, 'Empty text')
        opts = q.get('options')
        if not isinstance(opts, list) or len(opts) != 4 or any(not isinstance(x, str) or not x.strip() for x in opts): err(i, 'Need four nonempty option strings')
        a = q.get('answer'); status = q.get('key_status')
        vals = a if isinstance(a, list) else [a]
        if a is not None and (not vals or any(type(x) is not int or x not in range(1, 5) for x in vals) or len(set(map(str, vals))) != len(vals)): err(i, 'Invalid answer')
        if status not in ('official', 'independent', 'conflict', 'unresolved'): err(i, 'Invalid key_status')
        if (a is None) != (status == 'unresolved'): err(i, 'Null answer requires unresolved and vice versa')
        if status in ('independent', 'conflict') and not q.get('note'): err(i, 'Key provenance/conflict needs note')
        images = q.get('images', [])
        if not isinstance(images, list) or any(not isinstance(x, str) for x in images): err(i, 'images must be path strings'); images = []
        refs = []
        for k in ('text', 'code', 'explanation', 'note', 'ctx'):
            s = q.get(k)
            if s is None: continue
            if not isinstance(s, str): err(i, k + ' must be a string or null'); continue
            if k == 'code': continue
            refs += re.findall(r'<img\b[^>]*\bsrc=[\"\']([^\"\']+)', s, re.I)
            stack = []
            for token in re.findall(r'\\[()\[\]]', s):
                if token in ('\\(', '\\['): stack.append(token)
                elif not stack or stack.pop() != {'\\)': '\\(', '\\]': '\\['}[token]: err(i, 'Unbalanced MathJax in ' + k)
            if stack: err(i, 'Unclosed MathJax in ' + k)
            if re.search(r'(?<!\\)\$', s): warnings.append({'record': i, 'message': 'Unconverted dollar delimiter in ' + k})
            if '\ufffd' in s: warnings.append({'record': i, 'message': 'Replacement character in ' + k})
        for ref in set(refs + images):
            if not ref.startswith('books/%s/' % q.get('year')): err(i, 'Image outside year directory: ' + ref); continue
            try:
                if not safe_path(root, ref).is_file(): err(i, 'Missing image: ' + ref)
            except ValueError as exc: err(i, str(exc))
        if set(refs) - set(images): err(i, 'HTML image absent from images manifest')
    return {'count': len(records), 'errors': errors, 'warnings': warnings, 'valid': not errors}


def export(args):
    out = Path(args.out)
    if out.exists(): raise ValueError('Output already exists; choose a new directory')
    source = load(args.source)
    with zipfile.ZipFile(args.archive) as z:
        names = z.namelist()
        matches = [n for n in names if n.endswith('/questions_1404.json')]
        if len(matches) != 1: raise ValueError('Archive must have exactly one questions_1404.json')
        member = matches[0]; prefix = member.rsplit('/', 1)[0] + '/'
        packed = json.loads(z.read(member))
        # Explicit whole-document choice; no per-record merging.
        chosen = packed if args.select == 'archive' else source
        numbers = [q['question_number'] for q in chosen['questions']]
        if len(set(numbers)) != len(numbers): raise ValueError('Duplicate source question numbers')
        if sorted(numbers) != list(range(1, 116)): raise ValueError('Expected exact question numbers 1..115')
        key = json.loads(z.read(prefix + 'official_answer_key.json'))
        if key['year'] != 1404 or key['booklet'] != chosen['metadata']['booklet']: raise ValueError('Answer key exam mismatch')
        if chosen['metadata']['exam_code'] != 1277 or chosen['metadata']['exam'] != 'کارشناسی ارشد مهندسی کامپیوتر': raise ValueError('Unrecognized exam; provide a reviewed adapter')
        out.mkdir(parents=True)
        # Keep review assets separate; never extract ZIP paths blindly.
        for name in names:
            if name.startswith(prefix + 'questions/') or name.startswith(prefix + 'pages/'):
                if name.endswith('/'): continue
                target = safe_path(out, 'source_images/' + name[len(prefix):])
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(name))
        issues, asset_map, rows, provenance = [], {}, [], []
        def issue(n, kind, detail): issues.append({'number': n, 'kind': kind, 'detail': detail})
        def asset(ref, n):
            safe_path(out, ref)
            if ref in asset_map: return asset_map[ref]
            dest = 'books/1404/' + ('q%03d-source.png' % n if ref.startswith('questions/') else Path(ref).name)
            if dest in asset_map.values(): raise ValueError('Asset destination collision')
            target = safe_path(out, dest)
            if prefix + ref not in names: issue(n, 'missing_image', ref); return dest
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(prefix + ref)); asset_map[ref] = dest
            return dest
        for q in chosen['questions']:
            n = q['question_number']; note = [q.get('notes', '')]
            official = key['answers'].get(str(n)); answer = official
            status = 'official' if official is not None else 'unresolved'
            if q.get('answer') is not None and official != q['answer']:
                status = 'conflict' if official is not None else 'unresolved'
                note.append('Source answer %r differs from official %r; official retained.' % (q['answer'], official))
                issue(n, 'answer_conflict', note[-1])
            flags = q.get('content_flags', [])
            if any('discrepancy' in str(f) for f in flags): status = 'conflict' if answer is not None else 'unresolved'
            if flags or q.get('content_validation_status') or q.get('needs_visual_review') or n in chosen['metadata'].get('batch_5', {}).get('critical_second_check', []):
                detail = {'flags': flags, 'validation': q.get('content_validation_status'), 'visual_review': q.get('needs_visual_review'), 'source_note': q.get('notes')}
                issue(n, 'content_review', detail); note.append('REVIEW: ' + json.dumps(detail, ensure_ascii=False))
            text = mathjax(q['question_text']); images = []; ctx = []
            if q.get('figure_required') or q.get('figure') or q.get('table') or q.get('figure_data'):
                ref = asset(q['question_image'], n); images.append(ref)
                text += '\n<img src="%s" alt="تصویر مرجع سؤال %s؛ شامل شکل یا جدول">' % (ref, n)
                issue(n, 'source_crop_used', 'Full source crop retained for essential figure/table context; no inferred crop boundaries.')
            for passage in chosen.get('passages', []):
                if n not in passage['linked_questions']: continue
                if passage.get('text'): ctx.append(mathjax(passage['text']))
                else:
                    issue(n, 'passage_scan_fallback', passage['id'])
                    for part in passage.get('source_parts', []):
                        ref = asset(part['page_image'], n); images.append(ref)
                        ctx.append('<img src="%s" alt="صفحهٔ %s متن مشترک؛ تصویر کامل صفحه">' % (ref, part['page']))
            options = q['options']
            if isinstance(options, dict): options = [options.get(str(i)) for i in range(1, 5)]
            if not isinstance(options, list) or len(options) != 4 or any(not isinstance(o, str) for o in options):
                issue(n, 'missing_options', 'No guessed values; record excluded from import-ready subset')
                options = options if isinstance(options, list) else []
            row = dict(field='ce', level='msc', year=q['year'], number=n, chapter=None, text=text,
                       options=[mathjax(o) if isinstance(o, str) else o for o in options], answer=answer,
                       key_status=status, explanation=None, note='\n'.join(x for x in note if x),
                       images=sorted(set(images)))
            if ctx: row['ctx'] = '\n'.join(ctx)
            if q.get('code'): row['code'] = q['code']
            rows.append(row)
            provenance.append({'number': n, 'source_record': q, 'source_image': q.get('question_image')})
        baseline = {q['question_number']: q for q in source['questions']}
        differences = [{'number': q['question_number'], 'changed_fields': sorted(k for k in set(q) | set(baseline.get(q['question_number'], {})) if q.get(k) != baseline.get(q['question_number'], {}).get(k))} for q in packed['questions'] if q != baseline.get(q['question_number'])]
        save(out/'source_comparison.json', {'selection': args.select, 'policy': 'Explicit whole-document selection; originals preserved; no merging.', 'record_differences': differences, 'metadata_different': source['metadata'] != packed['metadata']})
        save(out/'exchange.all.json', rows)
        report = validate(rows, out)
        bad = {e['record'] for e in report['errors']}
        ready = [q for i, q in enumerate(rows) if i not in bad] if None not in bad else []
        save(out/'exchange.import-ready.json', ready)
        save(out/'validation.json', report)
        save(out/'quality.json', {'issues': issues, 'warning': 'Structural validity does not certify transcription or mathematical correctness. Passage page scans and full question crops need editorial review.'})
        save(out/'provenance.json', provenance)
        save(out/'asset_manifest.json', [{'source': s, 'destination': t, 'sha256': digest((out/t).read_bytes())} for s,t in sorted(asset_map.items())])
        save(out/'input_manifest.json', {'selection': args.select, 'field_mapping': 'exam_code 1277, explicit computer engineering title -> ce; کارشناسی ارشد -> msc', 'inputs': {Path(p).name: digest(Path(p).read_bytes()) for p in (args.source, args.archive)}, 'archive_member': member})
        print(json.dumps({'records': len(rows), 'import_ready': len(ready), 'errors': len(report['errors']), 'quality_issues': len(issues)}))
        return 0 if report['valid'] else 1


def main():
    p = argparse.ArgumentParser(description=__doc__); sub = p.add_subparsers(dest='command', required=True)
    e = sub.add_parser('export'); e.add_argument('--source', required=True); e.add_argument('--archive', required=True); e.add_argument('--select', choices=['archive', 'standalone'], required=True); e.add_argument('--out', required=True)
    v = sub.add_parser('validate'); v.add_argument('json'); v.add_argument('--assets', required=True); v.add_argument('--expected', type=int, default=115)
    a = p.parse_args()
    if a.command == 'export': return export(a)
    r = validate(load(a.json), Path(a.assets), a.expected); print(json.dumps(r, ensure_ascii=False, indent=2)); return int(bool(r['errors']))


if __name__ == '__main__':
    try: sys.exit(main())
    except (ValueError, KeyError, OSError, zipfile.BadZipFile) as exc:
        print('ERROR: ' + str(exc), file=sys.stderr); sys.exit(2)
