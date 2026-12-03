"""verify/diff.py on small synthetic artworks."""
from __future__ import annotations

from app.schemas import ArtworkModel, BBox, Brief, BriefRow, DoNotChange, TextBlock
from app.verify.diff import verify_revision


def _art(*texts: str) -> ArtworkModel:
    return ArtworkModel(job_id="v", source_file="v.pdf", pages=[], blocks=[
        TextBlock(id=f"B0_{i}", text=t, size=10, bbox=BBox(page=0, x0=0, y0=20 * i, x1=100, y1=20 * i + 10))
        for i, t in enumerate(texts, 1)])


def _row(rid, cur, new, status="accepted") -> BriefRow:
    return BriefRow(id=rid, element="e", element_type="other", current_value=cur, new_value=new,
                    location_text="x", reason="r", source_type="email", source_ref="Email", status=status)


def _brief(*rows, dnc=()) -> Brief:
    return Brief(job_id="v", rows=list(rows), do_not_change=list(dnc))


OLD = _art("480g", "Start tapping!", "DANCING FISH")


def test_applied_not_applied_partial_and_cannot_verify():
    brief = _brief(_row("R1", "480g", "600g"), _row("R2", "Start tapping!", "Berry good mornings"),
                   _row("R3", "[barcode graphic]", "[EMPTY PLACEHOLDER] pending"),
                   _row("R4", "Honey", None), _row("R5", "x", "y", status="rejected"))
    rep = verify_revision(brief, OLD, _art("600g", "Start tapping!", "DANCING FISH"))
    got = {r.row_id: r.status for r in rep.results}
    assert got == {"R1": "applied", "R2": "not_applied", "R3": "cannot_verify", "R4": "cannot_verify"}
    partial = verify_revision(_brief(_row("R1", "480g", "600g")), OLD, _art("600g", "480g"))
    assert partial.results[0].status == "partially_applied"


def test_unexpected_do_not_change():
    d = DoNotChange(id="D1", element="Brand", current_value="DANCING FISH", location_text="x", reason="r")
    rep = verify_revision(_brief(dnc=[d]), OLD, _art("600g", "DANCING FROG"))
    assert rep.unexpected_changes and rep.unexpected_changes[0].startswith("D1")
    assert verify_revision(_brief(dnc=[d]), OLD, OLD).unexpected_changes == []


def test_empty_inputs():
    rep = verify_revision(_brief(), OLD, _art())
    assert rep.results == [] and rep.unexpected_changes == []
