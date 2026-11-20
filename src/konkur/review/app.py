import os
import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from konkur.review.candidate_content import CandidateContent
from konkur.review.candidate_schemas import SaveCandidate
from konkur.review.candidates import CandidateSource
from konkur.review.content import ContentWorkspace
from konkur.review.content_schemas import (
    AltRequest,
    ContentMetadata,
    CropRequest,
    PackageRequest,
    PassageRequest,
)
from konkur.review.contract import validate_content
from konkur.review.quality import summarize_quality, visual_audit
from konkur.review.schemas import ExportRequest, SaveReview
from konkur.review.source import Handoff, digest
from konkur.review.store import ReviewError, ReviewStore

DEFAULT_HANDOFF = "data/handoff/1404/Konkur1404_Phase1"
DEFAULT_WORKSPACE = "data/review-studio/1404"


def create_app(handoff=None, workspace=None, *, managed=False, read_only=False):
    directory = workspace or os.environ.get("KONKUR_REVIEW_DIR", DEFAULT_WORKSPACE)
    generic = (Path(directory) / "source/exam.json").is_file()
    if managed:
        from konkur.processing.review import ManagedContent, ManagedSource

    source = (
        ManagedSource(directory)
        if managed
        else CandidateSource(directory)
        if generic
        else Handoff(handoff or os.environ.get("KONKUR_REVIEW_HANDOFF", DEFAULT_HANDOFF))
    )
    store = ReviewStore(source, directory)
    content = (
        ManagedContent(store)
        if managed
        else CandidateContent(store)
        if generic
        else ContentWorkspace(store)
    )

    @asynccontextmanager
    async def lifespan(_app):
        yield
        store.engine.dispose()

    app = FastAPI(title="Konkur Review Studio", version="1.0.0", lifespan=lifespan)
    app.state.store = store
    app.state.content = content
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]"])

    @app.middleware("http")
    async def local_safety(request: Request, call_next):
        if generic and not managed:
            source.reload()
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            if read_only:
                return JSONResponse({"error": "Legacy viewer is read-only"}, status_code=403)
            if request.headers.get("x-review-studio") != "1":
                return JSONResponse(
                    {"error": "Same-origin Studio header required"}, status_code=403
                )
            origin = request.headers.get("origin")
            if origin and origin != f"{request.url.scheme}://{request.headers.get('host')}":
                return JSONResponse({"error": "Foreign origin rejected"}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
            "base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        return response

    @app.exception_handler(ReviewError)
    async def review_error(_request, exc):
        return JSONResponse({"error": str(exc), "details": exc.details}, status_code=exc.status)

    @app.get("/health")
    def health():
        return {"status": "ok", "questions": len(source.records), "workspace": str(store.directory)}

    @app.get("/api/studio/workspace")
    def workspace_info():
        original = next(iter(source.records.values()), {})
        return {
            "kind": "candidates" if generic else "historical",
            **({"managed": True} if managed else {}),
            **({"read_only": True} if read_only else {}),
            "exam": source.exam
            if generic
            else {
                **{key: original[key] for key in ("field", "level", "year")},
                "booklet_type": content.booklet_type,
            },
        }

    @app.get("/api/studio/import-diagnostics")
    def import_diagnostics():
        if not generic:
            raise HTTPException(404, "Not a candidate workspace")
        return content.import_summary()

    @app.get("/api/studio/questions")
    def questions(
        q: str = "",
        status: str = "all",
        flagged: bool = False,
        subject: str = "",
        year: int | None = None,
        content_status: str = "all",
        review_kind: str = "",
        high_risk: bool = False,
        offset: int = Query(0, ge=0),
        limit: int = Query(200, ge=1, le=500),
    ):
        if status not in ("all", "unreviewed", "draft", "needs_review", "verified"):
            raise HTTPException(422, "Unknown review status")
        if content_status not in (
            "all",
            "content-complete",
            "content-incomplete",
            "human-review-required",
        ) or review_kind not in (
            "",
            "visual",
            "table",
            "formula",
            "structured",
            "wording",
            "coverage",
        ):
            raise HTTPException(422, "Unknown content review filter")
        snapshots = store.snapshots()
        counts = dict.fromkeys(("unreviewed", "draft", "needs_review", "verified"), 0)
        items = []
        subjects = set()
        for question_id, original in source.records.items():
            snapshot = snapshots.get(question_id) or store.initial(question_id)
            counts[snapshot["status"]] += 1
            record = snapshot["record"]
            section = source.provenance_for(original)["source_record"]["section"]
            if managed:
                metadata = content.question(question_id)
                section = metadata["course"] or (
                    "زبان انگلیسی" if metadata["lang"] else "درس نامشخص"
                )
            subjects.add(section)
            flags = source.flags(original)
            coverage = source.entries[question_id]["candidate"].get("coverage") if managed else None
            if high_risk and not any(flag.get("severity") == "high" for flag in flags):
                continue
            haystack = " ".join(
                [
                    str(record["number"]),
                    record["text"],
                    *record["options"],
                    record.get("note") or "",
                    section,
                    record.get("candidate_id", ""),
                    " ".join(str(n) for n in coverage["source_numbers"]) if coverage else "",
                ]
            ).casefold()
            if q.casefold() not in haystack or (status != "all" and snapshot["status"] != status):
                continue
            if (flagged and not flags) or (subject and section != subject):
                continue
            if year is not None and record["year"] != year:
                continue
            completeness = content.completeness(question_id)
            if content_status != "all" and completeness["status"] != content_status:
                continue
            if review_kind and (
                review_kind not in completeness.get("review_kinds", [])
                or completeness["status"] == "content-complete"
            ):
                continue
            items.append(
                {
                    "id": question_id,
                    "number": record["number"],
                    "candidate_id": record.get("candidate_id"),
                    "year": record["year"],
                    "subject": section,
                    "status": snapshot["status"],
                    "flagged": bool(flags),
                    "text": record["text"][:160],
                    "revision": snapshot["revision"],
                    "content_status": completeness["status"],
                    "review_kinds": completeness.get("review_kinds", []),
                    **({"source_coverage": coverage} if coverage else {}),
                }
            )
        return {
            "items": items[offset : offset + limit],
            "total": len(items),
            "counts": counts,
            "source_total": len(source.records),
            **(
                {"printed_in_scope": content.coverage["expected_in_scope"]}
                if managed and content.coverage
                else {}
            ),
            "subjects": sorted(subjects),
        }

    @app.get("/api/studio/questions/{question_id}")
    def detail(question_id: str):
        return store.detail(question_id) | {"content": content.detail(question_id)}

    if managed:
        from konkur.processing.review import KeyConfirmation, ManualKeyObservation

        @app.get("/api/studio/coverage")
        def coverage():
            return {"available": bool(content.coverage), "assessment": content.coverage}

        @app.put("/api/studio/questions/{question_id}/key-observation")
        def observe_manual(question_id: str, body: ManualKeyObservation):
            return content.observe_manual(question_id, body)

        @app.get("/api/studio/key-page/{page_number}")
        def key_page(page_number: int):
            import pymupdf
            from fastapi.responses import Response

            report = content.key_observations()
            if not report or page_number not in report["pages"]:
                raise HTTPException(404, "Unknown key page")
            key = source.manifest["official_key"]
            path = source.safe(key["path"])
            if digest(path) != report["sha256"] or key["sha256"] != report["sha256"]:
                raise HTTPException(409, "Key source checksum changed")
            with pymupdf.open(path) as doc:
                page = doc[page_number - 1]
                scale = min(2.5, 2200 / max(page.rect.width, page.rect.height))
                image = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
                return Response(image.tobytes("png"), media_type="image/png")

        @app.get("/api/studio/overview")
        def overview():
            return content.overview()

        @app.get("/api/studio/questions/{question_id}/key")
        def key_info(question_id: str):
            return content.key_info(question_id) | {
                "history": content.history("answer-key", question_id),
                "observation_history": content.history("key-observation", question_id),
            }

        @app.put("/api/studio/questions/{question_id}/key")
        def key_confirmation(question_id: str, body: KeyConfirmation):
            return content.confirm_key(question_id, body)

        @app.get("/api/studio/key-source")
        def key_source():
            key = source.manifest.get("official_key")
            if not key:
                raise HTTPException(404, "No key source")
            path = source.safe(key["path"])
            if digest(path) != key["sha256"]:
                raise HTTPException(409, "Key source checksum changed")
            return FileResponse(path, media_type="application/pdf", filename="official-key.pdf")

    @app.get("/api/studio/content-audit")
    def content_audit():
        assessments = {qid: content.completeness(qid) for qid in source.records}
        return {
            "method": "Unverified candidate evidence" if generic else visual_audit()["method"],
            "content_accuracy_verified": False,
            "summary": summarize_quality(assessments.values()),
            "questions": {
                qid: ({} if generic else visual_audit()["questions"][qid]) | {"assessment": value}
                for qid, value in assessments.items()
            },
        }

    @app.put("/api/studio/questions/{question_id}")
    def save(question_id: str, body: SaveReview | SaveCandidate):
        if generic != isinstance(body, SaveCandidate):
            raise ReviewError("Record type does not match this workspace")
        token = content.token(question_id)
        if body.status == "verified":
            if generic:
                validation = content.diagnostics(question_id, body.record.model_dump())
                if not validation["valid"]:
                    raise ReviewError("Unresolved candidate cannot be verified", details=validation)
            validation = validate_content(
                [content.project(question_id, body.record.model_dump())],
                content.image_root,
                official=content.official,
                source_audit=not generic,
            )
            if not validation["valid"]:
                raise ReviewError("CONTENT_STANDARD validation failed", details=validation)
            if any(
                value["status"] == "content-incomplete"
                for value in validation["content_completeness"].values()
            ):
                raise ReviewError("Source content is incomplete; save a draft", details=validation)
        result = store.save(question_id, body)
        if body.status == "verified":
            content.approve(question_id, result["revision"], token)
        return result | {"content": content.detail(question_id)}

    @app.get("/api/studio/questions/{question_id}/history")
    def audit(question_id: str):
        return {"items": store.audit(question_id)}

    @app.get("/assets/{asset:path}")
    def asset(asset: str):
        if asset not in source.assets:
            raise HTTPException(404, "Unknown image reference")
        path = source.assets[asset]
        if digest(path) != source.checksums["export/" + asset]:
            raise HTTPException(409, "Source image checksum changed")
        return FileResponse(path, media_type="image/png")

    @app.post("/api/studio/exports")
    def export(body: ExportRequest):
        if generic:
            return content.package(body.mode)
        return store.export(body.mode)

    @app.get("/api/studio/exports/{release_id}.zip")
    def download(release_id: str):
        if not re.fullmatch(r"\d{8}T\d{6}Z-[a-f0-9]{12}", release_id):
            raise HTTPException(404)
        path = store.directory / "exports" / (release_id + ".zip")
        if not path.is_file():
            raise HTTPException(404)
        return FileResponse(path, media_type="application/zip", filename=path.name)

    @app.get("/api/studio/content/{question_id}")
    def content_detail(question_id: str):
        return content.detail(question_id)

    @app.put("/api/studio/content/{question_id}")
    def content_metadata(question_id: str, body: ContentMetadata):
        content.save_metadata(question_id, body)
        return content.detail(question_id)

    @app.post("/api/studio/content/{question_id}/crops")
    def crop(question_id: str, body: CropRequest):
        return content.crop(question_id, body)

    @app.put("/api/studio/content/{question_id}/assets/{index}")
    def asset_alt(question_id: str, index: int, body: AltRequest):
        content.save_alt(question_id, index, body)
        return content.detail(question_id)

    @app.get("/content-images/{relative:path}")
    def content_image(relative: str):
        try:
            return FileResponse(content.asset_path(relative), media_type="image/png")
        except ValueError as exc:
            raise HTTPException(404, "Unsafe content image path") from exc

    @app.get("/api/studio/passages/{group_id}")
    def passage(group_id: str):
        return content.passage(group_id)

    @app.put("/api/studio/passages/{group_id}")
    def save_passage(group_id: str, body: PassageRequest):
        content.save_passage(group_id, body)
        return content.passage(group_id)

    @app.get("/api/studio/content/{question_id}/history")
    def content_history(question_id: str):
        value = content.detail(question_id)
        group = value["passage"]
        return {
            "content": content.history("question", question_id),
            "passage": content.history("passage", group["id"]) if group else [],
        }

    @app.post("/api/studio/packages")
    def content_package(body: PackageRequest):
        return content.package(body.mode)

    @app.get("/api/studio/packages/{version}.zip")
    def package_download(version: str):
        if not re.fullmatch(r"content-\d{8}T\d{6}Z-[a-f0-9]{12}", version):
            raise HTTPException(404)
        path = store.directory / "packages" / (version + ".zip")
        if not path.is_file():
            raise HTTPException(404)
        return FileResponse(path, media_type="application/zip", filename=path.name)

    static = Path(__file__).parent / "static"
    app.mount("/static", StaticFiles(directory=static), name="static")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(static / "index.html", media_type="text/html")

    return app
