"""Questions (TEST.md P3 gate: recipe → nutrition, weight → carton, unpunctuated copy → copy)."""
from __future__ import annotations

import pytest

from app.ai import conflicts as C
from app.ai.conflicts import find_conflicts_and_gaps, print_readiness_warnings
from app.ai.element_labeler import label_elements
from app.ai.email_extractor import extract_changes
from app.ai.email_rows import build_email_rows
from app.rules.ripple import apply_ripple_rules
from app.schemas import BriefRow, ChangeRequest, Question, SpecSheet


@pytest.fixture(scope="module")
def art(sample_artwork):
    a = sample_artwork.model_copy(deep=True)
    a.elements = label_elements(a)
    return a


def _rows(changes, art):
    rows = build_email_rows(changes, art) + apply_ripple_rules(changes, art, None)
    for i, r in enumerate(rows, 1):
        r.id = f"R{i}"
    return rows


def _ch(**kw):
    base = dict(id="C1", action="replace", target_hint="x", email_quote="q", email_line=1)
    base.update(kw)
    return ChangeRequest(**base)


def _find(qs, *words):
    return [q for q in qs if all(w.lower() in q.text.lower() for w in words)]


def test_recipe_change_asks_for_nutrition(art):
    ch = [_ch(element_type="ingredients", target_hint="honey", old_value="honey", new_value="date syrup")]
    rows = _rows(ch, art)
    qs = find_conflicts_and_gaps(ch, rows, art, None)
    [q] = _find(qs, "nutrition facts values")
    assert q.blocking and C.OPT_KEEP_VALUES in q.options and q.related_row_ids
    nut = next(r for r in rows if r.id in q.related_row_ids)
    assert nut.element_type == "nutrition_facts" and q.id in nut.question_ids
    assert _find(qs, "ingredient order") and _find(qs, "percentage")


def test_weight_change_asks_about_carton(art):
    ch = [_ch(element_type="net_weight", target_hint="480 g", old_value="480 g", new_value="600 g")]
    qs = find_conflicts_and_gaps(ch, _rows(ch, art), art, None)
    [q] = _find(qs, "carton")
    assert q.options == [C.OPT_SAME_CARTON, C.OPT_NEW_CARTON, C.OPT_NOT_SURE]
    serv = _find(qs, "servings per container")
    assert serv and {"About 7", "10"} <= set(serv[0].options)          # from the rules, not the LLM


def test_new_copy_without_punctuation_asks_exact_text(art):
    old = "Start tapping, swishing & shaking your tail fins!"
    ch = [_ch(element_type="tagline", target_hint=old, old_value=old, new_value="Berry good mornings")]
    [q] = _find(find_conflicts_and_gaps(ch, _rows(ch, art), art, None), "exact text")
    assert q.options == ["Berry good mornings", "Berry good mornings!", "Berry good mornings."]


def test_punctuated_copy_is_not_asked(art):
    ch = [_ch(element_type="tagline", target_hint="Start tapping", old_value="Start tapping", new_value="Hello!")]
    assert not _find(find_conflicts_and_gaps(ch, _rows(ch, art), art, None), "exact text")


def test_sample_email_questions(art, sample_email):
    changes = extract_changes(sample_email)
    qs = find_conflicts_and_gaps(changes, _rows(changes, art), art, None, sample_email)
    assert all(isinstance(q, Question) for q in qs)
    assert [q.id for q in qs] == [f"Q{i}" for i in range(1, len(qs) + 1)]
    assert _find(qs, "vegan") and not _find(qs, "vegan")[0].blocking
    assert _find(qs, "added sugar") and _find(qs, "barcode")
    assert not _find(qs, "can't find")


def test_conflicting_weights_in_email(art, email_variants):
    if "conflict" not in email_variants:
        pytest.skip("variant missing")
    text = email_variants["conflict"]
    changes = extract_changes(text)
    [q] = [q for q in find_conflicts_and_gaps(changes, _rows(changes, art), art, None, text)
           if q.kind == "conflict" and "weight" in q.text]
    assert "500" in q.text and "600" in q.text and q.blocking


def test_missing_copy_is_asked(art, email_variants):
    if "missing_info" not in email_variants:
        pytest.skip("variant missing")
    text = email_variants["missing_info"]
    changes = extract_changes(text)
    assert _find(find_conflicts_and_gaps(changes, _rows(changes, art), art, None, text), "exact new text")


def test_not_found_and_spec_conflict(art):
    ch = [_ch(element_type="claim", target_hint="Sweetened with honey", old_value="Sweetened with honey"),
          _ch(id="C2", element_type="net_weight", target_hint="480 g", old_value="480 g", new_value="600 g")]
    spec = SpecSheet(fields={"net_weight": "480 g"})
    qs = find_conflicts_and_gaps(ch, [], art, spec)
    assert _find(qs, "can't find") and _find(qs, "spec sheet says 480 g")


def test_every_needs_input_row_gets_a_question(art):
    row = BriefRow(id="R1", element="Odd thing", element_type="other", current_value="480g", new_value=None,
                   location_text="x", reason="unknown", source_type="inferred", source_ref="s", needs_input=True)
    qs = find_conflicts_and_gaps([], [row], art, None)
    assert len(qs) == 1 and row.question_ids == ["Q1"]


def test_no_changes_no_questions(art):
    assert find_conflicts_and_gaps([], [], art, None) == []


def test_print_readiness_warnings(art, sample_email):
    changes = extract_changes(sample_email)
    rows = _rows(changes, art)
    qs = find_conflicts_and_gaps(changes, rows, art, None, sample_email)
    w = " ".join(print_readiness_warnings(rows, qs)).lower()
    assert "barcode" in w and "nutrition" in w and "blocking" in w
    assert print_readiness_warnings([], []) == []
