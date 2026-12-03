"""P4 (Narayan): copy-ready agency email."""
from __future__ import annotations

from app.dev_mocks import mock_brief
from app.export.agency_email import render_agency_email


def _accept_all(brief):
    for r in brief.rows:
        r.status = "accepted"
    return brief


def test_contains_every_accepted_row():
    brief = _accept_all(mock_brief())
    text = render_agency_email(brief)
    for r in brief.rows:
        assert f"[{r.id}]" in text and r.element in text
        if r.new_value:
            assert r.new_value in text
    assert text.startswith("Subject: Artwork revision brief – Dancing Fish Berry Crunch Granola (12 changes)")
    assert "None" not in text


def test_rejected_rows_left_out():
    brief = _accept_all(mock_brief())
    brief.rows[6].status = "rejected"
    text = render_agency_email(brief)
    assert f"[{brief.rows[6].id}]" not in text and "(11 changes)" in text


def test_needs_input_never_guessed():
    text = render_agency_email(mock_brief())
    block = text.split("[R4]")[1].split("\n\n")[0]
    assert "TO BE CONFIRMED" in block
    assert "STILL TO BE CONFIRMED" in text and "- [R7]" in text


def test_dnc_questions_and_warnings():
    brief = mock_brief()
    brief.warnings.append("Spec sheet still says net weight '480g' … Update the spec sheet too.")
    text = render_agency_email(brief)
    for d in brief.do_not_change:
        assert d.current_value in text
    assert "DO NOT CHANGE" in text and "OPEN QUESTIONS" in text
    assert "Do not send to print: barcode pending from GS1." in text
    assert "Spec sheet still says" not in text                 # internal housekeeping, not for the agency


def test_draft_vs_finalized():
    brief = mock_brief()
    assert "DRAFT" in render_agency_email(brief)
    assert "(not yet approved" in render_agency_email(brief)
    brief = _accept_all(brief)
    brief.finalized = True
    for q in brief.questions:
        q.answer = "ok"
    text = render_agency_email(brief)
    assert "DRAFT" not in text and "not yet approved" not in text and "OPEN QUESTIONS" not in text


def test_empty_brief():
    from app.schemas import Brief
    text = render_agency_email(Brief(job_id="x"))
    assert "No changes are requested" in text and "(0 changes)" in text
