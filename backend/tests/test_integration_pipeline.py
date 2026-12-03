"""P5 gate: run_analysis end-to-end (MOCK_AI=1), step statuses, failure handling,
merge_rows, email variants, and the eval gate (offline + real LLM)."""
from __future__ import annotations

import time

import pytest

from app import pipeline
from app.pipeline import merge_rows, run_analysis
from app.schemas import BBox, Brief, BriefRow, Evidence
from app.store import store

STEPS = ["parsing", "reading_email", "locating", "ripple", "inferring", "checking", "questions", "done"]


@pytest.fixture()
def job(tmp_path, monkeypatch, sample_pdf, sample_email, sample_spec):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    store.clear()

    def make(email=sample_email, spec=True):
        j = store.create_job(email, sample_pdf.read_bytes(), "artwork_480g.pdf",
                             sample_spec.read_bytes() if spec else None)
        pipeline.prepare_artwork(j.job_id)
        return j.job_id
    yield make
    store.clear()


def _row(rid, etype="net_weight", src="email", box=(0, 0, 10, 10), change="C1", ref="Email line 1", **kw):
    return BriefRow(id=rid, element=etype, element_type=etype, current_value=kw.pop("cur", "480g"),
                    new_value=kw.pop("new", "600g"), location_text="x", reason="r", source_type=src,
                    source_ref=ref, related_change_id=change,
                    bboxes=[BBox(page=0, x0=box[0], y0=box[1], x1=box[2], y1=box[3])] if box else [], **kw)


# ---------- run_analysis ----------
def test_run_analysis_goes_through_every_step(job, monkeypatch):
    seen = []
    real = store.set_status
    monkeypatch.setattr(store, "set_status", lambda jid, step, p, m="": (seen.append(step), real(jid, step, p, m)))
    job_id = job()
    brief = run_analysis(job_id)
    Brief.model_validate(brief.model_dump())
    order = list(dict.fromkeys(seen))
    assert order == STEPS
    assert store.get(job_id).status.progress == 100 and store.get(job_id).brief is brief
    assert len(brief.changes) == 5 and brief.rows and brief.questions and brief.do_not_change
    assert [r.id for r in brief.rows] == [f"R{i}" for i in range(1, len(brief.rows) + 1)]
    assert not any("failed" in w for w in brief.warnings)
    assert any(w.startswith("Spec sheet") for w in brief.warnings)          # W7 with spec uploaded


def test_every_row_has_evidence_and_unknowns_are_asked(job):
    brief = run_analysis(job())
    qids = {q.id for q in brief.questions}
    for r in brief.rows:
        assert r.evidence
        if r.new_value is None:
            assert r.needs_input and r.question_ids and set(r.question_ids) <= qids
    assert len({(r.element_type, r.current_value) for r in brief.rows}) == len(brief.rows)   # no duplicates


@pytest.mark.parametrize("target", ["infer_impacts", "extract_changes", "label_elements", "verify_rows",
                                    "find_conflicts_and_gaps", "build_do_not_change"])
def test_failing_step_adds_warning_instead_of_crashing(job, monkeypatch, target):
    def boom(*a, **k):
        raise RuntimeError("kaboom")
    monkeypatch.setattr(pipeline, target, boom)
    job_id = job()
    brief = run_analysis(job_id)
    assert any("failed: RuntimeError: kaboom" in w for w in brief.warnings)
    assert store.get(job_id).status.step == "done"


def test_bad_spec_file_becomes_warning(job, tmp_path):
    job_id = job(spec=False)
    bad = tmp_path / "bad.xlsx"
    bad.write_bytes(b"PK not really")
    store.get(job_id).spec_path = bad
    brief = run_analysis(job_id)
    assert any(w.startswith("parsing failed") for w in brief.warnings) and brief.rows


def test_no_llm_key_and_no_mock_is_a_clear_warning(job, monkeypatch):
    monkeypatch.setenv("MOCK_AI", "0")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("LLM_NO_CACHE", "1")
    brief = run_analysis(job())
    assert any(w.startswith("reading_email failed") for w in brief.warnings)


def test_unknown_job_raises():
    with pytest.raises(KeyError):
        run_analysis("does-not-exist")


# ---------- email variants (robustness) ----------
def test_all_email_variants_run_end_to_end(job, email_variants):
    assert set(email_variants) == {"missing_info", "conflict", "extra_change", "irrelevant"}
    briefs = {name: run_analysis(job(email=text)) for name, text in email_variants.items()}
    assert briefs["irrelevant"].changes == [] and briefs["irrelevant"].rows == []
    assert any(q.kind == "conflict" for q in briefs["conflict"].questions)
    mi = briefs["missing_info"]
    assert all(r.new_value is not None or r.needs_input for r in mi.rows) and mi.questions
    for b in briefs.values():
        assert not any("failed" in w for w in b.warnings)


# ---------- merge_rows ----------
def test_merge_prefers_email_and_keeps_evidence():
    rule = _row("R1", src="inferred", ref="Rule from C1", evidence=[Evidence(kind="rule", text="mirror")])
    email = _row("R9", evidence=[Evidence(kind="email", text="quote")])
    out = merge_rows([rule], [email])
    assert len(out) == 1 and out[0].id == "R1" and out[0].source_type == "email"
    assert {e.kind for e in out[0].evidence} == {"email", "rule"}


def test_merge_keeps_distinct_email_edits_in_one_element():
    oil = _row("R1", etype="ingredients", change="C2", cur="Vegetable Oil")
    honey = _row("R2", etype="ingredients", change="C3", cur="Honey")
    ai = _row("R3", etype="ingredients", src="inferred", change="C3", ref="Inferred")
    assert [r.current_value for r in merge_rows([oil, honey], [ai])] == ["Vegetable Oil", "Honey"]


def test_merge_rule_value_fills_unknown_and_renumbers():
    ai = _row("R5", src="inferred", ref="Inferred from C1", new=None, needs_input=True)
    rule = _row("R7", src="inferred", ref="Rule from C1", evidence=[Evidence(kind="rule", text="x")])
    other = _row("R8", etype="tagline", box=(50, 50, 60, 60))
    out = merge_rows([ai], [rule, other])
    assert [r.id for r in out] == ["R1", "R2"]
    assert out[0].new_value == "600g" and not out[0].needs_input and out[0].source_ref.startswith("Rule")


def test_merge_same_change_same_box_even_if_the_type_labels_differ():
    """BUG-21: with a real LLM the email extractor called the line 'marketing_copy' and the artwork labeller
    'tagline', so the email row and the copy-rule row for the same box were both kept (duplicate row)."""
    email = _row("R4", etype="tagline", change="C4", cur="Start tapping", new="Berry good mornings")
    rule = _row("R7", etype="marketing_copy", src="inferred", change="C4", ref="Rule from C4 (text replace)",
                cur="Start tapping", new="Berry good mornings", evidence=[Evidence(kind="rule", text="fit")])
    out = merge_rows([email], [rule])
    assert len(out) == 1 and out[0].element_type == "tagline" and out[0].source_type == "email"
    assert {e.kind for e in out[0].evidence} == {"rule"} | {e.kind for e in email.evidence}


def test_merge_keeps_rows_of_one_change_in_different_places_or_from_other_changes():
    weight = _row("R1", change="C1")
    servings = _row("R2", etype="servings", src="inferred", ref="Rule from C1", change="C1", box=(0, 50, 10, 60))
    claim = _row("R3", etype="claim", src="inferred", ref="Inferred from C3", change="C3")   # same box, other change
    assert len(merge_rows([weight], [servings, claim])) == 3


def test_merge_without_bboxes_uses_text_and_handles_empty():
    a, b = _row("R1", src="inferred", box=None), _row("R2", src="inferred", box=None, cur="480 G")
    assert len(merge_rows([a, b])) == 1
    assert merge_rows() == [] and merge_rows([], None) == []


# ---------- eval gate ----------
def _evaluate(brief: Brief, answer_key, sample_email):
    from run_eval import evaluate
    return evaluate(brief.model_dump(mode="json"), answer_key, spec_used=True, email_text=sample_email)


def test_eval_gate_offline(job, answer_key, sample_email):
    res = _evaluate(run_analysis(job()), answer_key, sample_email)
    assert res["recall"] >= 0.8 and len(res["false_rows"]) <= 2 and res["questions_asked"] >= 4


@pytest.mark.llm
@pytest.mark.slow
def test_eval_gate_real_llm(client, answer_key, sample_email):
    t0 = time.time()
    job_id = client.post("/api/demo").json()["job_id"]
    r = client.post(f"/api/jobs/{job_id}/analyze")
    elapsed = time.time() - t0
    assert r.status_code == 200 and elapsed < 90, f"demo took {elapsed:.0f}s"
    brief = Brief.model_validate(r.json())
    assert not any("failed" in w for w in brief.warnings), brief.warnings
    res = _evaluate(brief, answer_key, sample_email)
    assert res["recall"] >= 0.8 and len(res["false_rows"]) <= 2 and res["questions_asked"] >= 4, res
