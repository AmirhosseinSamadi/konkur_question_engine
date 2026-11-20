"""Local dashboard and workspace router for the existing Review Studio."""

import hashlib
import os
import re
import shutil
import sqlite3
import tempfile
from contextlib import asynccontextmanager, closing, contextmanager
from pathlib import Path
from threading import Event, Lock, Thread

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from konkur.processing.jobs import MAX_UPLOAD, Action, JobError, Jobs, Registration
from konkur.processing.pipeline import Pipeline, ProcessingConfig, default_config
from konkur.processing.providers import configured, open_provider
from konkur.review.app import create_app as review_app

ROOT = Path(__file__).resolve().parents[3]
STATIC = Path(__file__).parent / "static"
REVIEW_STATIC = ROOT / "src/konkur/review/static"
LEGACY = {
    "1404": ROOT / "data/review-studio/1404",
    "1405-candidates": ROOT / "data/review-studio/1405-candidates-phase3c1",
}
HANDOFF = ROOT / "data/handoff/1404/Konkur1404_Phase1"


@contextmanager
def worker_lock(root):
    # One queue owner at a time, including across independently started processes.
    with (root / "worker.lock").open("a+b") as stream:
        stream.seek(0)
        if os.name == "nt":
            import msvcrt

            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise RuntimeError(
                    "This workspace already has an active processing server"
                ) from exc
        else:
            import fcntl

            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def copy_legacy(source, target):
    if target.exists():
        return
    folder = Path(tempfile.mkdtemp(prefix="snapshot-", dir=target.parent))
    shutil.copytree(
        source,
        folder,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("reviews.sqlite3*", "packages", "exports"),
    )
    with (
        closing(
            sqlite3.connect((source / "reviews.sqlite3").as_uri() + "?mode=ro", uri=True)
        ) as db,
        closing(sqlite3.connect(folder / "reviews.sqlite3")) as backup,
    ):
        db.backup(backup)
    folder.rename(target)


def create_app(directory: Path, config: ProcessingConfig | None = None, *, start_worker=True):
    directory = directory.resolve()
    protected = [
        ROOT / "data" / name
        for name in (
            "raw",
            "handoff",
            "review-studio",
            "benchmarks",
        )
    ]
    if (directory / "reviews.sqlite3").exists() or any(
        directory.is_relative_to(path) or path.is_relative_to(directory) for path in protected
    ):
        raise ValueError("Choose a separate processing workspace")
    jobs = Jobs(directory)
    config = config or default_config()
    stop = Event()
    pipeline = Pipeline(jobs, config, stop)
    studios = {}
    studio_lock = Lock()

    def work():
        while not stop.is_set():
            if pipeline.run_next() is None:
                stop.wait(0.35)

    @asynccontextmanager
    async def lifespan(_app):
        with worker_lock(jobs.root):
            jobs.recover_interrupted()
            stop.clear()
            thread = Thread(target=work, name="konkur-worker", daemon=True)
            if start_worker:
                thread.start()
            try:
                yield
            finally:
                stop.set()
                if start_worker:
                    await run_in_threadpool(thread.join)
                for studio in studios.values():
                    studio.state.store.engine.dispose()

    app = FastAPI(title="Konkur Question Engine", lifespan=lifespan)
    app.state.jobs, app.state.pipeline = jobs, pipeline
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]"])

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            trusted_origin = f"{request.url.scheme}://{request.headers.get('host')}"
            if request.headers.get("x-review-studio") != "1" or (
                origin and origin != trusted_origin
            ):
                return JSONResponse({"error": "same_origin_required"}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
            "base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        return response

    @app.exception_handler(JobError)
    async def error(_request, exc):
        return JSONResponse({"error": exc.code}, status_code=exc.status)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/processing/config")
    def settings():
        return {
            "vision_available": configured(),
            "generation_budget": config.limits.requests,
            "selected_vision_crops": len(config.vision_images),
            "token_budget": config.limits.exam_tokens,
            "max_pdf_mib": MAX_UPLOAD // 1024**2,
            "paddle_available": config.paddle_python.is_file(),
        }

    @app.put("/api/processing/uploads")
    async def upload(request: Request):
        if request.headers.get("content-type", "").split(";")[0] != "application/pdf":
            raise JobError("pdf_media_type_required", 415)
        length = request.headers.get("content-length")
        if length and (not length.isdecimal() or int(length) > MAX_UPLOAD):
            raise JobError("upload_too_large", 413)
        temporary = jobs.upload_temporary()
        checksum = hashlib.sha256()
        size = 0
        try:
            with temporary.open("xb") as target:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > MAX_UPLOAD:
                        raise JobError("upload_too_large", 413)
                    checksum.update(chunk)
                    target.write(chunk)
            return await run_in_threadpool(jobs.put_pdf, temporary, checksum.hexdigest())
        finally:
            temporary.unlink(missing_ok=True)

    def public(job):
        return {k: v for k, v in job.items() if k not in {"checkpoints", "profile"}}

    @app.get("/api/processing/exams")
    def list_exams():
        return {
            "items": [public(item) for item in jobs.list()],
            "legacy": [
                {"id": name, "href": f"/exams/{name}/"}
                for name, path in LEGACY.items()
                if (path / "reviews.sqlite3").is_file()
            ],
        }

    @app.post("/api/processing/exams", status_code=202)
    def register(body: Registration):
        if body.vision and not configured() and config.provider is open_provider:
            raise JobError("vision_not_authorized_or_configured")
        return public(jobs.register(body, config.profile(body.vision)))

    @app.get("/api/processing/exams/{job_id}")
    def status(job_id: str):
        return public(jobs.get(job_id))

    @app.post("/api/processing/exams/{job_id}/actions")
    def action(job_id: str, body: Action):
        return public(jobs.action(job_id, body.action))

    def studio_for(job_id):
        with studio_lock:
            if job_id in studios:
                return studios[job_id]
            if job_id in LEGACY:
                legacy = LEGACY[job_id]
                if not (legacy / "reviews.sqlite3").is_file():
                    raise JobError("unknown_exam", 404)
                folder = jobs.root / "legacy-snapshots"
                folder.mkdir(exist_ok=True)
                directory = folder / job_id
                copy_legacy(legacy, directory)
                app = review_app(HANDOFF, directory, read_only=True)
            elif re.fullmatch(r"[a-f0-9]{32}", job_id):
                if jobs.get(job_id)["state"] != "ready":
                    raise JobError("exam_not_ready", 409)
                app = review_app(workspace=jobs.workspace(job_id), managed=True)
            else:
                raise JobError("unknown_exam", 404)
            studios[job_id] = app
            return app

    async def workspace(scope, receive, send):
        try:
            studio = await run_in_threadpool(studio_for, scope["path_params"]["job_id"])
        except JobError as exc:
            await JSONResponse({"error": exc.code}, status_code=exc.status)(scope, receive, send)
        else:
            await studio(scope, receive, send)

    app.mount("/exams/{job_id}", workspace, name="review-workspace")
    app.mount("/static", StaticFiles(directory=REVIEW_STATIC), name="studio-static")
    app.mount("/dashboard", StaticFiles(directory=STATIC), name="dashboard-assets")

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(STATIC / "index.html")

    return app
