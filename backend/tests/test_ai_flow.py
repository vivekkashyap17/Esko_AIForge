"""Impact, vision, do-not-change, plus the P3 gate checks over a mini mock pipeline:
every ai function returns schema-valid output offline, and no inferred row holds a
number that is not in the email, artwork, spec, rules output or a user answer."""
from __future__ import annotations

import pytest
from PIL import Image

from app.ai import llm_client
from app.ai.conflicts import find_conflicts_and_gaps, print_readiness_warnings
from app.ai.do_not_change import build_do_not_change
from app.ai.element_labeler import label_elements
from app.ai.email_extractor import extract_changes
from app.ai.email_rows import build_email_rows
from app.ai.guard import verify_rows
from app.ai.impact import infer_impacts
from app.ai.locator import locate
from app.ai.textutil import numbers_in
from app.ai.vision import detect_imagery, image_rows, imagery_keywords
from app.rules.ripple import apply_ripple_rules
from app.schemas import (ArtworkElement, ArtworkModel, Brief, BriefRow, ChangeRequest, DoNotChange,
                         Question)


@pytest.fixture(scope="module")
def art(sample_artwork):
    a = sample_artwork.model_copy(deep=True)
    a.elements = label_elements(a)
    return a


def _brief(art, email):
    changes = extract_changes(email)
    rows = build_email_rows(changes, art) + apply_ripple_rules(changes, art, None)
    for i, r in enumerate(rows, 1):
        r.id = f"R{i}"
    rows += infer_impacts(changes, art, rows)
    rows = verify_rows(rows, art)
    qs = find_conflicts_and_gaps(changes, rows, art, None, email)
    return Brief(job_id="t", changes=changes, rows=rows, questions=qs,
                 do_not_change=build_do_not_change(art, rows), warnings=print_readiness_warnings(rows, qs))


# ---------- impact ----------
def _ch(**kw):
    base = dict(id="C1", element_type="ingredients", action="replace", target_hint="honey", old_value="honey",
                new_value="date syrup", email_quote="replacing the honey with date syrup", email_line=2)
    base.update(kw)
    return ChangeRequest(**base)


def test_impact_flags_added_sugar_claim(art):
    rows = infer_impacts([_ch()], art, [])
    assert [r.current_value for r in rows] == ["NO ADDED SUGAR"]
    r = rows[0]
    assert r.source_type == "inferred" and r.new_value is None and r.needs_input and "C1" in r.reason


def test_impact_rules_also_run_with_a_real_llm(art, monkeypatch, tmp_path):
    """BUG-22: with a real LLM the 'NO ADDED SUGAR' claim row (A7) depended on the model; Gemini Flash-Lite
    returned [] in 4 of 4 demo runs. The deterministic checks now run in both modes; the LLM only adds."""
    monkeypatch.setenv("MOCK_AI", "0")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr(llm_client, "_call_provider", lambda *a: "[]")
    rows = infer_impacts([_ch()], art, [])
    assert [r.current_value for r in rows] == ["NO ADDED SUGAR"] and rows[0].needs_input


def test_impact_skips_covered_and_empty(art):
    first = infer_impacts([_ch()], art, [])
    assert infer_impacts([_ch()], art, first) == []
    assert infer_impacts([], art, []) == []


def test_impact_llm_ids_and_numbers_are_checked(art, monkeypatch, tmp_path):
    monkeypatch.setenv("MOCK_AI", "0")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    claim = next(e for e in art.elements if e.text == "GMO FREE")
    reply = (f'[{{"element_id":"E999","change_id":"C1","reason":"x"}},'
             f'{{"element_id":"{claim.id}","change_id":"C9","reason":"x"}},'
             f'{{"element_id":"{claim.id}","change_id":"C1","reason":"because C1","new_value":"GMO FREE 99%"}}]')
    monkeypatch.setattr(llm_client, "_call_provider", lambda *a: reply)
    rows = infer_impacts([_ch()], art, [])
    assert [x.current_value for x in rows] == ["NO ADDED SUGAR", "GMO FREE"]   # rule row (BUG-22), then the LLM's
    assert rows[1].new_value is None                                            # invented 99 dropped


# ---------- vision ----------
def test_imagery_keywords():
    assert imagery_keywords([_ch(), _ch(id="C2", action="update", old_value=None, target_hint="oil")]) == ["honey"]


def test_detect_imagery_offline_and_edges(tmp_path):
    img = tmp_path / "0.png"
    Image.new("RGB", (100, 80), "white").save(img)
    assert detect_imagery([str(img)], ["honey"]) == []
    assert detect_imagery([], ["honey"]) == [] and detect_imagery([str(img)], []) == []
    with pytest.raises(FileNotFoundError):
        detect_imagery([str(tmp_path / "9.png")], ["honey"])


def test_detect_imagery_converts_fractions_to_points(tmp_path, monkeypatch, art):
    monkeypatch.setenv("MOCK_AI", "0")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "d"))
    monkeypatch.setenv("RENDER_DPI", "144")
    img = tmp_path / "0.png"
    Image.new("RGB", (200, 100), "white").save(img)
    reply = ('[{"page":0,"label":"Honey dipper","keyword":"honey","x0":0.1,"y0":0.5,"x1":0.2,"y1":0.9},'
             '{"page":3,"label":"bad page","keyword":"honey","x0":0,"y0":0,"x1":1,"y1":1}]')
    monkeypatch.setattr(llm_client, "_call_provider", lambda *a: reply)
    [el] = detect_imagery([str(img)], ["honey"])
    assert el.element_type == "image" and el.id == "V1"
    assert (el.bbox.x0, el.bbox.y0, el.bbox.x1, el.bbox.y1) == pytest.approx((10, 25, 20, 45))
    [row] = image_rows([el], [_ch()], art)
    assert row.element_type == "image" and row.new_value is None and row.evidence[0].kind == "vision"


# ---------- do not change ----------
def test_do_not_change_sample(art, sample_email):
    b = _brief(art, sample_email)
    text = " | ".join(f"{d.element} {d.current_value}" for d in b.do_not_change).lower()
    for must in ("allergen", "berry crunch", "dancing fish", "store in a cool", "oven baked"):
        assert must in text
    for touched in ("480g", "start tapping", "no added sugar", "honey"):
        assert touched not in text
    assert [d.id for d in b.do_not_change] == [f"D{i}" for i in range(1, len(b.do_not_change) + 1)]


def test_do_not_change_edges(art):
    everything = build_do_not_change(art, [])
    assert len(everything) >= 10 and all(isinstance(d, DoNotChange) for d in everything)
    with pytest.raises(TypeError):
        build_do_not_change(None, [])


# ---------- P3 gate ----------
def test_every_ai_function_is_schema_valid_offline(art, sample_email):
    b = _brief(art, sample_email)
    Brief.model_validate(b.model_dump())
    assert all(isinstance(e, ArtworkElement) for e in label_elements(art))
    assert all(isinstance(e, ArtworkElement) for c in b.changes for e in locate(c, art))
    assert all(isinstance(r, BriefRow) for r in b.rows) and all(isinstance(q, Question) for q in b.questions)
    assert len(b.changes) == 5 and b.rows and b.questions and b.do_not_change and b.warnings


def test_needs_input_rows_all_have_questions(art, sample_email):
    b = _brief(art, sample_email)
    assert all(r.question_ids for r in b.rows if r.needs_input)


@pytest.mark.parametrize("variant", [None, "conflict", "missing_info", "extra_change", "irrelevant"])
def test_no_inferred_row_invents_a_number(art, sample_email, email_variants, variant):
    if variant and variant not in email_variants:
        pytest.skip("variant missing")
    email = sample_email if variant is None else email_variants[variant]
    b = _brief(art, email)
    sources = [email] + [blk.text for blk in art.blocks] + [e.text for r in b.rows for e in r.evidence
                                                            if e.kind in ("rule", "spec", "user_answer")]
    known = {n for s in sources for n in numbers_in(s)}
    for r in b.rows:
        if r.source_type == "inferred" and r.new_value:
            assert set(numbers_in(r.new_value)) <= known, (r.id, r.new_value)
