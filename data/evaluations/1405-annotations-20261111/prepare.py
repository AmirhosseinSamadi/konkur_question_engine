"""Snapshot originals and explicit user attestation without changing annotation fields."""
import hashlib
import importlib.util
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
original=Path('C:/Users/p Lenovo/Downloads/reference.draft.json')

def sha(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def save(name,data):
    with (OUT/name).open('x',encoding='utf8') as stream:json.dump(data,stream,ensure_ascii=False,indent=2)

spec=importlib.util.spec_from_file_location('preservation',ROOT/'data/benchmarks/1405-phase3a-20261110/run_baseline.py')
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
save('before.json',{'protected_files':base.protected(),'review_database':base.logical_review_state(),
                   'annotation':{'path':str(original),'sha256':sha(original),'bytes':original.stat().st_size,
                                 'mtime_ns':original.stat().st_mtime_ns}})
shutil.copy2(original,OUT/'original-annotations.json')
assert sha(original)==sha(OUT/'original-annotations.json')
save('user-attestation.json',{'annotation_sha256':sha(original),
     'basis':'Explicit user confirmation in this chat after being told the file says verified=false and verified_at=null.',
     'user_confirmation':'همین ۳۲ مورد را بازبینی و تأیید کرده‌ام',
     'annotation_id_semantics':'User-entered numbers are sequential annotation IDs, NOT printed exam question numbers.',
     'independent_of_ocr':True,'reviewed':True,'scope':'These 32 annotated questions and their options only; not exhaustive pages or whole exam.',
     'recorded_at':datetime.now(timezone.utc).isoformat(),
     'original_verified_flag_preserved':False,'original_verified_at_preserved':None,
     'original_file_modified':False})
print('Preserved original annotation bytes and recorded separate user attestation')
