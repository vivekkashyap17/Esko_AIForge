"""Every route's error paths and status codes (real routes, P5). Also checks that
dev_mocks stays schema-valid (Narayan's and Vivek's fixtures still use it)."""
from __future__ import annotations

import pymupdf
import pytest

from app import dev_mocks
from app.schemas import ArtworkModel, Brief


def _pdf() -> bytes:
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "NET WT 480g")
    data = doc.tobytes()
    doc.close()
    return data


def _create(client, email="Please change 480 g to 600 g on the pack.") -> str:
    r = client.post("/api/jobs", files={"artwork": ("a.pdf", _pdf(), "application/pdf")}, data={"email_text": email})
    assert r.status_code == 200, r.text
    return r.json()["job_id"]


def test_health(client):
    body = client.get("/api/health").json()
    assert body["ok"] and body["mock_ai"] is True


@pytest.mark.parametrize("files,data,code", [
    ({"artwork": ("a.txt", b"hello", "text/plain")}, {"email_text": "x" * 30}, 400),
    ({"artwork": ("a.pdf", b"%PDF-1.4 broken garbage", "application/pdf")}, {"email_text": "x" * 30}, 400),
    ({"artwork": ("a.pdf", _pdf(), "application/pdf")}, {"email_text": "   "}, 400),
    ({"artwork": ("a.pdf", _pdf(), "application/pdf"), "spec": ("s.csv", b"a,b", "text/csv")},
     {"email_text": "x" * 30}, 400),
    ({}, {"email_text": "x" * 30}, 422),
])
def test_create_job_bad_input(client, files, data, code):
    r = client.post("/api/jobs", files=files or None, data=data)
    assert r.status_code == code
    if code == 400:
        assert r.json()["detail"]


def test_routes_before_analyze(client):
    job_id = _create(client)
    assert ArtworkModel(**client.get(f"/api/jobs/{job_id}/artwork").json()).blocks[0].text == "NET WT 480g"
    assert client.get(f"/api/jobs/{job_id}/pages/0.png").status_code == 200
    assert client.get(f"/api/jobs/{job_id}/pages/3.png").status_code == 404
    for path in ("/brief", "/export/pdf"):
        assert client.get(f"/api/jobs/{job_id}{path}").status_code == 404
    assert client.post(f"/api/jobs/{job_id}/finalize").status_code == 404


@pytest.mark.parametrize("method,path", [
    ("post", "/analyze"), ("get", "/status"), ("get", "/artwork"), ("get", "/pages/0.png"),
    ("get", "/brief"), ("post", "/finalize"), ("get", "/export/json"),
])
def test_unknown_job_is_404(client, method, path):
    assert getattr(client, method)(f"/api/jobs/nope{path}").status_code == 404


def test_analyze_answers_patch_errors(client):
    job_id = _create(client)
    brief = Brief(**client.post(f"/api/jobs/{job_id}/analyze").json())
    assert brief.job_id == job_id
    url = f"/api/jobs/{job_id}"
    assert client.post(f"{url}/answers", json={"answers": [{"question_id": "Q99", "answer": "x"}]}).status_code == 400
    assert client.post(f"{url}/answers", json={"wrong": 1}).status_code == 422
    assert client.patch(f"{url}/rows/R99", json={"status": "accepted"}).status_code == 404
    assert client.patch(f"{url}/rows/R1", json={"status": "maybe"}).status_code == 422
    assert client.get(f"{url}/export/docx").status_code == 400
    assert client.post(f"{url}/verify", files={"artwork": ("r.png", b"\x89PNG", "image/png")}).status_code == 400


def test_dev_mocks_still_valid():
    brief = dev_mocks.mock_brief()
    assert Brief(**brief.model_dump()) == brief
    assert all(c.email_quote in dev_mocks.MOCK_EMAIL for c in brief.changes)
    assert ArtworkModel(**dev_mocks.mock_artwork().model_dump()).blocks


# ---------- P8 regression: BUG-05 (no server paths in error messages) ----------
BROKEN = b"%PDF-1.7 this is not really a pdf"


def _no_internals(detail: str) -> None:
    assert "/" not in detail and "\\" not in detail and "jobs" not in detail and "Failed to open" not in detail


def test_bug05_broken_pdf_upload_message_has_no_path(client):
    r = client.post("/api/jobs", files={"artwork": ("broken.pdf", BROKEN, "application/pdf")},
                    data={"email_text": "x" * 30})
    assert r.status_code == 400
    assert r.json()["detail"] == "Could not read the artwork PDF. Please export it again."
    _no_internals(r.json()["detail"])


def test_bug05_broken_revised_pdf_message_has_no_path(client):
    job_id = _create(client)
    client.post(f"/api/jobs/{job_id}/analyze")
    r = client.post(f"/api/jobs/{job_id}/verify", files={"artwork": ("rev.pdf", BROKEN, "application/pdf")})
    assert r.status_code == 400
    assert r.json()["detail"] == "Could not read the revised PDF. Please export it again."
