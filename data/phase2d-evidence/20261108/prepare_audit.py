"""Record this assistant's visual inspection; not independently verified truth."""
from pathlib import Path
import hashlib
import json
import re
import pymupdf

root = Path.cwd()
out = root / 'data/phase2d-evidence/20261108'
base = root / 'data/handoff/1404/Konkur1404_Phase1/export'
rows = json.loads((base / 'exchange.all.json').read_text(encoding='utf-8'))
provenance = json.loads((base / 'provenance.json').read_text(encoding='utf-8'))
crops = json.loads((out / 'crop-plan-final.json').read_text(encoding='utf-8'))
figure = next(r for r in crops if r['number'] == 93 and 'pages/' in r['source'])
figure['rect'] = [172, 1498, 490, 542]
p = pymupdf.Pixmap(base / figure['source'])
x,y,w,h = figure['rect']
clip = pymupdf.IRect(x,y,x+w,y+h)
q = pymupdf.Pixmap(p.colorspace,clip,p.alpha)
q.copy(p,clip)
q.set_origin(0,0)
figure.update(asset_sha256=hashlib.sha256(q.tobytes('png')).hexdigest(),width=w,height=h)
figure['path'] = '1404/ce-msc-1404-93-' + figure['asset_sha256'][:20] + '.png'
q.save(out / 'q093-figure-0-final.png')

def math(value): return r'\(' + str(value) + r'\)'
def table(rows): return '<table>' + ''.join('<tr>' + ''.join('<td>' + cell + '</td>' for cell in row) + '</tr>' for row in rows) + '</table>'

tables = {
33: [('text', [
['نقاط کمتر از چارک اول','چارک اول','میانه','چارک سوم','نقاط بزرگ‌تر از چارک سوم'],
[math('7,9,10'),math('15.5'),math('20'),math('21.5'),math('28,30,31')]])],
34: [('text', [['برند','A','B','C'],['احتمال',math('0.15'),math('0.65'),math('0.2')]])],
74: [('text', [['h2','h1','گره'],['5','5','S'],['6','3','A'],['3','3','B'],['3','1','C'],['6','1','D'],['0','0','G']])],
78: [('text', [['حالت فعلی', 'حالت بعدی '+math('x=0'),'حالت بعدی '+math('x=1'),'خروجی '+math('x=0'),'خروجی '+math('x=1')],
['a','f','b','0','0'],['b','d','c','0','0'],['c','f','e','0','0'],['d','g','a','1','0'],['e','d','c','0','0'],['f','f','b','1','1'],['g','g','h','0','1'],['h','g','a','1','0']])],
85: [],
113: [('text', [['A','B','C'],[math('a_1'),math('b_1'),math('c_1')],[math('a_1'),math('b_1'),math('c_2')],[math('a_2'),math('b_1'),math('c_1')]])],
}
for option,values in enumerate([
['A-1','A','A-B-1','A-B'],['A-1','A','A-B-1','A-B+1'],['A','A-1','A-B-1','A-B'],['A','A+1','A-B','A-B+1']]):
    data=[[math('S_1'),math('S_0'),math('C_{in}'),'F']]
    data += [[str(s1),str(s0),str(cin),math(value)] for (s1,s0,cin),value in zip([(1,0,0),(1,0,1),(1,1,0),(1,1,1)],values)]
    tables[85].append((f'options.{option}', data))

bad = {
28: ('text',r'y^2\sin z', 'Source page 7 has y^3 sin z; stored equation has y^2 sin z.'),
38: ('text',r'X\leq0.3','Source page 9 prints X < 0.3, stored condition is non-strict.'),
43: ('text','از رابطهٔ', 'Source page 10 says missing edge means no relation; stored parenthesis instead says a relation exists.'),
}
review_notes = {
31:'Existing official-key conflict retained; this visual audit does not solve or change the key.',
69:'Existing Q69 tree retained byte-for-byte; independent crop/content review pending.',
79:'Existing math-notation flag retained; independently compare every complemented literal on page 19.',
88:'Printed trace read left-to-right, including literal 08. Archive metadata reverses the sequence. Independently confirm direction and the 08 token against page 21; no hit-count or answer inference.',
93:'Question crop cuts off lower A control label. Circuit recovered from full page 22, separately from waveform; reviewer should check boundary and all terminals.',
95:'Independently check RTL/LTR tuple ordering in the existing options against page 23; options were not changed.',
112:'Existing option/key ambiguity retained. Functional dependencies are text/math, not a missing image.',
}
corrections = {
28: (r'y^2\sin z', r'y^3\sin z'),
38: (r'X\leq0.3', r'X<0.3'),
43: (r'از رابطهٔ \(R\) دارد', r'رابطهٔ \(R\) ندارد'),
}
code = {}
for n in (40,84,89,109):
    raw=rows[n-1]
    match=re.search(r'```[^\n]*\n([\s\S]*?)\n```',raw['text'])
    assert match
    code[n]=match.group(1)
code[88]='21 - 51 - 8 - 76 - 30 - 10 - 08 - 77 - 79 - 78 - 23 - 20 - 18 - 76 - 8 - 30 - 31 - 11 - 9 - 22'

before=json.loads((out/'before-state.json').read_text(encoding='utf-8'))
q69=json.loads(next(r['snapshot'] for r in before['tables']['phase2b_state'] if r['key']=='ce-msc-1404-69'))['assets'][0]
crops.append({'number':69,'field':'text','source':q69['source'],'rect':q69['source_rect_pixels'],'source_sha256':q69['source_sha256'],'asset_sha256':q69['sha256'],'path':q69['path'],'width':q69['width'],'height':q69['height'],'alt':q69['alt'],'existing':True})
entries={}
for raw,prov in zip(rows,provenance,strict=True):
    n=raw['number'];qid=f'ce-msc-1404-{n}';page=prov['source_record']['page'];ref=f'source_images/questions/q{n:03}.png'
    figs=[r for r in crops if r['number']==n];tabs=[{'field':f,'rows':r,'html':table(r),'column_order':'source left-to-right'} for f,r in tables.get(n,[])]
    findings=[];kinds=[];fixes=[]
    if figs:
        kinds.append('visual');findings.append({'severity':'high' if n!=69 else 'info','message':'Essential source figure/plot regions identified; source reference crops are not content assets.','requires_review':False});fixes.append('Attach exact traced source figure regions in their statement/option fields; independently review the crops.')
    if tabs:
        kinds.append('table');findings.append({'severity':'high','message':'Genuine source table(s) require HTML with preserved cell order/values.','requires_review':False});fixes.append('Use audited HTML tables; independently compare every cell with the source.')
    if n in code:
        kinds.append('structured');fixes.append('Render literal code/trace LTR, without an image.')
    if n in bad:
        f,fragment,msg=bad[n];assert fragment in (raw['options'][int(f[-1])] if f.startswith('options') else raw[f])
        findings.append({'severity':'high','field':f,'bad_fragment':fragment,'message':msg,'requires_review':True});kinds.append('formula' if n!=43 else 'wording');fixes.append('Source-compare and explicitly correct the flagged academic field in a new reviewer draft; preserve official answer.')
    if 8<=n<=25:
        findings.append({'severity':'medium','message':'Shared passage/cloze is an unverified draft; retain original source references.','requires_review':True});fixes.append('Independent passage review remains pending.')
    if n in review_notes:
        findings.append({'severity':'medium','message':review_notes[n],'requires_review':True});fixes.append(review_notes[n])
    if not findings:findings=[{'severity':'info','message':'Source contains text/math only; no missing figure or genuine data table identified in this visual audit.','requires_review':False}]
    classification='Needs figure' if figs and n!=69 else ('Needs HTML table' if tabs else ('Needs formula correction' if n in bad else ('Uncertain, requiring human review' if n in review_notes or 8<=n<=25 else 'Complete text/math')))
    if n==69:classification='Complete text/math' # Content figure already present; audited requirements still tracked.
    entry={'id':qid,'number':n,'classification':classification,'review_kinds':sorted(set(kinds)),'source':{'pdf':'Q335C.pdf','pdf_sha256':'77571882b3b42565f82e7bc67fefd3ee42b6dacb39a0a8ed77b95ccb823d9e06','printed_page':page,'pdf_page_one_based':page,'question_image':ref,'question_image_sha256':hashlib.sha256((base/ref).read_bytes()).hexdigest(),'page_image':f'source_images/pages/page_{page:02}.png','page_image_sha256':hashlib.sha256((base/f'source_images/pages/page_{page:02}.png').read_bytes()).hexdigest()},'figures':figs,'tables':tabs,'code':[{'text':code[n]}] if n in code else [],'findings':findings,'severity':max((f['severity'] for f in findings),key={'info':0,'medium':1,'high':2}.get),'recommended_fixes':fixes or ['No visual addition indicated; ordinary independent content review remains separate.'],'independently_verified':False}
    edits={}
    if tabs:
        text=raw['text']
        if n in (33,34):text=re.sub(r'\n\n\|[\s\S]*?(?=\n<img)', '\n\n'+tabs[0]['html'],text);edits['text']=text
        for t in tabs:
            if t['field'].startswith('options.'):edits[t['field']]=t['html']
            elif n not in (33,34):edits['text']=text.replace('<img',t['html']+'\n<img',1)
    if n in code:
        edits['code']=code[n]
        if n!=88:edits['text']=re.sub(r'\n*```[^\n]*\n[\s\S]*?\n```','',raw['text'])
    if n in corrections:
        f=bad[n][0];old,new=corrections[n]
        text=edits.get(f, raw['options'][int(f[-1])] if f.startswith('options.') else raw[f])
        assert text.count(old)==1
        edits[f]=text.replace(old,new)
        entry['source_correction']={'field':f,'before_fragment':old,'after_fragment':new,'independent_approval':False}
    entry['edits']=edits
    entries[qid]=entry
doc={'schema_version':1,'scope':'CE MSc 1404 booklet 335C; all 115 source questions','method':'Assistant visual source-page and question-image comparison; exact pixel crops and manual table transcriptions; not independent approval or a correctness benchmark.','pdf_path':'C:/Users/p Lenovo/Downloads/Q335C.pdf','contract_sha256':hashlib.sha256((root/'docs/CONTENT_STANDARD.md').read_bytes()).hexdigest(),'questions':entries}
target=root/'src/konkur/review/data/1404-visual-audit.json';target.parent.mkdir(exist_ok=True);target.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
(out/'source-audit.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding='utf-8')
print('Audited',len(entries),'questions;',len(crops)-1,'new figures;',sum(len(v) for v in tables.values()),'tables')
