"""email_extractor: offline (MOCK_AI=1) + code checks on LLM output + real-LLM gate tests."""
from __future__ import annotations

import pytest

from app.ai import llm_client
from app.ai.email_extractor import clean_changes, extract_changes
from app.ai.llm_models import RawChange
from app.schemas import ChangeRequest

EXPECTED_TYPES = ["net_weight", "ingredients", "ingredients", "tagline", "barcode"]


def _types(changes):
    return [c.element_type for c in changes]


# ---------- offline ----------
def test_sample_email_gives_five_atomic_changes(sample_email):
    changes = extract_changes(sample_email)
    assert _types(changes) == EXPECTED_TYPES
    assert [c.id for c in changes] == ["C1", "C2", "C3", "C4", "C5"]
    assert all(isinstance(c, ChangeRequest) for c in changes)
    assert all(c.email_quote in sample_email for c in changes)


def test_sample_values(sample_email):
    c = {ch.id: ch for ch in extract_changes(sample_email)}
    assert (c["C1"].old_value, c["C1"].new_value) == ("480 g", "600 g")
    assert c["C2"].new_value == "sunflower oil" and c["C2"].target_hint == "oil"
    assert (c["C3"].old_value, c["C3"].new_value) == ("honey", "date syrup")
    assert c["C4"].action == "replace" and c["C4"].new_value == "Berry good mornings start with a splash of crunch"
    assert c["C5"].action == "leave_empty" and c["C5"].new_value is None
    assert [ch.email_line for ch in c.values()] == [1, 2, 2, 3, 4]


def test_variants(email_variants):
    if len(email_variants) < 4:
        pytest.skip("email variants missing")
    missing = extract_changes(email_variants["missing_info"])
    assert next(c for c in missing if c.element_type == "tagline").new_value is None
    conflict = extract_changes(email_variants["conflict"])
    assert next(c for c in conflict if c.element_type == "net_weight").new_value == "500 g"
    extra = extract_changes(email_variants["extra_change"])
    allergen = next(c for c in extra if c.element_type == "allergen_statement")
    assert allergen.action == "add" and "sesame" in allergen.new_value.lower()
    assert extract_changes(email_variants["irrelevant"]) == []


def test_empty_email():
    assert extract_changes("") == [] and extract_changes("   \n") == []


def test_bad_input():
    with pytest.raises(TypeError):
        extract_changes(None)


# ---------- code checks (clean_changes) ----------
EMAIL = "Hi. We move Oat Bites from 300 g to 350 g. Please leave the barcode blank."


def test_clean_repairs_a_near_verbatim_quote():
    raw = RawChange(element_type="net_weight", action="replace", target_hint="300 g", old_value="300 g",
                    new_value="350 g", email_quote="We move Oat Bites from 300g to 350g", email_line=2)
    [c] = clean_changes([raw], EMAIL)
    assert c.email_quote in EMAIL and c.email_line == 2


def test_clean_drops_an_invented_quote():
    raw = RawChange(element_type="claim", action="add", target_hint="vegan",
                    email_quote="Please add a vegan logo on the front", email_line=1)
    assert clean_changes([raw], EMAIL) == []


def test_clean_nulls_invented_numbers_and_dedupes():
    raw = RawChange(element_type="net_weight", action="replace", target_hint="300 g", old_value="300 g",
                    new_value="12.3 oz", email_quote="We move Oat Bites from 300 g to 350 g.", email_line=2)
    out = clean_changes([raw, raw], EMAIL)
    assert len(out) == 1 and out[0].new_value is None and out[0].old_value == "300 g"


def test_clean_drops_only_and_just_from_ingredient_values():
    """BUG-23: Gemini gave 'Sunflower Oil Only' for "the oil is now sunflower oil only"."""
    email = "The oil is now sunflower oil only. Use just rapeseed oil in the bars."
    raws = [RawChange(element_type="ingredients", action="replace", target_hint="oil", new_value=v,
                      email_quote=q, email_line=i) for i, (v, q) in
            enumerate([("Sunflower Oil Only", "The oil is now sunflower oil only."),
                       ("just rapeseed oil", "Use just rapeseed oil in the bars.")], 1)]
    assert [c.new_value for c in clean_changes(raws, email)] == ["Sunflower Oil", "rapeseed oil"]
    tag = RawChange(element_type="tagline", action="replace", target_hint="x", new_value="Only the best",
                    email_quote="The oil is now sunflower oil only.", email_line=1)
    assert clean_changes([tag], email)[0].new_value == "Only the best"        # copy is never trimmed


def test_clean_keeps_the_first_of_two_contradicting_weights():
    """BUG-24: for conflict.txt (500 g, then '600 g pack') Gemini returned 2 net_weight changes → 2 weight rows
    and duplicate / wrong questions. The prompt says: extract the first statement; the conflict check asks."""
    email = "We move it from 480 g to 500 g. The new 600 g pack goes to print."
    raws = [RawChange(element_type="net_weight", action="replace", target_hint="480 g", old_value="480 g",
                      new_value="500 g", email_quote="We move it from 480 g to 500 g.", email_line=1),
            RawChange(element_type="net_weight", action="update", target_hint="480 g", new_value="600 g",
                      email_quote="The new 600 g pack goes to print.", email_line=2)]
    out = clean_changes(raws, email)
    assert [(c.id, c.new_value) for c in out] == [("C1", "500 g")]


def test_clean_text_that_is_being_replaced_is_not_a_plain_removal():
    """BUG-25: "remove the line X as marketing is replacing it with a new line, which they will share later" →
    Gemini said action 'remove', so the brief told the designer to delete the line ([REMOVE], 95 %, no question).
    It is a replace whose new copy is not known yet (prompt rule): new_value null → needs input + question."""
    email = 'Please remove the line "Fun for all!" as marketing is replacing it with a new line, which they will share later.'
    raw = RawChange(element_type="tagline", action="remove", target_hint="Fun for all!", old_value="Fun for all!",
                    email_quote=email, email_line=1)
    [c] = clean_changes([raw], email)
    assert (c.action, c.new_value) == ("replace", None)
    short = raw.model_copy(update={"email_quote": 'Please remove the line "Fun for all!"'})   # quote stops early
    assert clean_changes([short], email)[0].action == "replace"                    # the whole sentence counts
    plain = "Please remove the line \"Fun for all!\" from the back."
    [d] = clean_changes([raw.model_copy(update={"email_quote": plain})], plain)
    assert d.action == "remove"                                                 # a real removal stays one


def test_llm_path_uses_code_checks(monkeypatch, tmp_path):
    monkeypatch.setenv("MOCK_AI", "0")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    reply = ('[{"element_type":"barcode","action":"leave_empty","target_hint":"barcode",'
             '"email_quote":"Please leave the barcode blank.","email_line":3},'
             '{"element_type":"claim","action":"add","target_hint":"x","email_quote":"made up","email_line":1}]')
    monkeypatch.setattr(llm_client, "_call_provider", lambda *a: reply)
    out = extract_changes(EMAIL)
    assert [(c.id, c.element_type) for c in out] == [("C1", "barcode")]


# ---------- real LLM (TEST.md P3 gate) ----------
@pytest.mark.llm
def test_real_llm_sample_email_five_verbatim_changes(sample_email):
    changes = extract_changes(sample_email)
    assert len(changes) == 5
    assert sorted(_types(changes)) == sorted(EXPECTED_TYPES)
    assert all(c.email_quote in sample_email for c in changes)


@pytest.mark.llm
def test_real_llm_is_stable_over_three_runs(sample_email, monkeypatch):
    monkeypatch.setenv("LLM_NO_CACHE", "1")              # really call the model 3 times
    runs = [[(c.element_type, c.action) for c in extract_changes(sample_email)] for _ in range(3)]
    assert len(runs[0]) == 5 and runs[0] == runs[1] == runs[2]


@pytest.mark.llm
def test_real_llm_irrelevant_email(email_variants):
    assert extract_changes(email_variants["irrelevant"]) == []


@pytest.mark.llm
def test_real_llm_conflict_email_gives_conflict_question(email_variants, sample_artwork):
    from app.ai.conflicts import find_conflicts_and_gaps
    text = email_variants["conflict"]
    changes = extract_changes(text)
    qs = find_conflicts_and_gaps(changes, [], sample_artwork, None, text)
    assert any(q.kind == "conflict" and "500" in q.text and "600" in q.text for q in qs)
