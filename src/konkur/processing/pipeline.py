"""Resume document processing at page, segmentation, reconstruction or import checkpoints."""

import logging
import os
import tempfile
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from threading import Event
from uuid import uuid4

import pymupdf

from konkur.processing.coverage import add_coverage, source_inventory
from konkur.processing.documents import PADDLE_PYTHON, ocr_summary
from konkur.processing.jobs import JobError, Jobs
from konkur.processing.keys import observe_key
from konkur.processing.providers import (
    Limits,
    ProviderPause,
    Vision,
    VisionProvider,
    hash_text,
    open_provider,
)
from konkur.processing.scientific import editor_reading, quality
from konkur.review.candidates import import_candidates, initialize
from konkur.review.source import digest, load
from konkur.review.store import save_json
from konkur.segmentation.engine import segment
from konkur.segmentation.evidence import retain_evidence

LOG = logging.getLogger("konkur.processing")


@dataclass(frozen=True)
class ProcessingConfig:
    paddle_python: Path = PADDLE_PYTHON
    ocr_cache: dict[str, Path] = field(default_factory=dict)
    provider: Callable[[], VisionProvider] = open_provider
    limits: Limits = field(default_factory=Limits)
    vision_model: str = ""
    # An operator may restrict a live run to specific immutable question crops.
    vision_images: frozenset[str] = frozenset()

    def profile(self, vision: bool) -> str:
        basis = "local-document/2"
        if vision:
            suffix = ":" + hash_text(sorted(self.vision_images)) if self.vision_images else ""
            return f"{basis}:vision:{self.vision_model}:{self.limits}{suffix}"
        return basis


class Cancelled(Exception):
    pass


class Interrupted(Exception):
    pass


def remap_visual_sources(reading, ref, page):
    rotated = pymupdf.Rect(ref["bbox_points"]) * page.rotation_matrix
    x0, y0, x1, y1 = rotated
    for region in reading["transcription"]["regions"]:
        a, b, c, d = region["bbox"]
        # Relative coordinates describe the retained image and remain unverified.
        points = (
            pymupdf.Rect(
                x0 + a * (x1 - x0) / 1000,
                y0 + b * (y1 - y0) / 1000,
                x0 + c * (x1 - x0) / 1000,
                y0 + d * (y1 - y0) / 1000,
            )
            * page.derotation_matrix
        )
        region["source"] = {
            "page": ref["page"],
            "pdf_sha256": ref["pdf_sha256"],
            "source_crop_sha256": ref["sha256"],
            "bbox_points": list(points),
            "boundary_verified": False,
        }


class Pipeline:
    def __init__(self, jobs: Jobs, config: ProcessingConfig, stop: Event | None = None):
        self.jobs, self.config = jobs, config
        self.stop = stop if stop is not None else Event()

    def run_next(self):
        job = self.jobs.claim()
        if not job:
            return None
        job_id = job["id"]
        start = time.perf_counter()
        try:
            self.process(job)
            self.finish(job_id)
        except Cancelled:
            self.jobs.update(job_id, state="cancelled")
        except Interrupted:
            self.jobs.update(job_id, state="interrupted")
        except ProviderPause as exc:
            self.jobs.update(
                job_id,
                state="provider_paused",
                error=exc.code,
                retry_after_seconds=exc.retry_after,
                retry_at=time.time() + exc.retry_after,
            )
        except JobError as exc:
            self.jobs.update(job_id, state="failed", error=exc.code)
        except Exception as exc:
            # Untrusted parser/model messages and exception arguments never cross this boundary.
            LOG.error("job=%s failure_type=%s", job_id, type(exc).__name__)
            self.jobs.update(job_id, state="failed", error="processing_stage_failed")
        finally:
            job = self.jobs.get(job_id)
            metrics = job["metrics"]
            metrics["worker_wall_seconds"] = round(
                metrics.get("worker_wall_seconds", 0) + time.perf_counter() - start, 3
            )
            self.jobs.update(job_id, metrics=metrics)
            LOG.info("job=%s state=%s stage=%s", job_id, job["state"], job["stage"])
        return self.jobs.get(job_id)

    def check(self, job_id):
        if self.jobs.get(job_id)["cancel_requested"]:
            raise Cancelled
        if self.stop.is_set():
            raise Interrupted

    def finish(self, job_id):
        # Import is transactional. A cancel arriving after commit does not undo reviewed data.
        self.jobs.update(
            job_id, state="ready", stage="ready", error=None, progress={}, cancel_requested=False
        )

    def update_metrics(self, job_id, **values):
        metrics = self.jobs.get(job_id)["metrics"]
        self.jobs.update(job_id, metrics={**metrics, **values})

    def checkpoint(self, job_id, stage, path):
        points = self.jobs.get(job_id)["checkpoints"]
        self.jobs.update(
            job_id,
            checkpoints={
                **points,
                stage: {"path": str(path), "sha256": digest(path)},
            },
        )

    def checkpoint_path(self, job_id, stage):
        item = self.jobs.get(job_id)["checkpoints"].get(stage)
        if not item:
            return None
        path = Path(item["path"])
        if not path.is_file() or digest(path) != item["sha256"]:
            raise JobError("checkpoint_checksum_changed")
        return path

    def process(self, job):
        job_id, checksum = job["id"], job["pdf_sha256"]
        check = lambda: self.check(job_id)  # noqa: E731
        root = self.jobs.work(job_id)
        root.mkdir(parents=True, exist_ok=True)
        pdf = self.jobs.upload_path(checksum)
        key = self.jobs.upload_path(job["key_sha256"]) if job["key_sha256"] else None
        if digest(pdf) != checksum or (key and digest(key) != job["key_sha256"]):
            raise JobError("checksum_mismatch")
        check()
        candidate_path = self.checkpoint_path(job_id, "segmentation")
        if candidate_path is None:
            self.jobs.update(job_id, stage="document")
            started = time.perf_counter()
            ir_path = self.checkpoint_path(job_id, "document")
            if ir_path:
                ir = load(ir_path)
                if any(digest(path) != expected for path, expected in ir["inputs"].items()):
                    raise JobError("ocr_input_checksum_changed")
            else:
                ir = ocr_summary(
                    pdf,
                    checksum,
                    job["pages"],
                    root,
                    self.config.paddle_python,
                    check,
                    lambda done, total, method: self.jobs.update(
                        job_id, progress={"done": done, "total": total, "method": method}
                    ),
                    self.config.ocr_cache.get(checksum),
                )
                folder = Path(tempfile.mkdtemp(prefix="regions-", dir=root))
                ir_path = folder / "regions.json"
                save_json(ir_path, ir)
                self.checkpoint(job_id, "document", ir_path)
            self.update_metrics(
                job_id,
                document_seconds=round(time.perf_counter() - started, 3),
                ocr_reused=checksum in self.config.ocr_cache,
                ocr_regions=len(ir["regions"]),
            )
            check()
            self.jobs.update(job_id, stage="segmentation", progress={})
            started = time.perf_counter()
            result = segment(ir, job["pages"])
            if not result["candidates"] and source_inventory(checksum) is None:
                raise JobError("no_questions_detected")
            folder = Path(tempfile.mkdtemp(prefix="segmentation-", dir=root))
            retain_evidence(result, ir, folder)
            candidate_path = folder / "candidates.json"
            save_json(candidate_path, result)
            self.checkpoint(job_id, "segmentation", candidate_path)
            self.update_metrics(
                job_id, segmentation_seconds=round(time.perf_counter() - started, 3)
            )
        check()
        processed = self.checkpoint_path(job_id, "quality")
        if processed is None:
            self.jobs.update(job_id, stage="quality", progress={})
            result = load(candidate_path)
            inventory = source_inventory(checksum)
            if inventory:
                add_coverage(result, pdf, candidate_path.parent, inventory)
            self.reconstruct(job, result["candidates"], candidate_path.parent, root, check, pdf)
            counts = Counter(
                issue["rule"] for c in result["candidates"] for issue in c["quality_warnings"]
            )
            # Preserve crop paths relative to the existing candidate document directory.
            path = candidate_path.with_name("review-" + uuid4().hex + ".json")
            save_json(path, result)
            self.checkpoint(job_id, "quality", path)
            processed = path
            self.update_metrics(
                job_id,
                candidates=sum(
                    c.get("coverage", {}).get("role") != "intake" for c in result["candidates"]
                ),
                review_records=len(result["candidates"]),
                source_intake_drafts=sum(
                    c.get("coverage", {}).get("role") == "intake" for c in result["candidates"]
                ),
                quality_warnings=dict(counts),
                scientific_alternatives=sum(
                    bool(c.get("scientific_reading")) for c in result["candidates"]
                ),
            )
        check()
        self.jobs.update(job_id, stage="key", progress={})
        key_path = self.checkpoint_path(job_id, "key")
        if key and key_path is None:
            observations = observe_key(key, job["key_pages"])
            key_path = Path(tempfile.mkdtemp(prefix="key-", dir=root)) / "observations.json"
            save_json(key_path, observations)
            self.checkpoint(job_id, "key", key_path)
        check()
        self.jobs.update(job_id, stage="import")
        workspace = self.jobs.workspace(job_id)
        if not workspace.exists():
            initialize(workspace, job["exam"], pdf, key)
        assessment = load(processed).get("coverage_report")
        if assessment:
            target = workspace / "source" / "coverage.json"
            if not target.exists():
                stage = target.with_suffix(".pending-" + uuid4().hex)
                save_json(stage, assessment)
                stage.rename(target)
            if load(target) != assessment:
                raise JobError("coverage_report_changed")
        if key_path:
            key_target = workspace / "source" / "key-observations.json"
            if not key_target.exists():
                pending = workspace / "source" / ("key-" + uuid4().hex)
                save_json(pending, load(key_path))
                pending.rename(key_target)
            if digest(key_target) != digest(key_path):
                raise JobError("key_observations_changed")
        check()
        report = import_candidates(workspace, processed)
        if not report["valid"]:
            raise JobError("candidate_import_rejected")
        self.update_metrics(job_id, import_counts=report["counts"])

    def reconstruct(self, job, candidates, folder, root, check, pdf):
        job_id = job["id"]
        vision = None
        if not job["local_only"]:
            if job["profile"] != self.config.profile(True):
                raise ProviderPause("vision_profile_changed_use_local")
            exam_id = hash_text({"pdf_sha256": job["pdf_sha256"], "exam": job["exam"]})
            vision = Vision(
                self.config.provider(),
                self.config.limits,
                self.jobs.root / "vision-usage" / exam_id,
                self.jobs.root / "vision-cache",
            )
            (root / "vision").mkdir(exist_ok=True)
        try:
            for i, candidate in enumerate(candidates, 1):
                check()
                refs = candidate.get("source_evidence", [])
                # A single question crop; do not guess how to merge cross-page readings.
                saved = root / "vision" / f"reading-{candidate['id']}.json"
                if saved.is_file():
                    reading = load(saved)
                    candidate["scientific_reading"] = reading
                    candidate["scientific_editor"] = editor_reading(reading["transcription"])
                elif (
                    vision
                    and len(refs) == 1
                    and refs[0].get("path")
                    and candidate.get("coverage", {}).get("role", "single") == "single"
                    and (
                        not self.config.vision_images
                        or refs[0]["sha256"] in self.config.vision_images
                    )
                ):
                    ref = refs[0]
                    image = (folder / ref["path"]).resolve()
                    image.relative_to(folder)
                    reading = vision.read(candidate["id"], image, ref["sha256"])
                    if reading:
                        with pymupdf.open(pdf) as doc:
                            remap_visual_sources(reading, ref, doc[ref["page"] - 1])
                        stage = saved.with_suffix(".pending-" + uuid4().hex)
                        save_json(stage, reading)
                        stage.rename(saved)
                        candidate["scientific_reading"] = reading
                        candidate["scientific_editor"] = editor_reading(reading["transcription"])
                candidate["quality_warnings"] = quality(candidate)
                if i == len(candidates) or i % 10 == 0:
                    self.jobs.update(job_id, progress={"done": i, "total": len(candidates)})
        finally:
            if vision:
                self.update_metrics(job_id, vision=vision.summary())


def default_config(caches=None):
    return ProcessingConfig(
        paddle_python=Path(os.environ.get("KONKUR_PADDLE_PYTHON", str(PADDLE_PYTHON))),
        ocr_cache=caches or {},
        vision_model=os.environ.get("KONKUR_VISION_MODEL", ""),
        limits=Limits(
            *(
                int(os.environ.get(f"KONKUR_{name}", str(default)))
                for name, default in (
                    ("VISION_REQUESTS", 4),
                    ("VISION_PER_QUESTION", 1),
                    ("VISION_EXAM_TOKENS", 16000),
                    ("VISION_INPUT_TOKENS", 4096),
                    ("VISION_OUTPUT_TOKENS", 2048),
                )
            )
        ),
    )
