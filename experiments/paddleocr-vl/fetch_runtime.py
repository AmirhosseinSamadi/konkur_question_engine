"""Recover a large public Windows wheel by byte range, checking the publisher's SHA-256."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import os
import time
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent / "runtime-download"
ROOT.mkdir(exist_ok=True)
name = "torch-2.9.1+cu126-cp312-cp312-win_amd64.whl"
url = "https://download.pytorch.org/whl/cu126/" + quote(name)
expected = "f2f1c68c7957ed8b6b56fc450482eb3fa53947fb74838b03834a1760451cf60f"
size = 2584508946
chunk = 32 * 1024 ** 2
target = ROOT / name
partial = ROOT / (name + ".part")
if not target.exists():
    if not partial.exists():
        with partial.open("xb") as file:
            file.truncate(size)

    def fetch(start):
        end = min(size, start + chunk) - 1
        checkpoint = ROOT / f"{start}.done"
        if checkpoint.exists():
            return
        for attempt in range(4):
            try:
                req = Request(url + f"?segment={start}", headers={"Range": f"bytes={start}-{end}"})
                with urlopen(req, timeout=60) as source, partial.open("r+b",buffering=0) as dest:
                    if source.status != 206 or source.headers.get("Content-Range") != f"bytes {start}-{end}/{size}":
                        raise ValueError("Unexpected byte range")
                    dest.seek(start)
                    remaining = end - start + 1
                    while remaining:
                        data = source.read(min(1048576,remaining))
                        if not data:
                            raise EOFError("Incomplete range")
                        dest.write(data)
                        remaining -= len(data)
                    os.fsync(dest.fileno())
                checkpoint.touch()
                return
            except (OSError, EOFError, ValueError):
                if attempt == 3: raise
                time.sleep(2 ** attempt)
    with ThreadPoolExecutor(max_workers=6) as pool:
        for i, _ in enumerate(pool.map(fetch, range(0,size,chunk)), 1):
            if i%12 == 0: print("verified-length ranges:", i, flush=True)
    with partial.open("rb") as file:
        if hashlib.file_digest(file,"sha256").hexdigest() != expected:
            raise ValueError("Official PyTorch wheel hash mismatch")
    partial.rename(target)
print(target,flush=True)
