"""FastAPI app: every route from ARCHITECTURE.md §5.

P0: routes serve `dev_mocks` data so the UI (Vivek) and exports (Narayan) can build
against a stable API. P5 swaps the mock bodies for pipeline / ai / export calls;
paths, status codes and response models stay the same.

Run:  cd backend && uvicorn app.main:app --reload --port 8000
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, Response

from . import dev_mocks, mock_files
from .config import SAMPLES_DIR, get_settings
from .schemas import (AnswersIn, ArtworkModel, Brief, BriefRow, Evidence, JobStatus, RowPatch,
                      VerifyReport)
from .store import Job, store

log = logging.getLogger("revbrief")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(title="RevBrief AI", version="0.1.0-p0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])

ANALYZE_STEPS = [("parsing", 10, "Reading artwork"), ("reading_email", 25, "Understanding the email"),
                 ("locating", 40, "Locating changes on artwork"), ("ripple", 55, "Applying rules"),
                 ("inferring", 70, "Finding hidden impacts"), ("checking", 85, "Checking evidence"),
                 ("questions", 95, "Checking for conflicts & missing info")]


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
    store.set_artwork(job.job_id, dev_mocks.mock_artwork(job.job_id))  # P2/P5: extract_artwork()
    return job


# ---------- routes ----------
@app.get("/api/health")
def health() -> dict:
    s = get_settings()
    return {"ok": True, "mock_ai": s.mock_ai, "llm_provider": s.llm_provider, "mode": "p0-mock"}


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
    """One-click demo from samples/ (P1). Falls back to placeholders until samples exist."""
    art, email, spec = (SAMPLES_DIR / n for n in ("artwork_480g.pdf", "email.txt", "spec_sheet.xlsx"))
    job = _new_job(email.read_text(encoding="utf-8") if email.exists() else dev_mocks.MOCK_EMAIL,
                   art.read_bytes() if art.exists() else mock_files.placeholder_pdf_bytes(),
                   "artwork_480g.pdf", spec.read_bytes() if spec.exists() else None)
    return {"job_id": job.job_id}


@app.post("/api/jobs/{job_id}/analyze", response_model=Brief)
def analyze(job_id: str) -> Brief:
    job = _job(job_id)
    for step, progress, message in ANALYZE_STEPS:  # P5: pipeline.run_analysis(job_id)
        store.set_status(job_id, step, progress, message)
    brief = dev_mocks.mock_brief(job_id)
    store.set_brief(job_id, brief)
    store.set_status(job_id, "done", 100, f"Found {len(brief.rows)} rows, {len(brief.questions)} questions")
    store.add_audit(job_id, "ai", "analysis_done", detail="mock brief")
    return brief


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
    job = _job(job_id)
    if job.artwork is None or all(p.page != page for p in job.artwork.pages):
        raise HTTPException(404, f"Page {page} not found")
    path = job.pages_dir / f"{page}.png"
    if not path.exists():
        mock_files.render_mock_page(job.artwork, page, path)  # P2: parsing.render
    return FileResponse(path, media_type="image/png")


@app.get("/api/jobs/{job_id}/brief", response_model=Brief)
def get_brief(job_id: str) -> Brief:
    return _brief(_job(job_id))


@app.post("/api/jobs/{job_id}/answers", response_model=Brief)
def answers(job_id: str, body: AnswersIn) -> Brief:
    """P0 stand-in for ai.answers.apply_answers (P5 wires the real one + guard)."""
    job = _job(job_id)
    brief = _brief(job)
    questions = {q.id: q for q in brief.questions}
    unknown = [a.question_id for a in body.answers if a.question_id not in questions]
    if unknown:
        raise HTTPException(400, f"Unknown question id(s): {', '.join(unknown)}")
    rows = {r.id: r for r in brief.rows}
    for item in body.answers:
        q = questions[item.question_id]
        q.answer = item.answer
        store.add_audit(job_id, "user", "answer", detail=f"{q.id}: {item.answer}")
        for rid in q.related_row_ids:
            row = rows.get(rid)
            if row is None:
                continue
            row.evidence.append(Evidence(kind="user_answer", text=item.answer, ref=q.id))
            if row.needs_input:
                row.new_value, row.needs_input = item.answer, False
                row.source_type, row.source_ref = "user_answer", f"{q.id} answer"
            store.add_audit(job_id, "user", "row_updated_by_answer", row_id=rid, detail=q.id)
    return brief


@app.patch("/api/jobs/{job_id}/rows/{row_id}", response_model=BriefRow)
def patch_row(job_id: str, row_id: str, patch: RowPatch) -> BriefRow:
    job = _job(job_id)
    brief = _brief(job)
    if brief.finalized:
        raise HTTPException(409, "Brief is finalized; rows can no longer change.")
    row = next((r for r in brief.rows if r.id == row_id), None)
    if row is None:
        raise HTTPException(404, f"Row {row_id} not found")
    if patch.new_value is not None:
        row.new_value, row.needs_input, row.status = patch.new_value, False, "edited"
        if "edited by user" not in row.source_ref:
            row.source_ref = f"{row.source_ref} · edited by user"
    elif patch.status is not None:
        row.status = patch.status
    if patch.user_note is not None:
        row.user_note = patch.user_note
    store.add_audit(job_id, "user", f"row_{row.status}", row_id=row_id,
                    detail=patch.model_dump_json(exclude_none=True))
    return row


@app.post("/api/jobs/{job_id}/finalize", response_model=Brief)
def finalize(job_id: str) -> Brief:
    job = _job(job_id)
    brief = _brief(job)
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
    if fmt not in mock_files.EXPORT_FORMATS:
        raise HTTPException(400, f"Unknown format '{fmt}'. Use one of: "
                                 f"{', '.join(sorted(mock_files.EXPORT_FORMATS))}")
    job = _job(job_id)
    brief = _brief(job)
    if fmt == "json":
        return Response(brief.model_dump_json(indent=2), media_type="application/json",
                        headers={"Content-Disposition": f'attachment; filename="brief_{job_id}.json"'})
    if fmt == "email":
        return PlainTextResponse(mock_files.mock_agency_email(brief))
    ext = "xlsx" if fmt == "xlsx" else "pdf"
    name = {"pdf": "brief", "xlsx": "brief", "annotated": "annotated_artwork"}[fmt]
    path = mock_files.render_mock_export(brief, job.artwork, fmt, job.exports_dir / f"{name}.{ext}")
    media = ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
             if ext == "xlsx" else "application/pdf")
    return FileResponse(path, media_type=media, filename=f"{name}_{job_id}.{ext}")


@app.post("/api/jobs/{job_id}/verify", response_model=VerifyReport)
async def verify(job_id: str, artwork: UploadFile = File(...)) -> VerifyReport:
    job = _job(job_id)
    brief = _brief(job)
    pdf = await _read_pdf(artwork, "Revised artwork")
    (job.job_dir / "revised.pdf").write_bytes(pdf)
    return dev_mocks.mock_verify_report(brief)  # stretch: verify.diff.verify_revision
