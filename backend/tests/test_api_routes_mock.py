"""P0 gate: every route in ARCHITECTURE.md §5 returns the documented status code and
a body that validates against its schema. Runs against the dev_mocks-backed API."""
from __future__ import annotations

import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app import dev_mocks, mock_files
from app.main import app
from app.schemas import ArtworkModel, Brief, BriefRow, JobStatus, VerifyReport
from app.store import store

PDF = mock_files.placeholder_pdf_bytes()
REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    store.clear()
    with TestClient(app) as c:
        yield c
    store.clear()


def _create(api, email=dev_mocks.MOCK_EMAIL, spec: bytes | None = None) -> str:
    files = {"artwork": ("artwork.pdf", PDF, "application/pdf")}
    if spec is not None:
        files["spec"] = ("spec.xlsx", spec, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    r = api.post("/api/jobs", files=files, data={"email_text": email})
    assert r.status_code == 200, r.text
    return r.json()["job_id"]


def _analyzed(api) -> str:
    job_id = _create(api)
    assert api.post(f"/api/jobs/{job_id}/analyze").status_code == 200
    return job_id


# ---------- schemas / mocks ----------
def test_schemas_star_import_and_roundtrip():
    ns: dict = {}
    exec("from app.schemas import *", ns)
    assert {"Brief", "BriefRow", "ArtworkModel", "VerifyReport"} <= ns.keys()
    brief = dev_mocks.mock_brief()
    assert Brief(**brief.model_dump()) == brief
    assert Brief.model_validate_json(brief.model_dump_json()) == brief
    art = dev_mocks.mock_artwork()
    assert ArtworkModel(**art.model_dump()) == art


def test_mock_brief_shape_and_consistency():
    brief, art = dev_mocks.mock_brief("j1"), dev_mocks.mock_artwork("j1")
    assert (len(brief.rows), len(brief.questions), len(brief.do_not_change), len(brief.warnings)) == (12, 5, 6, 2)
    assert [r.id for r in brief.rows] == [f"R{i}" for i in range(1, 13)]
    for c in brief.changes:                       # golden rule: quotes are verbatim
        assert c.email_quote in dev_mocks.MOCK_EMAIL
    texts = {b.text for b in art.blocks}
    row_ids, q_ids = {r.id for r in brief.rows}, {q.id for q in brief.questions}
    for r in brief.rows:
        assert set(r.question_ids) <= q_ids
        if r.new_value is None:
            assert r.needs_input                   # golden rule: unknown → needs_input
        for b in r.bboxes:
            assert 0 <= b.x0 < b.x1 <= art.pages[0].width and 0 <= b.y0 < b.y1 <= art.pages[0].height
        for ev in r.evidence:
            if ev.kind == "artwork":
                assert ev.text in texts
    for q in brief.questions:
        assert set(q.related_row_ids) <= row_ids and q.why
    assert {r.source_type for r in brief.rows} >= {"email", "inferred"}
    assert any(not r.verified_on_artwork for r in brief.rows)


def test_mock_bad_input_rejected_by_schema():
    data = dev_mocks.mock_brief().model_dump()
    data["rows"][0]["confidence"] = 1.5
    with pytest.raises(ValueError):
        Brief(**data)


# ---------- create / demo ----------
def test_create_job_with_and_without_spec(api):
    assert _create(api)
    wb = io.BytesIO()
    from openpyxl import Workbook
    Workbook().save(wb)
    job_id = _create(api, spec=wb.getvalue())
    assert store.get(job_id).spec_path.exists()


@pytest.mark.parametrize("files,data,code", [
    ({"artwork": ("a.txt", b"hello", "text/plain")}, {"email_text": "x" * 30}, 400),
    ({"artwork": ("a.pdf", PDF, "application/pdf")}, {"email_text": "   "}, 400),
    ({"artwork": ("a.pdf", PDF, "application/pdf"),
      "spec": ("s.csv", b"a,b", "text/csv")}, {"email_text": "x" * 30}, 400),
    ({}, {"email_text": "x" * 30}, 422),
])
def test_create_job_bad_input(api, files, data, code):
    assert api.post("/api/jobs", files=files or None, data=data).status_code == code


def test_demo_creates_job(api):
    r = api.post("/api/demo")
    assert r.status_code == 200
    assert store.get(r.json()["job_id"]) is not None


# ---------- analyze / status / artwork / pages / brief ----------
def test_status_before_and_after_analyze(api):
    job_id = _create(api)
    s = JobStatus(**api.get(f"/api/jobs/{job_id}/status").json())
    assert s.progress == 0
    assert api.get(f"/api/jobs/{job_id}/brief").status_code == 404
    brief = Brief(**api.post(f"/api/jobs/{job_id}/analyze").json())
    assert brief.job_id == job_id
    s = JobStatus(**api.get(f"/api/jobs/{job_id}/status").json())
    assert (s.step, s.progress) == ("done", 100)
    assert Brief(**api.get(f"/api/jobs/{job_id}/brief").json()) == brief


def test_artwork_and_page_png(api):
    job_id = _create(api)
    art = ArtworkModel(**api.get(f"/api/jobs/{job_id}/artwork").json())
    assert art.job_id == job_id and art.blocks and art.elements
    r = api.get(art.pages[0].image_url)
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert r.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert api.get(f"/api/jobs/{job_id}/pages/7.png").status_code == 404


@pytest.mark.parametrize("method,path", [
    ("post", "/analyze"), ("get", "/status"), ("get", "/artwork"), ("get", "/pages/0.png"),
    ("get", "/brief"), ("post", "/finalize"), ("get", "/export/json"),
])
def test_unknown_job_is_404(api, method, path):
    assert getattr(api, method)(f"/api/jobs/nope{path}").status_code == 404


# ---------- answers / patch / finalize ----------
def test_answers_fill_linked_rows(api):
    job_id = _analyzed(api)
    r = api.post(f"/api/jobs/{job_id}/answers",
                 json={"answers": [{"question_id": "Q1", "answer": "Leave as TBD placeholder"}]})
    brief = Brief(**r.json())
    q1 = next(q for q in brief.questions if q.id == "Q1")
    r4 = next(r for r in brief.rows if r.id == "R4")
    assert q1.answer == "Leave as TBD placeholder"
    assert (r4.source_type, r4.needs_input, r4.new_value) == ("user_answer", False, "Leave as TBD placeholder")
    bad = api.post(f"/api/jobs/{job_id}/answers", json={"answers": [{"question_id": "Q99", "answer": "x"}]})
    assert bad.status_code == 400
    assert api.post(f"/api/jobs/{job_id}/answers", json={"wrong": 1}).status_code == 422


def test_patch_row_accept_edit_reject(api):
    job_id = _analyzed(api)
    url = f"/api/jobs/{job_id}/rows"
    assert BriefRow(**api.patch(f"{url}/R2", json={"status": "accepted"}).json()).status == "accepted"
    edited = BriefRow(**api.patch(f"{url}/R7", json={"new_value": "Sweetened with date syrup",
                                                      "user_note": "per marketing"}).json())
    assert (edited.status, edited.needs_input, edited.user_note) == ("edited", False, "per marketing")
    assert "edited by user" in edited.source_ref
    assert api.patch(f"{url}/R12", json={"status": "rejected"}).json()["status"] == "rejected"
    assert api.patch(f"{url}/R99", json={"status": "accepted"}).status_code == 404
    assert api.patch(f"{url}/R1", json={"status": "maybe"}).status_code == 422
    assert [e.row_id for e in store.get(job_id).audit if e.row_id == "R7"] == ["R7"]


def test_finalize_409_then_200(api):
    job_id = _analyzed(api)
    r = api.post(f"/api/jobs/{job_id}/finalize")
    assert r.status_code == 409
    assert "R2" in r.json()["detail"]["pending_rows"]
    brief = Brief(**api.get(f"/api/jobs/{job_id}/brief").json())
    answers = [{"question_id": q.id, "answer": q.options[0]} for q in brief.questions if q.blocking]
    api.post(f"/api/jobs/{job_id}/answers", json={"answers": answers})
    for row in brief.rows:
        api.patch(f"/api/jobs/{job_id}/rows/{row.id}", json={"status": "accepted"})
    r = api.post(f"/api/jobs/{job_id}/finalize")
    assert r.status_code == 200 and Brief(**r.json()).finalized
    assert api.patch(f"/api/jobs/{job_id}/rows/R1", json={"status": "rejected"}).status_code == 409


# ---------- exports / verify ----------
def test_exports(api):
    job_id = _analyzed(api)
    base = f"/api/jobs/{job_id}/export"
    pdf = api.get(f"{base}/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    ann = api.get(f"{base}/annotated")
    assert ann.status_code == 200 and ann.content.startswith(b"%PDF")
    xl = api.get(f"{base}/xlsx")
    assert xl.status_code == 200
    assert len(load_workbook(io.BytesIO(xl.content)).sheetnames) == 4
    js = api.get(f"{base}/json")
    assert js.status_code == 200 and Brief(**json.loads(js.content)).job_id == job_id
    em = api.get(f"{base}/email")
    assert em.status_code == 200 and "R1." in em.text
    assert api.get(f"{base}/docx").status_code == 400


def test_export_before_analyze_is_404(api):
    assert api.get(f"/api/jobs/{_create(api)}/export/pdf").status_code == 404


def test_verify(api):
    job_id = _analyzed(api)
    url = f"/api/jobs/{job_id}/verify"
    rep = VerifyReport(**api.post(url, files={"artwork": ("rev.pdf", PDF, "application/pdf")}).json())
    assert rep.job_id == job_id and rep.results
    assert api.post(url, files={"artwork": ("rev.png", b"\x89PNG", "image/png")}).status_code == 400


# ---------- repo hygiene ----------
def test_env_is_gitignored():
    lines = {l.strip() for l in (REPO_ROOT / ".gitignore").read_text().splitlines()}
    assert ".env" in lines and "backend/data/" in lines
