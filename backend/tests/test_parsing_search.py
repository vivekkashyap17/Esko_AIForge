"""P2: normalisation, find_occurrences and best_match (real sample + synthetic)."""
from __future__ import annotations

import pytest

from app.parsing.search import best_match, block_ids, find_occurrences, normalize, score
from app.schemas import ArtworkModel, BBox, TextBlock

TAGLINE = "Start tapping, swishing & shaking your tail fins"


def _art(*lines: tuple[str, float, float]) -> ArtworkModel:
    blocks = [TextBlock(id=f"B0_{i}", text=t, size=10, bbox=BBox(page=0, x0=x, y0=y, x1=x + 6 * len(t), y1=y + 10))
              for i, (t, x, y) in enumerate(lines, 1)]
    return ArtworkModel(job_id="t", source_file="t.pdf", pages=[], blocks=blocks)


# ---------- normalize / score ----------
@pytest.mark.parametrize("a,b", [("480g", "480 g"), ("480 G", "480g"), ("“Hi” – ‘there’", '"hi" - \'there\''),
                                 ("fish & chips", "Fish and chips"), ("  a \n b ", "a b")])
def test_normalize_equivalences(a, b):
    assert normalize(a) == normalize(b)


def test_score_numbers_must_match_exactly():
    assert score("480g", "net wt 480g") == 100
    assert score("480g", "net wt 180g") == 0
    assert score("oil", "soil mix") == 0          # short words: whole word only
    assert score("", "x") == 0


# ---------- sample artwork (P2 gate) ----------
def test_480_variants_find_every_answer_key_occurrence(sample_artwork, answer_key):
    expected = [r for r in answer_key["rows"] if r["id"] == "K1"][0]
    results = {q: [b.id for b in find_occurrences(sample_artwork, q)] for q in ("480 g", "480g", "480 G")}
    assert results["480 g"] == results["480g"] == results["480 G"]
    hits = find_occurrences(sample_artwork, "480 g")
    assert [h.text for h in hits] == [expected["current_text"]]
    x0, y0, x1, y1 = expected["bbox_pt"]
    h = hits[0].bbox
    assert h.x0 < x1 and x0 < h.x1 and h.y0 < y1 and y0 < h.y1      # overlaps the hand-checked box


@pytest.mark.parametrize("query", [TAGLINE, TAGLINE + "!", TAGLINE.replace("&", "and"),
                                   TAGLINE.replace("&", "＆").upper()])
def test_tagline_found_across_three_lines(sample_artwork, query):
    hits = find_occurrences(sample_artwork, query)
    assert len(hits) == 1
    assert len(block_ids(hits[0])) == 3 and hits[0].text.startswith("Start tapping")


def test_answer_key_texts_are_found(sample_artwork, answer_key):
    for row in answer_key["rows"]:
        if row.get("current_text") and row.get("text_on_pdf", True) and row.get("on_artwork"):
            assert find_occurrences(sample_artwork, row["current_text"]), row["id"]


def test_best_match_scores(sample_artwork):
    block, s = best_match(sample_artwork, "Honey (1%)")
    assert s == 100 and "Honey" in block.text
    _, s = best_match(sample_artwork, "Contains peanuts")
    assert s < 88
    assert best_match(sample_artwork, "") == (None, 0)


# ---------- synthetic ----------
def test_multiple_occurrences_and_no_overlap():
    art = _art(("NET WT 480g", 0, 0), ("Other text", 0, 100), ("480g pack", 300, 0))
    hits = find_occurrences(art, "480 g")
    assert sorted(h.id for h in hits) == ["B0_1", "B0_3"]


def test_empty_and_bad_queries():
    art = _art(("hello", 0, 0))
    assert find_occurrences(art, "") == [] and find_occurrences(art, "   ") == []
    assert find_occurrences(_art(), "hello") == []
    with pytest.raises(TypeError):
        find_occurrences(art, None)
