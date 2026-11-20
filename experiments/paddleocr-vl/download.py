"""Fetch only built-in Transformers inference files, pin revision and verify Git/LFS hashes."""
import hashlib, json, subprocess, time, urllib.request
from pathlib import Path
root=Path(__file__).resolve().parent
repo="https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.6"
meta=json.load(urllib.request.urlopen(repo.replace(".co/",".co/api/models/")+"?blobs=true",timeout=50))
revision=meta["sha"]
folder=root/"model"; folder.mkdir(exist_ok=True)
allowed={"model.safetensors","config.json","generation_config.json","chat_template.jinja","preprocessor_config.json","processor_config.json","tokenizer_config.json","tokenizer.json","special_tokens_map.json","added_tokens.json","vocab.json","merges.txt","tokenizer.model"}
files=[]
for f in sorted(meta["siblings"],key=lambda f:f["rfilename"]=="model.safetensors"):
 name=f["rfilename"]
 if name not in allowed:continue
 file=folder/name
 tmp=folder/(name+".partial")
 size=f["size"]
 if not file.exists():
  if not tmp.exists() or tmp.stat().st_size!=size:
   subprocess.run(["curl.exe","-fLsS","--connect-timeout","30","--speed-time","120","--speed-limit","128","--retry","2","-C","-","-o",str(tmp),f"{repo}/resolve/{revision}/{name}?download=true&ts={time.time_ns()}"],check=True)
  src=tmp
 else:src=file
 with src.open("rb") as s:
  sha=hashlib.file_digest(s,"sha256").hexdigest()
 if "lfs" in f: assert sha==f["lfs"]["sha256"],name
 else: assert hashlib.sha1(b"blob "+str(size).encode()+b"\0"+src.read_bytes()).hexdigest()==f["blobId"],name
 assert src.stat().st_size==size
 if src==tmp: tmp.rename(file)
 files.append({"name":name,"bytes":size,"sha256":sha})
 print(name,size,flush=True)
(root/"model-manifest.json").write_text(json.dumps(dict(repository=repo,revision=revision,files=files),indent=2))
