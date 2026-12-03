"""apply_answers (TEST.md P3 gate: answers fill linked rows with source_type='user_answer')."""
from __future__ import annotations

import pytest

from app.ai import conflicts as C
from app.ai.answers import apply_answers
from app.ai.conflicts import find_conflicts_and_gaps
from app.ai.element_labeler import label_elements
from app.ai.email_extractor import extract_changes
from app.ai.email_rows import build_email_rows
from app.ai.guard import verify_rows
from app.rules.ripple import apply_ripple_rules
from app.schemas import AnswerItem, Brief


@pytest.fixture(scope="module")
def brief(sample_artwork, sample_email):
    art = sample_artwork.model_copy(deep=True)
    art.elements = label_elements(art)
    changes = extract_changes(sample_email)
    rows = build_email_rows(changes, art) + apply_ripple_rules(changes, art, None)
    for i, r in enumerate(rows, 1):
        r.id = f"R{i}"
    rows = verify_rows(rows, art)
    qs = find_conflicts_and_gaps(changes, rows, art, None, sample_email)
    return Brief(job_id="t", changes=changes, rows=rows, questions=qs)


def _q(brief, *words):
    return next(q for q in brief.questions if all(w.lower() in q.text.lower() for w in words))


def _linked(b, q):
    return [r for r in b.rows if r.id in q.related_row_ids]


def test_free_text_answer_fills_linked_rows(brief):
    q = _q(brief, "nutrition facts values")
    out = apply_answers(brief, [AnswerItem(question_id=q.id, answer="Calories 180, Total Sugars 12g")])
    rows = _linked(out, out.questions[brief.questions.index(q)])
    assert rows and all(r.source_type == "user_answer" and not r.needs_input for r in rows)
    assert all(r.new_value == "Calories 180, Total Sugars 12g" and r.source_ref == f"{q.id} answer" for r in rows)
    assert all(any(e.kind == "user_answer" and e.ref == q.id for e in r.evidence) for r in rows)
    assert next(x for x in out.questions if x.id == q.id).answer == "Calories 180, Total Sugars 12g"


def test_input_brief_is_not_modified(brief):
    q = _q(brief, "nutrition facts values")
    apply_answers(brief, [AnswerItem(question_id=q.id, answer="x")])
    assert q.answer is None and all(r.source_type != "user_answer" for r in brief.rows)


def test_keep_values_and_tbd(brief):
    q = _q(brief, "nutrition facts values")
    keep = apply_answers(brief, [AnswerItem(question_id=q.id, answer=C.OPT_KEEP_VALUES)])
    assert all(r.new_value == C.NO_CHANGE_VALUE and not r.needs_input for r in _linked(keep, q))   # BUG-04
    tbd = apply_answers(brief, [AnswerItem(question_id=q.id, answer=C.OPT_TBD)])
    assert all(r.new_value == C.TBD_VALUE and r.source_type == "user_answer" for r in _linked(tbd, q))


def test_servings_answer_uses_rules(brief):
    q = _q(brief, "servings per container")
    out = apply_answers(brief, [AnswerItem(question_id=q.id, answer="About 7")])
    [r] = _linked(out, q)
    assert r.new_value == "About 7 servings per container" and r.source_type == "user_answer"


def test_copy_and_percentage_answers(brief):
    qc, qp = _q(brief, "exact text"), _q(brief, "percentage")
    out = apply_answers(brief, [AnswerItem(question_id=qc.id, answer=qc.options[1]),
                                AnswerItem(question_id=qp.id, answer="3%")])
    assert _linked(out, qc)[0].new_value == "Berry good mornings start with a splash of crunch!"
    assert _linked(out, qp)[0].new_value == "Date Syrup (3%)"


def test_confirmation_answer_is_a_note_only(brief):
    q = _q(brief, "carton")
    out = apply_answers(brief, [AnswerItem(question_id=q.id, answer=C.OPT_SAME_CARTON)])
    before = {r.id: r.new_value for r in _linked(brief, q)}
    for r in _linked(out, q):
        assert r.new_value == before[r.id] and r.source_type != "user_answer"
        assert r.evidence[-1].kind == "user_answer"


def test_vegan_yes_creates_a_row(brief):
    q = _q(brief, "vegan")
    opt = C.OPT_ADD_VEGAN if C.OPT_ADD_VEGAN in q.options else None
    if opt is None:          # the artwork already claims vegan → keep/remove options instead
        out = apply_answers(brief, [AnswerItem(question_id=q.id, answer=C.OPT_KEEP_CLAIM)])
        assert len(out.rows) == len(brief.rows)
        out = apply_answers(brief, [AnswerItem(question_id=q.id, answer=C.OPT_ADD_VEGAN)])
    else:
        out = apply_answers(brief, [AnswerItem(question_id=q.id, answer=opt)])
    new = out.rows[-1]
    assert len(out.rows) == len(brief.rows) + 1
    assert new.source_type == "user_answer" and new.element_type == "claim" and new.current_value is None


def test_bad_answers(brief):
    with pytest.raises(ValueError):
        apply_answers(brief, [AnswerItem(question_id="Q999", answer="x")])
    with pytest.raises(ValueError):
        apply_answers(brief, [AnswerItem(question_id=brief.questions[0].id, answer="   ")])
    assert apply_answers(brief, []).model_dump() == brief.model_dump()
