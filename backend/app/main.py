"""FastAPI app: every route from ARCHITECTURE.md §5, wired to the real pipeline (P5).

Run:  cd backend && uvicorn app.main:app --reload --port 8000
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, Response

from . import pipeline
from .ai.answers import apply_answers
from .ai.guard import verify_rows
from .config import SAMPLES_DIR, get_settings
from .export.agency_email import render_agency_email
from .export.annotate import annotate_artwork
from .export.brief_pdf import render_brief_pdf
from .export.brief_xlsx import render_brief_xlsx
from .parsing.pdf_extract import extract_artwork
from .schemas import AnswersIn, ArtworkModel, Brief, BriefRow, JobStatus, RowPatch, VerifyReport
from .store import Job, store
from .verify.diff import verify_revision

log = logging.getLogger("revbrief")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(title="RevBrief AI", version="0.5.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])

EXPORT_FORMATS = ("pdf", "xlsx", "annotated", "json", "email")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


# ---------- helpers ----------
def _job(job_id: str) -> Job:
    job = store.get(job_id)
    if job is None:
        raise HTTPException(404, f"Job {job_id} not found")
    return job


def _brief(job: Job) -> Brief:
    if job.brief is None:
        raise HTTPException(404, "Brief not ready. Call POST /api/jobs/{id}/analyze first.")
    return job.brief


def _open_brief(job: Job) -> Brief:
    brief = _brief(job)
    if brief.finalized:
        raise HTTPException(409, "Brief is finalized; it can no longer change.")
    return brief


async def _read_pdf(upload: UploadFile, what: str = "Artwork") -> bytes:
    data = await upload.read()
    if not data.startswith(b"%PDF"):
        raise HTTPException(400, f"{what} must be a PDF file.")
    return data


async def _read_xlsx(upload: UploadFile | None) -> bytes | None:
    if upload is None or not upload.filename:
        return None
    data = await upload.read()
    if not data:
        return None
    if not (upload.filename.lower().endswith(".xlsx") and data.startswith(b"PK")):
        raise HTTPException(400, "Spec sheet must be an .xlsx file.")
    return data


def _new_job(email_text: str, artwork: bytes, name: str, spec: bytes | None) -> Job:
    job = store.create_job(email_text, artwork, name, spec)
    try:
        pipeline.prepare_artwork(job.job_id)
    except ValueError as exc:
        store.drop(job.job_id)
        log.warning("upload %s: unreadable PDF: %s", job.job_id, exc)
        raise HTTPException(400, "Could not read the artwork PDF. Please export it again.") from exc
    return job


# ---------- routes ----------
@app.get("/api/health")
def health() -> dict:
    s = get_settings()
    return {"ok": True, "mock_ai": s.mock_ai, "llm_provider": s.llm_provider, "llm_key": s.has_llm_key}


@app.post("/api/jobs")
async def create_job(artwork: UploadFile = File(...), email_text: str = Form(""),
                     spec: UploadFile | None = File(None)) -> dict:
    pdf = await _read_pdf(artwork)
    if not email_text.strip():
        raise HTTPException(400, "Please paste the change-request email.")
    job = _new_job(email_text, pdf, artwork.filename or "artwork.pdf", await _read_xlsx(spec))
    return {"job_id": job.job_id}


@app.post("/api/demo")
def demo() -> dict:
    """One-click demo with the files in samples/."""
    art, email, spec = (SAMPLES_DIR / n for n in ("artwork_480g.pdf", "email.txt", "spec_sheet.xlsx"))
    if not (art.exists() and email.exists()):
        raise HTTPException(404, "Sample files are missing (samples/artwork_480g.pdf, samples/email.txt).")
    job = _new_job(email.read_text(encoding="utf-8"), art.read_bytes(), art.name,
                   spec.read_bytes() if spec.exists() else None)
    return {"job_id": job.job_id}


@app.post("/api/jobs/{job_id}/analyze", response_model=Brief)
def analyze(job_id: str) -> Brief:
    job = _job(job_id)
    if job.brief is not None and job.brief.finalized:
        raise HTTPException(409, "Brief is finalized; start a new job to analyse again.")
    return pipeline.run_analysis(job_id)


@app.get("/api/jobs/{job_id}/status", response_model=JobStatus)
def status(job_id: str) -> JobStatus:
    return _job(job_id).status


@app.get("/api/jobs/{job_id}/artwork", response_model=ArtworkModel)
def artwork(job_id: str) -> ArtworkModel:
    job = _job(job_id)
    if job.artwork is None:
        raise HTTPException(404, "Artwork not parsed yet.")
    return job.artwork


@app.get("/api/jobs/{job_id}/pages/{page}.png")
def page_png(job_id: str, page: int) -> FileResponse:
    path = _job(job_id).pages_dir / f"{page}.png"
    if page < 0 or not path.exists():
        raise HTTPException(404, f"Page {page} not found")
    return FileResponse(path, media_type="image/png")


@app.get("/api/jobs/{job_id}/brief", response_model=Brief)
def get_brief(job_id: str) -> Brief:
    return _brief(_job(job_id))


@app.post("/api/jobs/{job_id}/answers", response_model=Brief)
def answers(job_id: str, body: AnswersIn) -> Brief:
    job = _job(job_id)
    before = {r.id: r for r in _open_brief(job).rows}
    try:
        brief = apply_answers(job.brief, body.answers)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if job.artwork is not None:
        brief.rows = verify_rows(brief.rows, job.artwork)
    pipeline.refresh_warnings(job, brief)
    store.set_brief(job_id, brief)
    for item in body.answers:
        store.add_audit(job_id, "user", "answer", detail=f"{item.question_id}: {item.answer}")
    for r in brief.rows:
        if r.id not in before or before[r.id] != r:
            store.add_audit(job_id, "user", "row_updated_by_answer" if r.id in before else "row_added_by_answer",
                            row_id=r.id, detail=r.source_ref)
    return brief


@app.patch("/api/jobs/{job_id}/rows/{row_id}", response_model=BriefRow)
def patch_row(job_id: str, row_id: str, patch: RowPatch) -> BriefRow:
    job = _job(job_id)
    brief = _open_brief(job)
    row = next((r for r in brief.rows if r.id == row_id), None)
    if row is None:
        raise HTTPException(404, f"Row {row_id} not found")
    if patch.new_value is not None:
        row.new_value, row.needs_input, row.status = patch.new_value, False, "edited"
        row.evidence.append(pipeline.user_edit_evidence(patch.new_value))
        if "edited by user" not in row.source_ref:
            row.source_ref = f"{row.source_ref} · edited by user"
    elif patch.status is not None:
        row.status = patch.status
    if patch.user_note is not None:
        row.user_note = patch.user_note
    pipeline.refresh_warnings(job, brief)
    store.add_audit(job_id, "user", f"row_{row.status}", row_id=row_id,
                    detail=patch.model_dump_json(exclude_none=True))
    return row


@app.post("/api/jobs/{job_id}/finalize", response_model=Brief)
def finalize(job_id: str) -> Brief:
    job = _job(job_id)
    brief = _open_brief(job)
    pending = [r.id for r in brief.rows if r.status == "pending"]
    open_q = [q.id for q in brief.questions if q.blocking and not q.answer]
    if pending or open_q:
        raise HTTPException(409, {"message": "Decide every row and answer blocking questions first.",
                                  "pending_rows": pending, "unanswered_questions": open_q})
    brief.finalized = True
    store.add_audit(job_id, "user", "finalized")
    return brief


@app.get("/api/jobs/{job_id}/export/{fmt}")
def export(job_id: str, fmt: str):
    if fmt not in EXPORT_FORMATS:
        raise HTTPException(400, f"Unknown format '{fmt}'. Use one of: {', '.join(EXPORT_FORMATS)}")
    job = _job(job_id)
    brief = _brief(job)
    if fmt == "json":
        return Response(brief.model_dump_json(indent=2), media_type="application/json",
                        headers={"Content-Disposition": f'attachment; filename="brief_{job_id}.json"'})
    if fmt == "email":
        return PlainTextResponse(render_agency_email(brief))
    out = job.exports_dir
    try:
        if fmt == "xlsx":
            path, media, name = render_brief_xlsx(brief, str(out / "brief.xlsx")), XLSX, "brief.xlsx"
        elif fmt == "pdf":
            path = render_brief_pdf(brief, job.artwork, str(out / "brief.pdf"), pdf_path=str(job.artwork_path))
            media, name = "application/pdf", "brief.pdf"
        else:
            path = annotate_artwork(str(job.artwork_path), brief, str(out / "annotated_artwork.pdf"))
            media, name = "application/pdf", "annotated_artwork.pdf"
    except Exception as exc:
        log.exception("export %s failed", fmt)
        raise HTTPException(500, f"Export '{fmt}' failed. Please try again; details are in the server log.") from exc
    stem, ext = name.rsplit(".", 1)
    return FileResponse(path, media_type=media, filename=f"{stem}_{job_id}.{ext}")


@app.post("/api/jobs/{job_id}/verify", response_model=VerifyReport)
async def verify(job_id: str, artwork: UploadFile = File(...)) -> VerifyReport:
    job = _job(job_id)
    brief = _brief(job)
    pdf = await _read_pdf(artwork, "Revised artwork")
    rev_dir = job.job_dir / "revised"
    rev_dir.mkdir(parents=True, exist_ok=True)
    (rev_dir / "revised.pdf").write_bytes(pdf)
    try:
        revised = extract_artwork(str(rev_dir / "revised.pdf"), f"{job_id}-rev", str(rev_dir))
    except ValueError as exc:
        log.warning("verify %s: unreadable PDF: %s", job_id, exc)
        raise HTTPException(400, "Could not read the revised PDF. Please export it again.") from exc
    store.add_audit(job_id, "user", "verify", detail=artwork.filename or "revised.pdf")
    return verify_revision(brief, job.artwork, revised)
