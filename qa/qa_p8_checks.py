"""P8 QA: re-test checks for the bugs found in the P8 round (qa/BUGS.md BUG-11 … BUG-16).

Run by qa_api_checks.py (section "P8") against the same running backend. A `FAIL BUG-xx` line
is a known open bug; it turns into PASS once the owner's fix is in.
"""
from __future__ import annotations

import re

from qa_lib import SAMPLES, Api, check, fresh_demo, q_like, row

KEEP_VALUES = "Keep current values — R&D confirmed no change"
SECTION_HEADS = ("STILL TO BE CONFIRMED", "DECISIONS", "OPEN QUESTIONS", "DO NOT CHANGE", "IMPORTANT", "Please send back")


def _block(mail: str, head: str) -> str:
    """Text of one agency-email section, from its heading to the next heading."""
    start = mail.find(head)
    if start < 0:
        return ""
    ends = [i for h in SECTION_HEADS if h != head and (i := mail.find(h, start + len(head))) > 0]
    return mail[start:min(ends) if ends else len(mail)]


def _decided_demo(api: Api) -> tuple[str, dict]:
    """Demo with every question answered (Q1 'Keep current values', servings 'About 7', else the
    first plain option), rows with a value accepted, the rest rejected, then finalized."""
    jid, b, _ = fresh_demo(api)
    serv = q_like(b, "servings")
    ans = {q["id"]: next((o for o in q["options"] if not re.search(r"enter|upload", o, re.I)), q["options"][0])
           for q in b["questions"] if q["options"]}
    ans.update({q_like(b, "nutrition")["id"]: KEEP_VALUES, serv["id"]: "About 7"})
    out = api.answers(jid, ans)
    for r in out["rows"]:
        api.patch(jid, r["id"], status="accepted" if r["new_value"] and not r["needs_input"] else "rejected")
    api.c.post(f"/jobs/{jid}/finalize").raise_for_status()
    return jid, api.get(f"/jobs/{jid}/brief").json()


def section_p8(api: Api) -> None:
    jid, b = _decided_demo(api)
    mail = api.get(f"/jobs/{jid}/export/email").text
    keep = [r for r in b["rows"] if r["status"] == "accepted" and (r["new_value"] or "").startswith("[NO CHANGE]")]
    changes = _block(mail, "CHANGES")
    listed = [r["id"] for r in keep if re.search(rf"\[{r['id']}\]", changes)]
    subject = mail.splitlines()[0]
    check("P8a", bool(keep) and not listed,
          f"'keep as is' rows {[r['id'] for r in keep]}; listed under CHANGES as 'Change to: [NO CHANGE]…': {listed or 'none'}; {subject!r}",
          bug="BUG-11")

    dec = " ".join(_block(mail, "DECISIONS").split())
    repeats = [r["id"] for r in b["rows"] if r["status"] == "accepted" and len(r["new_value"] or "") > 12
               and not r["new_value"].startswith("[") and r["new_value"] in dec]
    spec = "spec sheet" in dec.lower()
    check("P8b", not repeats and not spec,
          f"DECISIONS repeats row values {repeats or 'none'}; lists spec-sheet questions: {spec}", bug="BUG-12")

    rep = api.c.post(f"/jobs/{jid}/verify", files={"artwork": ("same.pdf", (SAMPLES / "artwork_480g.pdf").read_bytes(), "application/pdf")}).json()
    st = {x["row_id"]: x["status"] for x in rep["results"] if x["row_id"] in {r["id"] for r in keep}}
    check("P8c", bool(st) and "cannot_verify" not in st.values(),
          f"verify with the unchanged artwork: 'keep as is' rows → {st} (expected: checked as unchanged)", bug="BUG-13")

    jid2, b2, _ = fresh_demo(api)
    ni = row(b2, lambda r: r["needs_input"] and not r["new_value"])
    acc = api.c.patch(f"/jobs/{jid2}/rows/{ni['id']}", json={"status": "accepted"}).status_code
    other = row(b2, lambda r: r["new_value"] and not r["needs_input"])
    blank = api.c.patch(f"/jobs/{jid2}/rows/{other['id']}", json={"new_value": "  "}).status_code
    check("P8d", acc >= 400 and blank >= 400,
          f"PATCH accept {ni['id']} (needs input, no value) → {acc}; PATCH {other['id']} new_value='  ' → {blank} (expected 4xx for both)",
          bug="BUG-14")

    r = api.job("x" * 40, spec=b"PK\x03\x04 not really an xlsx")
    detail = r.json().get("detail") if r.status_code >= 400 else None
    if r.status_code < 400:
        warn = [w for w in api.analyze(r.json()["job_id"])["warnings"] if "spec" in w.lower()]
        detail = f"accepted; after analysis: {warn}"
    check("P8e", r.status_code == 400 and "Error" not in str(detail),
          f"broken .xlsx spec → upload {r.status_code}: {detail}", bug="BUG-16")
