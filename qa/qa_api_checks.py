"""P7 QA: API-level checks for TEST.md §6 against a RUNNING backend (owner: Vivek).

Covers the checklist lines that can be checked from data: A2–A11, B5/B6 data, C1–C4 file
content, D2–D6, D8, F1, plus the P8 re-test checks in qa_p8_checks.py (P8a–P8e). Browser lines (B1–B4, B7, E1–E3) are covered by
`cd frontend && npm run smoke -- --live`. Files are saved to --out for opening by hand.

    cd backend && uvicorn app.main:app --port 8000          # MOCK_AI=1 or a real key
    cd backend && python ../qa/qa_api_checks.py --out /tmp/qa-out
Exit code 1 if any check FAILS. A FAIL with a BUG id is a known open bug (qa/BUGS.md).
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
from pathlib import Path

import openpyxl
import pymupdf
from pypdf import PdfReader

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qa_lib import RESULTS, SAMPLES, Api, check, fresh_demo, q_like, row  # noqa: E402
from qa_p8_checks import section_p8  # noqa: E402

# ---------------- A: happy path ----------------
def section_a(api: Api, email: str):
    jid, b, secs = fresh_demo(api)
    st = api.get(f"/jobs/{jid}/status").json()
    check("A1", st["step"] == "done" and secs < 90, f"demo analyze {secs:.1f}s, status={st['step']} (MOCK_AI decides if this is the real model)")
    email_rows = [r for r in b["rows"] if r["source_type"] == "email"]
    lines = email.splitlines() or [email]
    changes = {c["id"]: c for c in b["changes"]}
    right_line = all(
        f"line {changes[r['related_change_id']]['email_line']}" in r["source_ref"].lower()
        and any(e["kind"] == "email" and e["text"] in email for e in r["evidence"]) for r in email_rows if r["related_change_id"] in changes)
    check("A2", len(b["changes"]) == 5 and len(email_rows) >= 5 and right_line,
          f"{len(b['changes'])} changes, {len(email_rows)} 'Requested in email' rows, email line + quote match: {right_line}")
    art = api.get(f"/jobs/{jid}/artwork").json()
    occ = [blk for blk in art["blocks"] if re.search(r"\b480\s?g\b", blk["text"], re.I)]
    nw = [r for r in b["rows"] if r["element_type"] == "net_weight"]
    ev = " ".join(e["text"] for r in nw for e in r["evidence"])
    check("A3", nw and all("600" in (r["new_value"] or "") for r in nw) and "21.2 OZ" in ev and "1 LB 5.2 OZ" in ev
          and len(nw) >= len(occ), f"{len(occ)} '480g' on artwork, {len(nw)} net-weight row(s) → {[r['new_value'] for r in nw]}; US units in evidence")
    sv = row(b, lambda r: r["element_type"] == "servings")
    check("A4", bool(sv) and (sv["new_value"] or (sv["needs_input"] and sv["question_ids"])),
          f"servings row {sv and sv['id']}: new={sv and sv['new_value']!r} needs_input={sv and sv['needs_input']} q={sv and sv['question_ids']}")
    ing = [r for r in b["rows"] if r["element_type"] == "ingredients"]
    oil = any("sunflower oil" in (r["new_value"] or "").lower() for r in ing)
    syrup = any("date syrup" in (r["new_value"] or "").lower() and "honey" in (r["current_value"] or "").lower() for r in ing)
    check("A5", oil and syrup, f"ingredient rows: {[(r['current_value'][:30], r['new_value']) for r in ing]}")
    nf = [r for r in b["rows"] if r["element_type"] == "nutrition_facts"]
    check("A6", nf and all(r["new_value"] is None and r["needs_input"] for r in nf), f"nutrition rows {[r['id'] for r in nf]} all needs-input, no numbers")
    honey = [r for r in b["rows"] if r["source_type"] == "inferred" and re.search(r"honey|date syrup|sugar", r["reason"], re.I) and r["element_type"] == "claim"]
    vegan = q_like(b, "vegan")
    check("A7", bool(honey) and bool(vegan), f"inferred claim rows {[(r['id'], r['current_value']) for r in honey]}; vegan question {vegan and vegan['id']}")
    tg = row(b, lambda r: r["element_type"] == "tagline")
    fit = tg and any(re.search(r"fit|longer|char", e["text"], re.I) for e in tg["evidence"])
    check("A8", bool(tg) and tg["new_value"] == "Berry good mornings start with a splash of crunch" and bool(tg["location_text"]) and bool(tg["bboxes"]) and fit,
          f"tagline {tg and tg['id']} @ {tg and tg['location_text']!r}, text-fit note: {bool(fit)}")
    bc = row(b, lambda r: r["element_type"] == "barcode")
    warn = any("not print-ready" in w.lower() and "barcode" in w.lower() for w in b["warnings"])
    check("A9", bool(bc) and (bc["new_value"] or "").startswith("[EMPTY PLACEHOLDER]") and warn, f"barcode {bc and bc['new_value']!r}; warning shown: {warn}")
    dnc = " | ".join(f"{d['element']} {d['current_value'] or ''}" for d in b["do_not_change"]).upper()
    want = {"logo/brand": "DANCING", "product name": "BERRY CRUNCH", "manufacturer/address": "PRODUCED BY", "allergen": "ALLERGEN"}
    miss = [k for k, w in want.items() if w not in dnc]
    check("A10", not miss, f"{len(b['do_not_change'])} items; missing: {miss or 'none'}")
    topics = {"nutrition": ("nutrition",), "ingredient order": ("order",), "carton size": ("carton",), "tagline punctuation": ("punctuation",), "vegan": ("vegan",)}
    found = {t: q_like(b, *w) or next((q for q in b["questions"] if all(x in q["why"].lower() for x in w)), None) for t, w in topics.items()}
    check("A11", all(found.values()) and all(q["why"] for q in b["questions"]),
          "; ".join(f"{t}={q and q['id']}" for t, q in found.items()) + f"; all {len(b['questions'])} have 'why'")
    return jid, b


# ---------------- B: answers + finalize (data) ----------------
def section_b(api: Api):
    jid, b, _ = fresh_demo(api)
    q_serv, q_wt = q_like(b, "servings"), q_like(b, "480g", "600")
    sv = row(b, lambda r: r["element_type"] == "servings")
    out = api.answers(jid, {q_serv["id"]: "About 7"})
    after7 = row(out, lambda r: r["id"] == sv["id"])["new_value"]
    out = api.answers(jid, {q_wt["id"]: "600 g"})
    after10 = row(out, lambda r: r["id"] == sv["id"])["new_value"]
    check("B5a", after10 == after7 and after7 and "servings" in after7.lower(),
          f"{q_serv['id']}='About 7' → {after7!r}; then {q_wt['id']}='600 g' → {after10!r}", bug="BUG-01")
    nw0, nw1 = (row(x, lambda r: r["element_type"] == "net_weight") for x in (b, out))
    check("B5d", nw1["source_type"] == "email" and "email" in nw1["source_ref"].lower(),
          f"{q_wt['id']} confirms the email value {nw0['new_value']!r}; {nw0['id']} source {nw0['source_type']}/{nw0['source_ref']!r} → "
          f"{nw1['source_type']}/{nw1['source_ref']!r}", bug="BUG-03")
    api.patch(jid, sv["id"], status="accepted")                     # accept, then an answer changes the value
    out = api.answers(jid, {q_serv["id"]: "10"})
    s2 = row(out, lambda r: r["id"] == sv["id"])
    check("B5e", s2["status"] == "pending", f"{sv['id']} accepted, then {q_serv['id']}='10' → {s2['new_value']!r} status={s2['status']}", bug="BUG-08")
    q_claim = q_like(b, "added sugar")
    claim = row(b, lambda r: q_claim["id"] in r["question_ids"] and r["element_type"] == "claim")
    out = api.answers(jid, {q_claim["id"]: "Keep the claim"})
    c2 = row(out, lambda r: r["id"] == claim["id"])
    check("B5b", not c2["needs_input"], f"{q_claim['id']}='Keep the claim' → {claim['id']} needs_input={c2['needs_input']} new={c2['new_value']!r}", bug="BUG-02")
    q_ord = q_like(b, "order")
    typed = "Organic Wholegrain Oat Flakes, Almonds, Sunflower Oil, Date Syrup"
    out = api.answers(jid, {q_ord["id"]: typed})
    vals = {r["id"]: r["new_value"] for r in out["rows"] if r["id"] in q_ord["related_row_ids"]}
    check("B5c", sum(v == typed for v in vals.values()) <= 1, f"{q_ord['id']} typed order → {vals} (order is kept as an answer note + Q&A page)")
    r409 = api.c.post(f"/jobs/{jid}/finalize")
    det = r409.json().get("detail", {}) if r409.status_code == 409 else {}
    for r in out["rows"]:
        api.patch(jid, r["id"], status="accepted" if r["new_value"] and not r["needs_input"] else "rejected")
    open_q = {q["id"]: (q["options"][0] if q["options"] and "enter" not in q["options"][0].lower() else "TBD")
              for q in out["questions"] if q["blocking"] and not q["answer"]}
    if open_q:
        api.answers(jid, open_q)
    for r in api.get(f"/jobs/{jid}/brief").json()["rows"]:   # answers can flip rows back
        if r["status"] == "pending":
            api.patch(jid, r["id"], status="rejected")
    r200 = api.c.post(f"/jobs/{jid}/finalize")
    locked = api.c.patch(f"/jobs/{jid}/rows/R1", json={"status": "pending"}).status_code
    check("B6", r409.status_code == 409 and det.get("pending_rows") and r200.status_code == 200 and locked == 409,
          f"finalize 409 (pending={len(det.get('pending_rows', []))}, open q={len(det.get('unanswered_questions', []))}) → 200 → PATCH {locked}")


# ---------------- C: exports ----------------
def section_c(api: Api, out: Path):
    jid, b, _ = fresh_demo(api)
    api.answers(jid, {q["id"]: (q["options"][1] if len(q["options"]) > 1 and "enter" in q["options"][0].lower() else q["options"][0])
                      for q in b["questions"] if q["options"]})
    b = api.get(f"/jobs/{jid}/brief").json()
    rej = b["rows"][-1]["id"]
    for r in b["rows"]:
        api.patch(jid, r["id"], status="rejected" if r["id"] == rej or r["needs_input"] else "accepted")
    api.patch(jid, b["rows"][0]["id"], new_value=b["rows"][0]["new_value"] or "x", user_note="QA edit")
    b = api.get(f"/jobs/{jid}/brief").json()
    files = {}
    for fmt, name in (("pdf", "brief.pdf"), ("xlsx", "brief.xlsx"), ("annotated", "annotated_artwork.pdf"), ("json", "brief.json")):
        r = api.get(f"/jobs/{jid}/export/{fmt}")
        files[fmt] = r.content
        (out / name).write_bytes(r.content)
    text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(files["pdf"])).pages)
    heads = [h for h in ("Element", "Current", "New", "Location", "Reason", "Source") if h.lower() in text.lower()]
    ids = [r["id"] for r in b["rows"] if r["status"] != "rejected"]
    check("C1", len(heads) == 6 and all(re.search(rf"\b{i}\b", text) for i in ids),
          f"brief.pdf {len(PdfReader(io.BytesIO(files['pdf'])).pages)} page(s), columns {heads}, row ids present")
    wb = openpyxl.load_workbook(io.BytesIO(files["xlsx"]))
    check("C2", len(wb.sheetnames) == 4, f"sheets {wb.sheetnames}; brief header {[c.value for c in wb[wb.sheetnames[0]][1]][:8]}")
    orig = pymupdf.open(SAMPLES / "artwork_480g.pdf").page_count
    ann = pymupdf.open(stream=files["annotated"], filetype="pdf")
    legend = ann[-1].get_text()
    pins_ok = all(re.search(rf"\b{i[1:]}\b", legend) for i in ids)
    check("C3", ann.page_count == orig + 1 and pins_ok, f"annotated {ann.page_count} pages (artwork {orig} + legend); legend lists rows {ids}")
    for tag, doc in (("annotated", ann), ("brief", pymupdf.open(stream=files["pdf"], filetype="pdf"))):
        [page.get_pixmap(dpi=80).save(out / f"{tag}_p{i}.png") for i, page in enumerate(doc)]
    mail = api.get(f"/jobs/{jid}/export/email").text
    (out / "agency_email.txt").write_text(mail, encoding="utf-8")
    acc = [r for r in b["rows"] if r["status"] in ("accepted", "edited")]
    has_all = all(re.search(rf"\b{r['id']}\b", mail) for r in acc)
    check("C4", mail.startswith("Subject:") and has_all and not re.search(rf"^\s*{rej}\b", mail, re.M) and "not change" in mail.lower(),
          f"{len(mail.splitlines())} lines; all {len(acc)} accepted/edited rows, rejected {rej} left out, do-not-change listed")
    noop = [r["id"] for r in acc if r["new_value"] == r["current_value"]]
    check("C4b", not noop, f"'Keep current values' rows sent to the agency as changes with new = current: {noop or 'none'}", bug="BUG-04")
    carton = next((q for q in b["questions"] if "carton" in q["text"].lower() and q["answer"]), None)
    check("C4c", carton is None or carton["answer"].lower() in mail.lower(),
          f"carton answer {carton and carton['answer']!r} in agency email: {bool(carton) and carton['answer'].lower() in mail.lower()}", bug="BUG-06")
    return jid, b


# ---------------- D: robustness ----------------
def section_d(api: Api):
    var = SAMPLES / "email_variants"
    b = api.analyze(api.job((var / "conflict.txt").read_text()).raise_for_status().json()["job_id"])
    conf = [q for q in b["questions"] if q["kind"] == "conflict" and re.search(r"500|600", q["text"])]
    check("D2", bool(conf), f"conflict question: {conf and conf[0]['text'][:90]!r}")
    nw = row(b, lambda r: r["element_type"] == "net_weight")
    check("D2b", nw["new_value"] is None or nw["needs_input"],
          f"while {conf and conf[0]['id']} is open, {nw['id']} new={nw['new_value']!r} conf={nw['confidence']} needs_input={nw['needs_input']}", bug="BUG-07")
    b = api.analyze(api.job((var / "missing_info.txt").read_text()).raise_for_status().json()["job_id"])
    tg = row(b, lambda r: r["element_type"] == "tagline")
    qs = [q for q in b["questions"] if tg and q["id"] in tg["question_ids"]]
    check("D3", bool(tg) and (tg["new_value"] in (None, "[REMOVE]") or tg["needs_input"]) and bool(qs),
          f"tagline {tg and tg['id']} new={tg and tg['new_value']!r} needs_input={tg and tg['needs_input']} question={qs and qs[0]['text'][:60]!r}")
    jid = api.job((var / "irrelevant.txt").read_text()).raise_for_status().json()["job_id"]
    b = api.analyze(jid)
    check("D4", len(b["rows"]) == 0 and api.get(f"/jobs/{jid}/status").json()["step"] == "done", f"{len(b['rows'])} rows, {len(b['questions'])} questions, status done")
    b = api.analyze(api.job((SAMPLES / "email.txt").read_text()).raise_for_status().json()["job_id"])
    no_spec = [w for w in b["warnings"] if "spec sheet" in w.lower()]
    b2 = api.analyze(api.job((SAMPLES / "email.txt").read_text(), spec=(SAMPLES / "spec_sheet.xlsx").read_bytes()).raise_for_status().json()["job_id"])
    with_spec = [w for w in b2["warnings"] if "spec sheet" in w.lower()]
    check("D5", len(b["rows"]) > 0 and not no_spec and len(with_spec) > 0, f"no spec: {len(b['rows'])} rows, 0 spec warnings; with spec: {len(with_spec)} spec warnings")
    bad = {"txt as .pdf": api.job("x" * 40, pdf=b"hello world", name="fake.pdf"),
           "empty email": api.job("   "),
           "spec .csv": api.c.post("/jobs", data={"email_text": "x" * 40}, files={"artwork": ("a.pdf", (SAMPLES / "artwork_480g.pdf").read_bytes()), "spec": ("s.csv", b"a,b")})}
    msgs = {k: (r.status_code, r.json().get("detail")) for k, r in bad.items()}
    check("D6", all(code == 400 and isinstance(d, str) and len(d) < 160 for code, d in msgs.values()), "; ".join(f"{k} → {c} {d!r}" for k, (c, d) in msgs.items()))
    d = (r := api.job("x" * 40, pdf=b"%PDF-1.7\n garbage", name="broken.pdf")).json().get("detail", "")
    check("D6b", r.status_code == 400 and "/" not in d.replace("PDF/", ""), f"broken '%PDF' file → {r.status_code} {d!r}", bug="BUG-05")
    b = api.analyze(api.job((var / "extra_change.txt").read_text()).raise_for_status().json()["job_id"])
    ses = row(b, lambda r: "sesame" in f"{r['new_value']} {r['reason']}".lower())
    check("D+", bool(ses), f"extra_change.txt: {len(b['rows'])} rows; sesame allergen row: {ses and (ses['id'], ses['element'], ses['new_value'])}")
    sig = lambda br: [(r["element"], r["current_value"], r["new_value"], r["source_type"], json.dumps(r["bboxes"])) for r in br["rows"]]
    runs = [sig(fresh_demo(api)[1]) for _ in range(3)]
    check("D8", runs[0] == runs[1] == runs[2], f"3 demo runs → {len(runs[0])} identical rows")


# ---------------- F: verify ----------------
def section_f(api: Api, out: Path):
    jid, b, _ = fresh_demo(api)
    doc = pymupdf.open(SAMPLES / "artwork_480g.pdf")
    page = doc[0]
    for rect in page.search_for("480g"):
        page.add_redact_annot(rect)
    tag = row(b, lambda r: r["element_type"] == "tagline")
    tb = pymupdf.Rect(*[tag["bboxes"][0][k] for k in ("x0", "y0", "x1", "y1")])
    page.add_redact_annot(tb)
    allergen = next(d for d in b["do_not_change"] if "allergen" in d["element"].lower())
    page.add_redact_annot(pymupdf.Rect(*[allergen["bbox"][k] for k in ("x0", "y0", "x1", "y1")]))
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
    nw = row(b, lambda r: r["element_type"] == "net_weight")["bboxes"][0]
    page.insert_text((nw["x0"], nw["y1"] - 2), "600g", fontsize=9)
    page.insert_text((tb.x0, tb.y0 + 12), tag["new_value"], fontsize=6)
    (out / "revised_artwork.pdf").write_bytes(doc.tobytes())
    for r in b["rows"]:
        api.patch(jid, r["id"], status="accepted" if r["source_type"] == "email" else "rejected")
    rep = api.c.post(f"/jobs/{jid}/verify", files={"artwork": ("revised.pdf", (out / "revised_artwork.pdf").read_bytes(), "application/pdf")}).json()
    st = {r["row_id"]: r["status"] for r in rep["results"]}
    by = lambda t: row(b, lambda r: r["element_type"] == t)["id"]
    ings = [r["id"] for r in b["rows"] if r["element_type"] == "ingredients"]
    exp = {by("net_weight"): "applied", tag["id"]: "applied", by("barcode"): "cannot_verify", **{i: "not_applied" for i in ings}}
    wrong = {k: (v, st.get(k)) for k, v in exp.items() if st.get(k) != v}
    unexp = [u for u in rep["unexpected_changes"] if "allergen" in u.lower()]
    check("F1", not wrong and bool(unexp), f"statuses {st}; wrong: {wrong or 'none'}; unexpected: {rep['unexpected_changes']}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    ap.add_argument("--out", default="qa_out")
    a = ap.parse_args()
    (out := Path(a.out)).mkdir(parents=True, exist_ok=True)
    health = (api := Api(a.base)).get("/health").json()
    print(f"backend {a.base}: {health}\n")
    email = (SAMPLES / "email.txt").read_text(encoding="utf-8")
    for fn in (lambda: section_a(api, email), lambda: section_b(api), lambda: section_c(api, out), lambda: section_d(api), lambda: section_f(api, out),
               lambda: section_p8(api)):
        try:
            fn()
        except Exception as exc:  # a crash in one section must not hide the others
            check("ERR", False, f"{type(exc).__name__}: {exc}")
    (out / "qa_api_results.json").write_text(json.dumps({"health": health, "results": RESULTS}, indent=1))
    fails = [r for r in RESULTS if r[1].startswith("FAIL")]
    print(f"\n{len(RESULTS) - len(fails)} passed, {len(fails)} failed → {out / 'qa_api_results.json'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
