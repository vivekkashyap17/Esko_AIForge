"""P4 (Narayan): brief → XLSX."""
from __future__ import annotations

from openpyxl import load_workbook

from app.dev_mocks import mock_brief
from app.export.brief_xlsx import REQUIRED_COLUMNS, SHEETS, render_brief_xlsx
from app.export.common import NEEDS_INPUT
from app.schemas import Brief


def _wb(tmp_path, brief):
    out = render_brief_xlsx(brief, str(tmp_path / "sub" / "brief.xlsx"))
    assert out.endswith("brief.xlsx")
    return load_workbook(out)


def test_four_sheets_and_required_columns(tmp_path):
    wb = _wb(tmp_path, mock_brief())
    assert tuple(wb.sheetnames) == SHEETS == ("Brief", "Do not change", "Questions and answers", "Warnings")
    header = [c.value for c in wb["Brief"][1]]
    for col in REQUIRED_COLUMNS:
        assert col in header
    for extra in ("Status", "Confidence", "Source type"):
        assert extra in header


def test_every_row_and_values(tmp_path):
    brief = mock_brief()
    ws = _wb(tmp_path, brief)["Brief"]
    header = [c.value for c in ws[1]]
    rows = {r[0]: dict(zip(header, r)) for r in ws.iter_rows(min_row=2, values_only=True)}
    assert list(rows) == [r.id for r in brief.rows]
    r1 = rows["R1"]
    assert r1["Current value"] == "NET WT 16.9 OZ (1 LB 0.9 OZ) 480g"
    assert r1["New value"] == "NET WT 21.2 OZ (1 LB 5.2 OZ) 600g"
    assert r1["Source type"] == "Requested in email" and r1["Status"] == "Accepted"
    assert rows["R4"]["New value"] == NEEDS_INPUT and rows["R4"]["Needs input"] == "Yes"
    assert rows["R12"]["Verified on artwork"] == "No"


def test_styling_freeze_and_amber(tmp_path):
    ws = _wb(tmp_path, mock_brief())["Brief"]
    assert ws.freeze_panes == "A2"
    assert ws["A1"].font.bold
    assert ws["A2"].alignment.wrap_text
    r4 = next(r for r in ws.iter_rows(min_row=2) if r[0].value == "R4")
    assert r4[3].fill.fgColor.rgb.endswith("FFF4E5")


def test_other_sheets(tmp_path):
    brief = mock_brief()
    brief.questions[0].answer = "Leave as TBD placeholder"
    wb = _wb(tmp_path, brief)
    dnc = [r[0] for r in wb["Do not change"].iter_rows(min_row=2, values_only=True)]
    assert dnc == [d.id for d in brief.do_not_change]
    qa = list(wb["Questions and answers"].iter_rows(min_row=2, values_only=True))
    assert [q[0] for q in qa] == [q.id for q in brief.questions]
    assert qa[0][3] == "Leave as TBD placeholder" and qa[1][3] == "(not answered yet)"
    warns = [r[1] for r in wb["Warnings"].iter_rows(min_row=2, max_row=3, values_only=True)]
    assert warns == brief.warnings


def test_rejected_row_greyed_and_formula_text_kept(tmp_path):
    brief = mock_brief()
    brief.rows[1].status = "rejected"
    brief.rows[2].new_value = "=HYPERLINK(\"http://x\")"
    ws = _wb(tmp_path, brief)["Brief"]
    assert ws["A3"].font.strike
    assert ws["D4"].data_type == "s" and ws["D4"].value.startswith("=HYPERLINK")


def test_empty_brief(tmp_path):
    wb = _wb(tmp_path, Brief(job_id="empty"))
    assert wb["Brief"].max_row == 1
    assert wb["Warnings"]["B2"].value == "No warnings."
