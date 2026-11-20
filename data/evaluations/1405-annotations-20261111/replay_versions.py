"""Run the two existing versions unchanged; annotations never enter either extractor."""
import json
import os
import subprocess
import time
from pathlib import Path

from konkur.segmentation.regions import digest

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
old=ROOT/'data/benchmarks/1405-phase3b2-20261111'

for path,expected in json.loads((old/'baseline-code/SHA256SUMS.json').read_text()).items():
    assert digest(old/'baseline-code'/path)==expected
for path,expected in json.loads((old/'delivery.json').read_text(encoding='utf8'))['code_hashes'].items():
    assert digest(ROOT/path)==expected, 'Existing segmentation source changed: '+path
commands=[]
for mode,source in [('baseline','baseline'),('improved','release')]:
    env=os.environ.copy();env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1')
    if mode=='baseline':env['PYTHONPATH']=str(old/'baseline-code')
    else:env.pop('PYTHONPATH',None)
    argv=[str(ROOT/'.venv/Scripts/python.exe'),'-X','utf8','-B','-m','konkur.segmentation',
        '--summary','data/benchmarks/1405-phase3a-20261110/attempt-02/paddle-300/summary.json',
        '--pdf','data/raw/1405/exam.pdf','--pages','2-26','--expected-numbers','1-115',
        '--output',str(OUT/(mode+'-replay'))]
    start=time.perf_counter()
    with (OUT/(mode+'.stdout.log')).open('x',encoding='utf8') as stdout,(OUT/(mode+'.stderr.log')).open('x',encoding='utf8') as stderr:
        p=subprocess.run(argv,cwd=ROOT,env=env,stdout=stdout,stderr=stderr)
    assert p.returncode==0
    assert digest(OUT/(mode+'-replay/candidates.json'))==digest(old/source/'candidates.json')
    assert digest(OUT/(mode+'-replay/regions.json'))==digest(old/source/'regions.json')
    commands.append({'version':mode,'argv':argv,'PYTHONPATH':env.get('PYTHONPATH'),
                     'exit_code':p.returncode,'wall_seconds':time.perf_counter()-start,
                     'byte_identical_to_existing_candidates':True,'annotations_used_as_input':False})
with (OUT/'version-replays.json').open('x',encoding='utf8') as stream:json.dump(commands,stream,indent=2)
print('Both unchanged versions reproduced exactly; no annotations passed to extraction')
