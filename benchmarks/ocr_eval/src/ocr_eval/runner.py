import os
import subprocess
import sys
import time
from pathlib import Path

import psutil
from PIL import Image, ImageDraw, ImageFont

from ocr_eval.common import digest, now, read_json, write_json
from ocr_eval.metrics import score


def gpu_snapshot():
    try:
        result = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=utilization.gpu,memory.used",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
        utilization, memory = [float(v.strip()) for v in result.stdout.splitlines()[0].split(",")]
        return {"device_utilization_percent": utilization, "device_memory_mib": memory}
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def overlay(result, output):
    image = Image.open(result["sample"]["image_path"]).convert("RGB")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=max(12, result["sample"]["dpi"] // 12))
    for region in result["regions"]:
        polygon = [tuple(point) for point in region["polygon_pixels"]]
        draw.line(polygon + polygon[:1], fill="#d52020", width=max(2, image.width // 1000))
        x, y = min(p[0] for p in polygon), min(p[1] for p in polygon)
        label = str(region["reading_order"])
        if region["confidence"] is not None:
            label += f" {region['confidence']:.2f}"
        draw.text(
            (x, max(0, y - 18)),
            label,
            fill="#0044bb",
            font=font,
            stroke_fill="white",
            stroke_width=1,
        )
    image.save(output, dpi=(result["sample"]["dpi"], result["sample"]["dpi"]))


def execute(manifest_path, output, engine, dpi, threads, timeout, ground_truth, fail_fast=False):
    manifest = read_json(manifest_path)
    if digest(manifest["source"]["path"]) != manifest["source"]["sha256"]:
        raise ValueError("original PDF checksum no longer matches manifest")
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    samples = [s for s in manifest["samples"] if s["dpi"] == dpi]
    if not samples:
        raise ValueError("no samples for selected DPI")
    cache = Path(__file__).resolve().parents[2] / ".models"
    environment = os.environ.copy()
    environment.update(
        {
            "PYTHONUTF8": "1",
            "OMP_NUM_THREADS": str(threads),
            "MKL_NUM_THREADS": str(threads),
            "OPENBLAS_NUM_THREADS": str(threads),
            "HF_HUB_DISABLE_XET": "1",
            "HF_HOME": str(cache / "huggingface"),
            "MODELSCOPE_CACHE": str(cache / "modelscope"),
            "PADDLE_PDX_CACHE_HOME": str(cache / "paddlex"),
            "PADDLE_HOME": str(cache / "paddle"),
            "XDG_CACHE_HOME": str(cache / "xdg"),
            "MINERU_HOME": str(cache / "mineru"),
            "MINERU_MODEL_ONNX_DEVICE": "cpu",
            "MINERU_MODEL_SMALL_BACKEND": "onnx",
            "PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK": "True",
        }
    )
    results = []
    started = time.perf_counter()
    for sample in samples:
        page_output = output / sample["id"]
        page_output.mkdir()
        write_json(page_output / "sample.json", sample)
        command = [
            sys.executable,
            "-m",
            "ocr_eval.worker",
            "--engine",
            engine,
            "--sample",
            str(page_output / "sample.json"),
            "--output",
            str(page_output),
            "--threads",
            str(threads),
        ]
        write_json(page_output / "command.json", {"argv": command, "cache_root": str(cache)})
        before_gpu = gpu_snapshot()
        begin = time.perf_counter()
        peak_rss, cpu_times, gpu_samples = 0, {}, []
        timed_out = False
        with (
            (page_output / "stdout.log").open("x", encoding="utf-8") as stdout,
            (page_output / "stderr.log").open("x", encoding="utf-8") as stderr,
        ):
            process = psutil.Popen(command, stdout=stdout, stderr=stderr, env=environment)
            last_gpu = 0
            while process.poll() is None:
                try:
                    processes = [process, *process.children(recursive=True)]
                    rss = 0
                    for child in processes:
                        try:
                            rss += child.memory_info().rss
                            cpu = child.cpu_times()
                            cpu_times[child.pid] = cpu.user + cpu.system
                        except psutil.Error:
                            pass
                    peak_rss = max(peak_rss, rss)
                except psutil.Error:
                    pass
                if time.perf_counter() - last_gpu >= 2:
                    gpu = gpu_snapshot()
                    if gpu:
                        gpu_samples.append(gpu)
                    last_gpu = time.perf_counter()
                if time.perf_counter() - begin > timeout:
                    timed_out = True
                    for child in process.children(recursive=True):
                        try:
                            child.kill()
                        except psutil.Error:
                            pass
                    process.kill()
                    break
                time.sleep(0.1)
            process.wait()
        duration = time.perf_counter() - begin
        resources = {
            "process_wall_seconds": duration,
            "peak_process_tree_rss_bytes": peak_rss,
            "sampled_process_tree_cpu_seconds": sum(cpu_times.values()),
            "rss_sampling_interval_seconds": 0.1,
            "gpu_sampling_interval_seconds": 2,
            "gpu_measurement_scope": "device-wide, shared; not process-attributable",
            "gpu_start": before_gpu,
            "gpu_samples": gpu_samples,
            "execution_device": "cpu",
            "exit_code": process.returncode,
            "timed_out": timed_out,
        }
        write_json(page_output / "resources.json", resources)
        if (page_output / "result.json").exists():
            result = read_json(page_output / "result.json")
        else:
            result = {
                "engine": engine,
                "sample": sample,
                "status": "failed",
                "regions": [],
                "error": {
                    "type": "WorkerTimeout" if timed_out else "WorkerProcessFailure",
                    "message": f"worker exited {process.returncode}; inspect stderr.log",
                },
            }
            write_json(page_output / "result.json", result)
        result["resources"] = resources
        result["output_directory"] = str(page_output)
        results.append(result)
        if result["status"] == "completed":
            overlay(result, page_output / "overlay.png")
        print(
            f"{engine} {sample['id']}: {result['status']} "
            f"({len(result['regions'])} regions, {duration:.2f}s)",
            flush=True,
        )
        if result["status"] != "completed" and fail_fast:
            break
    metrics = score(
        results, read_json(ground_truth) if ground_truth else None, manifest["source"]["sha256"]
    )
    summary = {
        "schema_version": "1.0",
        "created_at": now(),
        "engine": engine,
        "dpi": dpi,
        "manifest_path": str(Path(manifest_path).resolve()),
        "manifest": manifest,
        "wall_seconds": time.perf_counter() - started,
        "results": results,
        "metrics": metrics,
        "completed_samples": sum(r["status"] == "completed" for r in results),
        "attempted_samples": len(results),
        "selected_samples": len(samples),
        "source_unchanged": digest(manifest["source"]["path"]) == manifest["source"]["sha256"],
        "confidence_is_not_correctness": True,
        "answer_key_verified": False,
    }
    write_json(output / "summary.json", summary)
    return summary
