"""element_labeler + locator + email_rows on the real sample parse (offline)."""
from __future__ import annotations

import pytest

from app.ai import llm_client
from app.ai.element_labeler import label_elements
from app.ai.email_extractor import extract_changes
from app.ai.email_rows import PLACEHOLDER, build_email_rows, split_items
from app.ai.locator import locate
from app.schemas import ArtworkElement, ArtworkModel, BBox, ChangeRequest, PageInfo, TextBlock


@pytest.fixture(scope="module")
def art(sample_artwork):
    a = sample_artwork.model_copy(deep=True)
    a.elements = label_elements(a)
    return a


def _by_type(els, t):
    return [e for e in els if e.element_type == t]


def _change(**kw):
    base = dict(id="C1", element_type="other", action="replace", target_hint="x", email_quote="q", email_line=1)
    base.update(kw)
    return ChangeRequest(**base)


def _tiny_art(*texts):
    blocks = [TextBlock(id=f"B0_{i}", text=t, size=10, panel="front",
                        bbox=BBox(page=0, x0=10, y0=10 + 30 * i, x1=200, y1=22 + 30 * i)) for i, t in enumerate(texts, 1)]
    return ArtworkModel(job_id="t", source_file="t.pdf", blocks=blocks,
                        pages=[PageInfo(page=0, width=300, height=300, image_url="", image_width=1, image_height=1)])


# ---------- labeler ----------
def test_labeler_finds_key_elements(art):
    els = art.elements
    assert _by_type(els, "net_weight")[0].text == "480g"
    assert _by_type(els, "ingredients")[0].text.startswith("INGREDIENTS:")
    assert "Honey (1%)" in _by_type(els, "ingredients")[0].text
    assert _by_type(els, "allergen_statement")[0].text.startswith("ALLERGEN INFORMATION")
    assert _by_type(els, "servings")[0].text == "8 servings per container Serving size 85"
    assert any(e.text == "NO ADDED SUGAR" for e in _by_type(els, "claim"))
    assert any(e.text == "Start tapping, swishing & shaking your tail fins!" for e in _by_type(els, "tagline"))
    assert any(e.id == "G1" for e in _by_type(els, "barcode"))          # parser graphic kept


def test_labeler_every_block_at_most_once_and_ids_real(art, sample_artwork):
    ids = [i for e in art.elements for i in e.block_ids]
    assert len(ids) == len(set(ids))
    assert set(ids) <= {b.id for b in sample_artwork.blocks}
    assert all(isinstance(e, ArtworkElement) for e in art.elements)


def test_labeler_empty_and_bad_input():
    empty = ArtworkModel(job_id="e", source_file="", pages=[], blocks=[])
    assert label_elements(empty) == []
    with pytest.raises(TypeError):
        label_elements({"blocks": []})


def test_labeler_llm_ids_are_checked(monkeypatch, tmp_path):
    monkeypatch.setenv("MOCK_AI", "0")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    reply = '[{"block_ids":["B0_1","B9_99"],"element_type":"product_name","label":"Name"}]'
    monkeypatch.setattr(llm_client, "_call_provider", lambda *a: reply)
    els = label_elements(_tiny_art("SUNNY OATS", "Just a line"))
    assert [(e.element_type, e.block_ids) for e in els] == [("product_name", ["B0_1"]), ("other", ["B0_2"])]


# ---------- locator ----------
def test_locate_weight_all_occurrences(art):
    found = locate(_change(element_type="net_weight", target_hint="480 g", old_value="480 g", new_value="600 g"), art)
    assert [e.text for e in found] == ["480g"] and found[0].element_type == "net_weight"


def test_locate_ingredient_word_gives_exact_line(art):
    found = locate(_change(element_type="ingredients", target_hint="honey", old_value="honey"), art)
    assert len(found) == 1 and "Honey" in found[0].text and found[0].element_type == "ingredients"


def test_locate_tagline_multiline(art):
    found = locate(_change(element_type="tagline", target_hint="Start tapping, swishing & shaking your tail fins!"), art)
    assert len(found) == 1 and len(found[0].block_ids) == 3


def test_locate_falls_back_to_element_type(art):
    found = locate(_change(element_type="barcode", action="leave_empty", target_hint="barcode"), art)
    assert [e.id for e in found] == ["G1"]


def test_locate_nothing_found(art):
    assert locate(_change(element_type="website_social", target_hint="www.example.org"), art) == []


def test_locate_bad_input(art):
    with pytest.raises(TypeError):
        locate("480 g", art)


# ---------- email rows ----------
def test_split_items_keeps_brackets():
    items = split_items("INGREDIENTS: Oats (79%), Vegetable Oil (Rapeseed, Sunflower), Honey (1%). Salt.")
    assert items == ["Oats (79%)", "Vegetable Oil (Rapeseed, Sunflower)", "Honey (1%)", "Salt"]


def test_email_rows_sample(art, sample_email):
    rows = build_email_rows(extract_changes(sample_email), art)
    pairs = [(r.current_value, r.new_value) for r in rows]
    assert ("480g", "600g") in pairs
    assert ("Vegetable Oil (Rapeseed and Sunflower in varying proportions)", "Sunflower Oil") in pairs
    assert ("Honey (1%)", "Date Syrup") in pairs                    # % is NOT carried over
    assert ("[barcode graphic]", PLACEHOLDER) in pairs
    tag = next(r for r in rows if r.element_type == "tagline")
    assert any(e.ref == "rule:text_fit" for e in tag.evidence)
    assert all(r.source_type == "email" and r.evidence[0].kind == "email" and r.bboxes for r in rows)


def test_email_rows_missing_copy_needs_input(art, email_variants):
    if "missing_info" not in email_variants:
        pytest.skip("variant missing")
    rows = build_email_rows(extract_changes(email_variants["missing_info"]), art)
    tag = next(r for r in rows if r.element_type == "tagline")
    assert tag.new_value is None and tag.needs_input


def test_email_rows_unlocated_change(art):
    rows = build_email_rows([_change(element_type="claim", target_hint="Gluten free since 1990")], art)
    assert rows[0].current_value is None and not rows[0].verified_on_artwork and rows[0].bboxes == []


def test_email_rows_allergen_add(art, email_variants):
    if "extra_change" not in email_variants:
        pytest.skip("variant missing")
    rows = build_email_rows(extract_changes(email_variants["extra_change"]), art)
    al = next(r for r in rows if r.element_type == "allergen_statement")
    assert al.current_value.endswith("Oats.") and al.new_value.endswith("May contain sesame")
