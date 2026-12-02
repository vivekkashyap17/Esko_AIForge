"""P2: apply_ripple_rules on hand-made ChangeRequests (sample artwork + synthetic)."""
from __future__ import annotations

import pytest

from app.rules.ripple import PLACEHOLDER, apply_ripple_rules
from app.schemas import ArtworkElement, ArtworkModel, BBox, ChangeRequest, PageInfo, SpecSheet, TextBlock

TAGLINE = "Start tapping, swishing & shaking your tail fins!"
NEW_TAGLINE = "Berry good mornings start with a splash of crunch"


def _changes() -> list[ChangeRequest]:
    c = ChangeRequest
    return [
        c(id="C1", element_type="net_weight", action="replace", target_hint="480 g", old_value="480 g",
          new_value="600 g", email_quote="from 480 g to 600 g"),
        c(id="C2", element_type="ingredients", action="replace", target_hint="oil", new_value="sunflower oil",
          email_quote="the oil is now sunflower oil only", email_line=2),
        c(id="C3", element_type="ingredients", action="replace", target_hint="honey", old_value="honey",
          new_value="date syrup", email_quote="replacing the honey with date syrup", email_line=2),
        c(id="C4", element_type="tagline", action="replace", target_hint=TAGLINE, old_value=TAGLINE,
          new_value=NEW_TAGLINE, email_quote="remove the line", email_line=3),
        c(id="C5", element_type="barcode", action="leave_empty", target_hint="barcode",
          email_quote="leave that empty for now", email_line=4),
    ]


def _by_type(rows, t):
    return [r for r in rows if r.element_type == t]


@pytest.fixture(scope="module")
def rows(sample_artwork):
    return apply_ripple_rules(_changes(), sample_artwork, None)


def test_weight_rows_cover_every_occurrence(rows, sample_artwork):              # P2 gate
    weight = _by_type(rows, "net_weight")
    on_art = [b for b in sample_artwork.blocks if "480" in b.text]
    assert len(weight) == len(on_art) == 1
    r = weight[0]
    assert (r.current_value, r.new_value, r.needs_input) == ("480g", "600g", False)
    rule_text = " ".join(e.text for e in r.evidence if e.kind == "rule")
    assert "21.2 OZ (1 LB 5.2 OZ)" in rule_text and r.bboxes and r.location_text.startswith("Back panel")


def test_servings_row_needs_input_with_candidates(rows):                      # P2 gate
    (s,) = _by_type(rows, "servings")
    assert s.current_value == "8 servings per container"
    assert s.new_value is None and s.needs_input             # "Serving size 85" has no unit → no guess
    cand = " ".join(e.text for e in s.evidence if e.kind == "rule")
    assert "About 7" in cand and "'10'" in cand


def test_nutrition_values_row(rows):                                          # P2 gate
    nf = _by_type(rows, "nutrition_facts")
    main = [r for r in nf if r.element.startswith("Nutrition Facts")]
    assert len(main) == 1 and main[0].new_value is None and main[0].needs_input
    assert main[0].current_value == "Calories 166" and main[0].related_change_id == "C2"
    assert any(r.element.startswith("Front-of-pack") and r.current_value == "46kcal" for r in nf)


def test_barcode_placeholder_row(rows):                                       # P2 gate
    (b,) = _by_type(rows, "barcode")
    assert b.new_value == PLACEHOLDER and not b.needs_input and b.bboxes
    assert "NOT print-ready" in b.reason


def test_tagline_row_with_fit_note(rows):
    (t,) = _by_type(rows, "tagline")
    assert t.current_value == TAGLINE and t.new_value == NEW_TAGLINE
    assert any(e.ref == "rule:text_fit" and "characters" in e.text for e in t.evidence)


def test_every_row_has_evidence_and_no_invented_numbers(rows):
    for r in rows:
        assert r.evidence and r.source_type == "inferred" and r.id.startswith("R")
        if r.new_value is None:
            assert r.needs_input


# ---------- synthetic ----------
def _art(texts, elements=()) -> ArtworkModel:
    blocks = [TextBlock(id=f"B0_{i}", text=t, size=9, panel="back",
                        bbox=BBox(page=0, x0=10, y0=20 * i, x1=10 + 6 * len(t), y1=20 * i + 10))
              for i, t in enumerate(texts, 1)]
    return ArtworkModel(job_id="s", source_file="s.pdf", blocks=blocks, elements=list(elements),
                        pages=[PageInfo(page=0, width=500, height=500, image_url="", image_width=1, image_height=1)])


def test_us_weight_mirrored_and_servings_computed_from_spec():
    art = _art(["NET WT 16.9 OZ (1 LB 0.9 OZ) 480g", "About 9 servings per container", "Serving size 2/3 cup"])
    spec = SpecSheet(fields={"serving_size": "55 g"})
    rows = apply_ripple_rules(_changes()[:1], art, spec)
    assert _by_type(rows, "net_weight")[0].new_value == "NET WT 21.2 OZ (1 LB 5.2 OZ) 600g"
    s = _by_type(rows, "servings")[0]
    assert s.new_value == "About 11 servings per container" and any(e.kind == "spec" for e in s.evidence)


def test_weight_change_without_barcode_change_asks_about_gtin():
    bc = ArtworkElement(id="G1", element_type="barcode", label="Barcode", text="",
                        bbox=BBox(page=0, x0=10, y0=200, x1=90, y1=240))
    rows = apply_ripple_rules(_changes()[:1], _art(["480g"], [bc]), None)
    (b,) = _by_type(rows, "barcode")
    assert b.new_value is None and b.needs_input and "GTIN" in b.reason


def test_unknown_new_weight_is_not_guessed():
    ch = _changes()[0].model_copy(update={"new_value": None})
    (w,) = apply_ripple_rules([ch], _art(["480g"]), None)
    assert w.new_value is None and w.needs_input


def test_no_changes_and_missing_targets():
    assert apply_ripple_rules([], _art(["480g"]), None) == []
    rows = apply_ripple_rules(_changes()[4:], _art(["Nothing relevant"]), None)   # barcode not on artwork
    assert rows[0].bboxes == [] and not rows[0].verified_on_artwork
