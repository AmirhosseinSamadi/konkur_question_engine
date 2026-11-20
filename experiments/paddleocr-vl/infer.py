"""Local element recognition using the model publisher's Transformers v5 interface."""
import argparse
import gc
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
START = time.perf_counter()
parser = argparse.ArgumentParser()
parser.add_argument("--output", required=True, type=Path)
parser.add_argument("--device", choices=["cuda", "cpu"], default="cuda")
args = parser.parse_args()
out = args.output.resolve()
out.mkdir(parents=True, exist_ok=False)
(out/"worker.pid").write_text(str(os.getpid()),encoding="ascii")
os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                  TOKENIZERS_PARALLELISM="false", HF_HOME=str(ROOT / "local-cache"))
def offline(event, args):
    if event in ("socket.connect", "socket.getaddrinfo"):
        raise RuntimeError("Inference must remain offline")
sys.addaudithook(offline)

def save(name, value):
    (out/name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf8")

def phase(name):
    with (out/"phases.jsonl").open("a", encoding="utf8") as stream:
        stream.write(json.dumps({"stage":name, "epoch":time.time()})+"\n")

phase("startup")
try:
    import torch
    from PIL import Image
    from transformers import AutoModelForImageTextToText, AutoProcessor
    import transformers
    gpu = args.device == "cuda"
    if gpu and not torch.cuda.is_available():
        raise RuntimeError("The installed PyTorch runtime cannot access CUDA")
    if not gpu:
        torch.set_num_threads(4)
    dtype = torch.bfloat16 if gpu and torch.cuda.is_bf16_supported() else torch.float16 if gpu else torch.float32
    def sync():
        if gpu:
            torch.cuda.synchronize()
    model_dir = ROOT/"model"
    mdl = AutoModelForImageTextToText.from_pretrained(model_dir, dtype=dtype,
            local_files_only=True, trust_remote_code=False).eval().to(args.device)
    proc = AutoProcessor.from_pretrained(model_dir, local_files_only=True, trust_remote_code=False)
    sync()
    save("startup.json", {"seconds":time.perf_counter()-START, "torch":torch.__version__,
        "transformers":transformers.__version__, "device":args.device, "dtype":str(dtype),
        "cuda_runtime":torch.version.cuda,"model_class":type(mdl).__name__,
        "parameters":sum(p.numel() for p in mdl.parameters()),
        "generation_settings":{"do_sample":False,"use_cache":True,"max_new_tokens":512},
        "processor":type(proc).__name__,"image_processor":type(proc.image_processor).__name__,
        "attention":mdl.config._attn_implementation,
        "cuda_peak_allocated":torch.cuda.max_memory_allocated() if gpu else None})
except Exception:
    (out/"startup-error.txt").write_text(traceback.format_exc(), encoding="utf8")
    raise

prompts = {"ocr":"OCR:", "formula":"Formula Recognition:", "table":"Table Recognition:"}
for job in json.loads((ROOT/"cases.json").read_text()):
    phase(job["id"])
    start=time.perf_counter()
    res={"input":job, "prompt":prompts[job["task"]], "max_new_tokens":512, "approved":False}
    try:
        if gpu: torch.cuda.reset_peak_memory_stats()
        p=ROOT/"inputs"/job["source"]
        assert hashlib.sha256(p.read_bytes()).hexdigest()==job["sha256"]
        with Image.open(p) as im:
            image=im.convert("RGB")
        msg=[{"role":"user","content":[{"type":"image","image":image},{"type":"text","text":res["prompt"]}]}]
        ip=proc.image_processor
        minimum=getattr(ip,"min_pixels",None) or ip.size["shortest_edge"]
        data=proc.apply_chat_template(msg,add_generation_prompt=True,tokenize=True,return_dict=True,
            return_tensors="pt",processor_kwargs={"images_kwargs":{"size":{"shortest_edge":minimum,"longest_edge":1280*28*28}}}).to(args.device)
        res["image_grid_thw"]=data["image_grid_thw"].cpu().tolist()
        sync()
        prepared=time.perf_counter()
        with torch.inference_mode():
            ids=mdl.generate(**data,max_new_tokens=512,do_sample=False,use_cache=True)
        sync()
        generated=time.perf_counter()
        tokens=ids[0,data["input_ids"].shape[-1]:].cpu().tolist()
        # OTSL table markers are part of the transcription; remove only a final EOS.
        ended=bool(tokens and tokens[-1]==proc.tokenizer.eos_token_id)
        decoded=proc.decode(tokens[:-1] if ended else tokens,skip_special_tokens=False,clean_up_tokenization_spaces=False)
        res.update(status="success",generated_token_ids=tokens,generated_tokens=len(tokens),
                   raw_decode=proc.decode(tokens,skip_special_tokens=False,clean_up_tokenization_spaces=False),
                   output=decoded,ended_with_eos=ended,at_token_limit=len(tokens)>=512 and not ended,
                   generation_seconds=generated-prepared,preprocess_seconds=prepared-start,
                   input_tokens=int(data["input_ids"].shape[-1]),image_size=image.size)
        (out/(job["id"]+".txt")).write_text(decoded,encoding="utf8")
        del ids,data,image
    except Exception:
        res.update(status="failed",error=traceback.format_exc())
    res.update(seconds=time.perf_counter()-start,
               cuda_peak_allocated=torch.cuda.max_memory_allocated() if gpu else None,
               cuda_peak_reserved=torch.cuda.max_memory_reserved() if gpu else None)
    save(job["id"]+".json",res)
    print(job["id"],res["status"],round(res["seconds"],2),flush=True)
    gc.collect()
    if gpu: torch.cuda.empty_cache()
phase("finished")
