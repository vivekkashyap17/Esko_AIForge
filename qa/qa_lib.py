"""Shared helpers for qa/qa_api_checks.py: API client, result table, brief lookups."""
from __future__ import annotations

import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"
RESULTS: list[tuple[str, str, str]] = []


def check(cid: str, ok: bool, detail: str = "", bug: str = "") -> bool:
    status = "PASS" if ok else ("FAIL " + bug if bug else "FAIL")
    RESULTS.append((cid, status, detail))
    print(f"{cid:5} {status:13} {detail}")
    return ok


class Api:
    def __init__(self, base: str):
        self.c = httpx.Client(base_url=base.rstrip("/") + "/api", timeout=180)

    def demo(self) -> str:
        return self.c.post("/demo").raise_for_status().json()["job_id"]

    def job(self, email: str, pdf: bytes | None = None, spec: bytes | None = None, name="artwork.pdf"):
        files = {"artwork": (name, pdf if pdf is not None else (SAMPLES / "artwork_480g.pdf").read_bytes(), "application/pdf")}
        if spec is not None:
            files["spec"] = ("spec_sheet.xlsx", spec, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        return self.c.post("/jobs", data={"email_text": email}, files=files)

    def analyze(self, jid: str) -> dict:
        return self.c.post(f"/jobs/{jid}/analyze").raise_for_status().json()

    def answers(self, jid: str, pairs: dict) -> dict:
        body = {"answers": [{"question_id": q, "answer": a} for q, a in pairs.items()]}
        return self.c.post(f"/jobs/{jid}/answers", json=body).raise_for_status().json()

    def patch(self, jid: str, rid: str, **patch) -> dict:
        return self.c.patch(f"/jobs/{jid}/rows/{rid}", json=patch).raise_for_status().json()

    def get(self, path: str):
        return self.c.get(path)


def row(brief, pred):  # first row matching pred
    return next((r for r in brief["rows"] if pred(r)), None)


def q_like(brief, *words):
    return next((q for q in brief["questions"] if all(w.lower() in q["text"].lower() for w in words)), None)


def fresh_demo(api: Api):
    jid = api.demo()
    t0 = time.time()
    brief = api.analyze(jid)
    return jid, brief, time.time() - t0
