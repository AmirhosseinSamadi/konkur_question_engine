"""Collate observations from a completed measured run without scoring its content."""
import argparse
import importlib.metadata as metadata
import json
import platform
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("run",type=Path)
run = parser.parse_args().run.resolve()

def load(path):
    return json.loads(path.read_text(encoding="utf8"))

def save(name, data):
    (root/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")

def logical_bytes(folder):
    return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())

resources = load(run/"resources.json")
manifest = load(root/"model-manifest.json")
inventory = sorted((d.metadata["Name"],d.version) for d in metadata.distributions())
save("installed-packages.json", dict(inventory))
data = {"python":platform.python_version(),"result_directory":run.name,"revision":manifest["revision"],
        "model_bytes":sum(f["bytes"] for f in manifest["files"]),"isolated_env_logical_bytes":logical_bytes(root/".venv"),
        "work_drive_free_bytes_when_measured":shutil.disk_usage(root).free,"model_runtime":load(run/"startup.json"),
        "process_peak_working_set_bytes":resources["peak_process_wset_bytes"],
        "device_peak_used_MiB":resources["peak_device_vram_MiB"],"stages":[]}
for case in load(root/"cases.json"):
    outcome = load(run/(case["id"]+".json"))
    row = {"id":case["id"],"task":case["task"],"seconds":outcome["seconds"],"status":outcome["status"],
           "tokens":outcome.get("generated_tokens"),"truncated":outcome.get("at_token_limit"),
           **resources["stages"][case["id"]]}
    data["stages"].append(row)
save("benchmark.json",data)
