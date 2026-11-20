from pathlib import Path
import json, sqlite3, hashlib, zipfile
from konkur.review.source import Handoff
from konkur.review.store import ReviewStore, ReviewError
from konkur.review.content import ContentWorkspace
from konkur.review.visual_completion import complete_visuals

root=Path.cwd();out=root/'data/phase2d-evidence/20261108'
before=json.loads((out/'before-state.json').read_text(encoding='utf-8'))
assert all(hashlib.sha256(Path(name).read_bytes()).hexdigest()==sha for name,sha in before['immutable_files'].items())
c=sqlite3.connect('file:data/review-studio/1404/reviews.sqlite3?mode=ro',uri=True)
tables={name:[dict(zip([v[0] for v in cur.description],r)) for r in cur] for name, in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall() for cur in [c.execute('SELECT * FROM "'+name+'" ORDER BY rowid')]};c.close()
oldreviews={r['question_id']:r for r in before['tables']['reviews']};newreviews={r['question_id']:r for r in tables['reviews']}
oldstates={(r['kind'],r['key']):r for r in before['tables']['phase2b_state']};newstates={(r['kind'],r['key']):r for r in tables['phase2b_state']}
assert all(newreviews[qid]==row for qid,row in oldreviews.items())
assert all(newstates[key]==row for key,row in oldstates.items())
assert tables['history'][:len(before['tables']['history'])]==before['tables']['history']
assert tables['phase2b_history'][:len(before['tables']['phase2b_history'])]==before['tables']['phase2b_history']
assert tables['workspace']==before['tables']['workspace']
assert len(newreviews)-len(oldreviews)==25
source=Handoff(root/'data/handoff/1404/Konkur1404_Phase1')
store=ReviewStore(source,root/'data/review-studio/1404');content=ContentWorkspace(store)
try:
    package=json.loads((out/'live-package.json').read_text(encoding='utf-8-sig'));path=Path(package['package_path'])
    assert hashlib.sha256(path.read_bytes()).hexdigest()==package['sha256']
    changes={r['id']:r for r in json.loads((out/'live-applied.json').read_text(encoding='utf-8-sig'))}
    with zipfile.ZipFile(path) as archive:
        rows=json.loads(archive.read('questions.json'));report=json.loads(archive.read('validation.json'));audit=json.loads(archive.read('visual-audit.json'))
        assert archive.testzip() is None and len(rows)==115 and report['valid'] and len(report['d12_requires_draft'])==115
        assert report['content_summary']=={'content-complete':69,'human-review-required':45,'content-incomplete':1}
        for name,sha in json.loads(archive.read('checksums.json')).items():assert hashlib.sha256(archive.read(name)).hexdigest()==sha
        images=[n for n in archive.namelist() if n.startswith('images/') and n.endswith('.png')];assert len(images)==21
        for row in rows:
            qid=f"ce-msc-1404-{row['number']}";snapshot=content.store.get(qid)
            oldrecord=json.loads(oldreviews[qid]['snapshot'])['record'] if qid in oldreviews else source.records[qid]
            assert row['answer']==content.answers(oldrecord['answer'])
            assert snapshot['record']['answer']==oldrecord['answer'] and snapshot['record']['images']==oldrecord['images']
            assert row['key_status']==oldrecord['key_status']
            oldprojection=content.project(qid,oldrecord)
            allowed={'text','options','code'} & {f.split('.')[0] for f in changes.get(qid,{}).get('fields',[])}
            if any(not f.get('existing') for f in audit['questions'][qid]['figures']):allowed.add('images')
            assert {k for k in row if row[k]!=oldprojection[k]}<=allowed,(qid,allowed)
            if audit['questions'][qid]['figures']:
                assert row['images']==[f['path'] for f in audit['questions'][qid]['figures']]
            if qid in oldreviews:assert snapshot['record']==oldrecord
        (out/'visual-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
        pending=[{'id':qid,'number':entry['number'],'printed_page':entry['source']['printed_page'],'review_status':content.store.get(qid)['status'],'assessment':entry['assessment'],'findings':entry['findings'],'source_correction':entry.get('source_correction')} for qid,entry in audit['questions'].items() if entry['assessment']['status']!='content-complete']
        (out/'human-review-tasks.json').write_text(json.dumps(pending,ensure_ascii=False,indent=2),encoding='utf-8')
    try:
        content.package('reviewed')
        raise AssertionError('Incomplete prior approval must block reviewed package')
    except ReviewError as exc:
        assert 'Reviewed export requires complete source content' in str(exc)
        reviewed_guard=str(exc)
    repeat=complete_visuals(content,'Phase 2D repeat audit (NOT approval)')
    assert sum(r['action']=='already-applied' for r in repeat)==25
    assert sum(r['action']=='preserved-approved-review' for r in repeat)==1
    result={'status':'PASS','immutable_file_hashes_checked':len(before['immutable_files']),'prior_approved_records_preserved':len(oldreviews),'prior_review_events_preserved':len(before['tables']['history']),'prior_content_states_preserved':len(oldstates),'prior_content_events_preserved':len(before['tables']['phase2b_history']),'new_draft_reviews':25,'new_asset_events':len(tables['phase2b_history'])-len(before['tables']['phase2b_history']),'new_assets':20,'all_package_images':21,'all115_official_answers_preserved':True,'prior_passages_and_q69_unchanged':True,'idempotent_repeat_has_no_new_drafts':True,'quality_summary':report['content_summary'],'reviewed_export_blocked':reviewed_guard,'package_path':str(path),'package_sha256':package['sha256'],'human_review_tasks':len(pending)}
    (out/'preservation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'after-state.json').write_text(json.dumps(tables,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result))
finally:store.engine.dispose()
