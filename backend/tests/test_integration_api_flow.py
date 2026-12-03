"""P5 gate: /demo → /analyze → /answers → PATCH rows → /finalize (409 then 200)
→ /export/{pdf,xlsx,annotated,json,email} → /verify, all with MOCK_AI=1."""
from __future__ import annotations

import io
import json

import pymupdf
from openpyxl import load_workbook

from app.schemas import ArtworkModel, Brief, BriefRow, JobStatus, VerifyReport
from app.store import store


def _revised_pdf(src, old: str, new: str) -> bytes:
    """Copy of the artwork with one text replaced (what the agency would send back)."""
    doc = pymupdf.open(src)
    page = doc[0]
    for rect in page.search_for(old):
        page.add_redact_annot(rect, text=new, fontsize=10)
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
    data = doc.tobytes()
    doc.close()
    return data


def test_full_flow(client, sample_pdf):
    job_id = client.post("/api/demo").json()["job_id"]
    base = f"/api/jobs/{job_id}"

    art = ArtworkModel(**client.get(f"{base}/artwork").json())          # parsed at upload
    assert art.blocks and art.pages
    png = client.get(art.pages[0].image_url)
    assert png.status_code == 200 and png.content[:4] == b"\x89PNG"

    brief = Brief(**client.post(f"{base}/analyze").json())
    assert JobStatus(**client.get(f"{base}/status").json()).step == "done"
    assert len(brief.changes) == 5 and brief.rows and brief.questions
    assert ArtworkModel(**client.get(f"{base}/artwork").json()).elements          # labelled now

    # finalize is blocked first
    r = client.post(f"{base}/finalize")
    assert r.status_code == 409 and r.json()["detail"]["pending_rows"]

    # answer every blocking question with its first option
    answers = [{"question_id": q.id, "answer": q.options[0] if q.options else "TBD"}
               for q in brief.questions if q.blocking]
    r = client.post(f"{base}/answers", json={"answers": answers})
    assert r.status_code == 200, r.text
    brief = Brief(**r.json())
    assert all(q.answer for q in brief.questions if q.blocking)
    assert any(row.source_type == "user_answer" for row in brief.rows)

    # accept / edit / reject
    rows = brief.rows
    edited = BriefRow(**client.patch(f"{base}/rows/{rows[0].id}",
                                     json={"new_value": "600g", "user_note": "checked"}).json())
    assert edited.status == "edited" and "edited by user" in edited.source_ref
    assert client.patch(f"{base}/rows/{rows[-1].id}", json={"status": "rejected"}).json()["status"] == "rejected"
    for row in rows[1:-1]:
        assert client.patch(f"{base}/rows/{row.id}", json={"status": "accepted"}).status_code == 200
    # survives a re-fetch (what a page refresh does)
    again = Brief(**client.get(f"{base}/brief").json())
    assert [r.status for r in again.rows] == ["edited"] + ["accepted"] * (len(rows) - 2) + ["rejected"]

    final = client.post(f"{base}/finalize")
    assert final.status_code == 200 and Brief(**final.json()).finalized
    assert client.patch(f"{base}/rows/{rows[1].id}", json={"status": "rejected"}).status_code == 409
    assert client.post(f"{base}/answers", json={"answers": answers}).status_code == 409

    # exports
    pdf = client.get(f"{base}/export/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    ann = client.get(f"{base}/export/annotated")
    with pymupdf.open(stream=ann.content, filetype="pdf") as doc, pymupdf.open(sample_pdf) as orig:
        assert doc.page_count == orig.page_count + 1                      # legend page
    xl = client.get(f"{base}/export/xlsx")
    assert len(load_workbook(io.BytesIO(xl.content)).sheetnames) == 4
    js = client.get(f"{base}/export/json")
    assert Brief(**json.loads(js.content)).finalized
    email = client.get(f"{base}/export/email").text
    assert email.startswith("Subject:") and "600g" in email

    # verify: the agency applied the weight change only
    rep = VerifyReport(**client.post(f"{base}/verify", files={
        "artwork": ("rev.pdf", _revised_pdf(sample_pdf, "480g", "600g"), "application/pdf")}).json())
    by_id = {r.row_id: r.status for r in rep.results}
    assert by_id[rows[0].id] == "applied"
    assert "not_applied" in by_id.values()

    actions = [e.action for e in store.get(job_id).audit]
    assert {"job_created", "row_created", "answer", "row_edited", "row_rejected", "finalized", "verify"} <= set(actions)


def test_upload_flow_without_spec(client, sample_pdf, sample_email):
    r = client.post("/api/jobs", files={"artwork": ("a.pdf", sample_pdf.read_bytes(), "application/pdf")},
                    data={"email_text": sample_email})
    assert r.status_code == 200
    brief = Brief(**client.post(f"/api/jobs/{r.json()['job_id']}/analyze").json())
    assert brief.rows and not any(w.startswith("Spec sheet") for w in brief.warnings)
