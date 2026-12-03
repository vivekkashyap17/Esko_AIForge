"""P8 regression tests for the QA bugs owned by Suchismita (qa/BUGS.md).
Each test replays the QA steps through the real API (MOCK_AI=1, sample files)."""
from __future__ import annotations

import pytest

NO_CHANGE = "[NO CHANGE]"


def _demo(client):
    jid = client.post("/api/demo").json()["job_id"]
    r = client.post(f"/api/jobs/{jid}/analyze")
    assert r.status_code == 200
    return jid, r.json()


def _q(brief, *words):
    return next(q for q in brief["questions"] if all(w.lower() in q["text"].lower() for w in words))


def _row(brief, pred):
    return next(r for r in brief["rows"] if pred(r))


def _by_id(brief, rid):
    return _row(brief, lambda r: r["id"] == rid)


def _answer(client, jid, qid, answer):
    r = client.post(f"/api/jobs/{jid}/answers", json={"answers": [{"question_id": qid, "answer": answer}]})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture()
def demo(client, sample_pdf, sample_spec, sample_email):
    return (client, *_demo(client))


# ---------- BUG-01 (P0): a weight answer must never land in the servings row ----------
def test_bug01_weight_answer_does_not_overwrite_servings(demo):
    client, jid, b = demo
    serv = _row(b, lambda r: r["element_type"] == "servings")
    q_serv, q_spec = _q(b, "servings per container"), _q(b, "spec sheet says", "600")
    after7 = _by_id(_answer(client, jid, q_serv["id"], "About 7"), serv["id"])["new_value"]
    assert after7 == "About 7 servings per container"
    after10 = _by_id(_answer(client, jid, q_spec["id"], "600 g"), serv["id"])["new_value"]
    assert after10 == after7


def test_bug01_spec_weight_question_links_only_net_weight_rows(demo):
    _, _, b = demo
    q_spec = _q(b, "spec sheet says", "600")
    types = {_by_id(b, rid)["element_type"] for rid in q_spec["related_row_ids"]}
    assert types == {"net_weight"}


def test_bug01_servings_row_ignores_a_weight_even_when_linked():
    from app.ai.answers import apply_answers
    from app.schemas import AnswerItem, Brief, BriefRow, Question
    row = BriefRow(id="R1", element="Servings", element_type="servings", current_value="8 servings per container",
                   new_value=None, location_text="x", reason="r", source_type="inferred", source_ref="s", needs_input=True)
    q = Question(id="Q1", kind="missing_info", text="?", why="w", related_row_ids=["R1"])
    out = apply_answers(Brief(job_id="j", rows=[row], questions=[q]), [AnswerItem(question_id="Q1", answer="600 g")])
    assert out.rows[0].new_value is None and out.rows[0].needs_input


# ---------- BUG-08: an answer that changes an accepted row sends it back to review ----------
def test_bug08_answer_changing_accepted_row_resets_status(demo):
    client, jid, b = demo
    serv = _row(b, lambda r: r["element_type"] == "servings")
    q_serv = _q(b, "servings per container")
    _answer(client, jid, q_serv["id"], "About 7")
    assert client.patch(f"/api/jobs/{jid}/rows/{serv['id']}", json={"status": "accepted"}).status_code == 200
    r = _by_id(_answer(client, jid, q_serv["id"], "10"), serv["id"])
    assert r["new_value"] == "10 servings per container" and r["status"] == "pending"
    assert any(e["kind"] == "user_answer" and "review" in e["text"].lower() for e in r["evidence"])


def test_bug08_same_value_keeps_accepted(demo):
    client, jid, b = demo
    serv = _row(b, lambda r: r["element_type"] == "servings")
    q_serv = _q(b, "servings per container")
    _answer(client, jid, q_serv["id"], "About 7")
    client.patch(f"/api/jobs/{jid}/rows/{serv['id']}", json={"status": "accepted"})
    assert _by_id(_answer(client, jid, q_serv["id"], "About 7"), serv["id"])["status"] == "accepted"


# ---------- BUG-07: conflicting weights → no pre-filled weight while the question is open ----------
def test_bug07_conflicting_weights_leave_weight_row_empty(client, sample_pdf, email_variants):
    if "conflict" not in email_variants:
        pytest.skip("variant missing")
    with open(sample_pdf, "rb") as f:
        jid = client.post("/api/jobs", files={"artwork": ("a.pdf", f, "application/pdf")},
                          data={"email_text": email_variants["conflict"]}).json()["job_id"]
    b = client.post(f"/api/jobs/{jid}/analyze").json()
    q = next(q for q in b["questions"] if q["kind"] == "conflict" and "500" in q["text"] and "600" in q["text"])
    nw = _row(b, lambda r: r["element_type"] == "net_weight")
    assert nw["new_value"] is None and nw["needs_input"] and nw["confidence"] < 0.85
    assert nw["id"] in q["related_row_ids"]
    after = _by_id(_answer(client, jid, q["id"], "600 g"), nw["id"])
    assert after["new_value"] == "600g" and not after["needs_input"]


# ---------- BUG-02: "Keep the claim" resolves the claim row ----------
def test_bug02_keep_the_claim_resolves_row(demo):
    client, jid, b = demo
    q = _q(b, "added sugar")
    claim = _row(b, lambda r: q["id"] in r["question_ids"] and r["element_type"] == "claim")
    r = _by_id(_answer(client, jid, q["id"], "Keep the claim"), claim["id"])
    assert not r["needs_input"] and r["new_value"].startswith(NO_CHANGE)


# ---------- BUG-03: a confirming answer keeps the email source ----------
def test_bug03_confirming_answer_keeps_email_source(demo):
    client, jid, b = demo
    nw = _row(b, lambda r: r["element_type"] == "net_weight")
    out = _answer(client, jid, _q(b, "spec sheet says", "600")["id"], "600 g")
    r = _by_id(out, nw["id"])
    assert (r["source_type"], r["source_ref"], r["new_value"]) == ("email", "Email line 1", "600g")
    assert r["evidence"][-1]["kind"] == "user_answer"
    q8 = _q(b, "exact text")
    tag = _by_id(_answer(client, jid, q8["id"], q8["options"][0]), q8["related_row_ids"][0])
    assert tag["source_type"] == "email"


def test_bug03_changing_answer_still_marks_user_answer(demo):
    client, jid, b = demo
    q8 = _q(b, "exact text")
    tag = _by_id(_answer(client, jid, q8["id"], q8["options"][1]), q8["related_row_ids"][0])
    assert tag["source_type"] == "user_answer" and tag["new_value"].endswith("!")


# ---------- BUG-04: "Keep current values" is not a change for the agency ----------
def test_bug04_keep_current_values_is_marked_no_change(demo):
    client, jid, b = demo
    q1 = _q(b, "nutrition facts values")
    out = _answer(client, jid, q1["id"], "Keep current values — R&D confirmed no change")
    for rid in q1["related_row_ids"]:
        r = _by_id(out, rid)
        assert r["new_value"] != r["current_value"] and r["new_value"].startswith(NO_CHANGE)
        assert not r["needs_input"] and any("R&D" in e["text"] for e in r["evidence"])
    assert not any("nutrition facts values are pending" in w.lower() for w in out["warnings"])
