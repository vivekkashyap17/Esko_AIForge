"""Anti-hallucination guard (TEST.md P3 gate)."""
from __future__ import annotations

import pytest

from app.ai.guard import GUARD_REF, verify_rows
from app.schemas import BriefRow, Evidence


def _row(current, new="x", **kw):
    base = dict(id="R1", element="Allergen", element_type="allergen_statement", current_value=current,
                new_value=new, location_text="Back", reason="r", source_type="inferred", source_ref="s",
                confidence=0.8)
    base.update(kw)
    return BriefRow(**base)


def test_fake_current_value_is_flagged(sample_artwork):
    [r] = verify_rows([_row("Contains peanuts")], sample_artwork)
    assert r.verified_on_artwork is False
    assert r.confidence == pytest.approx(0.4)
    assert any(e.ref == GUARD_REF and "Not found" in e.text for e in r.evidence)


def test_real_current_value_passes(sample_artwork):
    rows = verify_rows([_row("480g"), _row("Start tapping, swishing & shaking your tail fins!")], sample_artwork)
    assert all(r.verified_on_artwork and r.confidence == 0.8 for r in rows)


def test_new_value_none_needs_input(sample_artwork):
    [r] = verify_rows([_row("Calories 166", new=None, needs_input=False)], sample_artwork)
    assert r.needs_input is True


def test_guard_is_idempotent_and_pure(sample_artwork):
    original = _row("Contains peanuts")
    once = verify_rows([original], sample_artwork)
    twice = verify_rows(once, sample_artwork)
    assert twice[0].confidence == pytest.approx(0.4)             # not halved again
    assert original.confidence == 0.8 and original.evidence == []   # input untouched


def test_placeholders_and_images_are_skipped(sample_artwork):
    rows = verify_rows([_row("[barcode graphic]", element_type="barcode"),
                        _row("[image] honey dipper", element_type="image"), _row(None, new="New claim")],
                       sample_artwork)
    assert all(r.verified_on_artwork and r.confidence == 0.8 for r in rows)


def test_invented_number_in_inferred_row_is_removed(sample_artwork):
    r = _row("Calories 166", new="Calories 180",
             evidence=[Evidence(kind="artwork", text="Calories 166", ref="B0_20")])
    [out] = verify_rows([r], sample_artwork)
    assert out.new_value is None and out.needs_input
    ok = _row("480g", new="600g", evidence=[Evidence(kind="email", text="from 480 g to 600 g")])
    assert verify_rows([ok], sample_artwork)[0].new_value == "600g"


def test_email_rows_keep_numbers_from_user(sample_artwork):
    r = _row("480g", new="600g", source_type="user_answer")
    assert verify_rows([r], sample_artwork)[0].new_value == "600g"


def test_empty_and_bad_input(sample_artwork):
    assert verify_rows([], sample_artwork) == []
    with pytest.raises(TypeError):
        verify_rows([], None)
