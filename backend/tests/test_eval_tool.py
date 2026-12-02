"""P1 gate: eval/run_eval.py gives 100% on a perfect fake brief, 0% on an empty brief,
and counts false rows correctly. Also covers matching edge cases and the CLI."""
from __future__ import annotations

import copy
import json

import pytest

import run_eval
from run_eval import evaluate, fake_brief_from_key, norm


def _row(rid, etype, element, current, new, location="", **kw):
    return {"id": rid, "element": element, "element_type": etype, "current_value": current,
            "new_value": new, "location_text": location, "reason": kw.pop("reason", ""),
            "evidence": kw.pop("evidence", []), "needs_input": kw.pop("needs_input", new is None), **kw}


# ---------------- normalisation ----------------
@pytest.mark.parametrize("a,b", [("480 G", "480g"), ("NET WT 480 g", "net wt 480g"),
                                 ("swishing & shaking", "swishing and shaking"),
                                 ("“Berry”  good", '"berry" good')])
def test_norm_equivalences(a, b):
    assert norm(a) == norm(b)


def test_norm_bad_input():
    assert norm(None) == "" and norm(480) == "480"


# ---------------- the three gate cases ----------------
def test_perfect_brief_scores_100(answer_key):
    res = evaluate(fake_brief_from_key(answer_key), answer_key)
    assert res["recall"] == 1.0
    assert res["value_accuracy"] == 1.0
    assert res["false_rows"] == [] and res["duplicate_rows"] == []
    assert res["missing_rows"] == [] and res["questions_missing"] == []
    assert res["warnings_missing"] == [] and res["dnc_missing"] == []
    assert res["changes"]["found"] == res["changes"]["expected"] == 5


def test_perfect_brief_with_spec_needs_spec_warning(answer_key):
    brief = fake_brief_from_key(answer_key, spec_used=False)
    res = evaluate(brief, answer_key, spec_used=True)
    assert [m for m in res["warnings_missing"] if m.startswith("KW3")]
    res = evaluate(fake_brief_from_key(answer_key, spec_used=True), answer_key, spec_used=True)
    assert res["warnings_missing"] == []


def test_empty_brief_scores_0(answer_key):
    res = evaluate({"job_id": "x"}, answer_key)
    assert res["recall"] == 0.0 and res["matched_rows"] == 0
    assert res["value_accuracy"] == 0.0
    assert res["false_rows"] == [] and res["total_rows"] == 0
    assert len(res["missing_rows"]) == res["required_rows"] > 0
    assert res["changes"]["found"] == 0


def test_false_rows_counted(answer_key):
    brief = fake_brief_from_key(answer_key)
    brief["rows"] += [
        _row("J1", "other", "Lorem ipsum block", "Lorem ipsum", "Dolor"),
        _row("J2", "brand_logo", "Brand logo", "DANCING FISH", "New logo"),       # do-not-change item
        _row("J3", "allergen_statement", "Allergens", "CONTAINS: PEANUTS", "x"),  # invented
    ]
    res = evaluate(brief, answer_key)
    assert res["recall"] == 1.0
    assert sorted(res["false_rows"]) == ["J1", "J2", "J3"]


def test_duplicate_row_is_not_false(answer_key):
    brief = fake_brief_from_key(answer_key)
    brief["rows"].append(_row("D1", "net_weight", "Net weight again", "480 g", "600 g"))
    res = evaluate(brief, answer_key)
    assert res["duplicate_rows"] == ["D1"] and res["false_rows"] == []


def test_acceptable_extra_is_not_false(answer_key):
    brief = fake_brief_from_key(answer_key)
    brief["rows"].append(_row("V1", "claim", "Vegan claim", None, "Vegan"))
    assert evaluate(brief, answer_key)["false_rows"] == []


# ---------------- matching rules ----------------
def test_wrong_new_value_lowers_value_accuracy_not_recall(answer_key):
    brief = fake_brief_from_key(answer_key)
    k1 = next(r for r in brief["rows"] if r["element"] == "Fake K1")
    k1["new_value"] = "480g"                      # weight not updated
    res = evaluate(brief, answer_key)
    assert res["recall"] == 1.0 and "K1" in res["wrong_value_rows"]


def test_invented_number_for_must_ask_row_is_wrong(answer_key):
    brief = fake_brief_from_key(answer_key)
    k11 = next(r for r in brief["rows"] if r["element"] == "Fake K11")
    k11.update(new_value="Calories 250", needs_input=False)
    assert "K11" in evaluate(brief, answer_key)["wrong_value_rows"]


def test_one_ingredients_row_can_cover_oil_and_honey(answer_key):
    brief = fake_brief_from_key(answer_key)
    brief["rows"] = [r for r in brief["rows"] if r["element"] not in ("Fake K6", "Fake K8")]
    brief["rows"].append(_row("I1", "ingredients", "Ingredients list",
                              "OATS, CANOLA OIL, HONEY", "OATS, SUNFLOWER OIL, DATE SYRUP"))
    res = evaluate(brief, answer_key)
    assert res["recall"] == 1.0 and res["value_accuracy"] == 1.0 and res["false_rows"] == []


def test_panel_mismatch_prefers_correct_panel():
    base = {"element_types": ["net_weight"], "current_any": ["480"], "new_all": ["600"]}
    keys = [{**base, "id": "A", "panel": "front", "required": True},
            {**base, "id": "B", "panel": None, "required": False}]
    rows = [_row("S", "net_weight", "Net weight", "480g", "600g", "Right side panel"),
            _row("F", "net_weight", "Net weight", "480g", "600g", "Front panel, bottom")]
    assigned = run_eval.assign_rows(keys, rows)
    assert assigned["A"] == 1 and assigned["B"] == 0


def test_servings_accepts_ask_or_computed_value(answer_key):
    brief = fake_brief_from_key(answer_key)
    k3 = next(r for r in brief["rows"] if r["element"] == "Fake K3")
    for new, ok in [(None, True), ("About 7 servings per container", True),
                    ("10 servings per container", True), ("About 11 servings per container", False)]:
        k3.update(new_value=new, needs_input=new is None)
        assert ("K3" in evaluate(brief, answer_key)["wrong_value_rows"]) is not ok, new


def test_hallucinated_honey_claim_is_false_row(answer_key):
    """The artwork has no honey marketing copy (K9 on_artwork=false): such a row is invented."""
    brief = fake_brief_from_key(answer_key)
    brief["rows"].append(_row("H1", "claim", "Honey claim", "Sweetened with real honey", None))
    assert evaluate(brief, answer_key)["false_rows"] == ["H1"]


def test_text_fit_evidence_checked(answer_key):
    brief = fake_brief_from_key(answer_key)
    k12 = next(r for r in brief["rows"] if r["element"] == "Fake K12")
    k12["reason"] = "marketing asked"
    assert "K12" in evaluate(brief, answer_key)["evidence_missing"]
    k12["evidence"] = [{"kind": "rule", "text": "New line is 49 chars vs 49 chars"}]
    assert evaluate(brief, answer_key)["evidence_missing"] == []


def test_not_on_artwork_items_are_ignored(answer_key):
    key = copy.deepcopy(answer_key)
    for k in key["rows"]:
        if k["id"] == "K11":
            k["on_artwork"] = False
    res = evaluate({"rows": []}, key)
    assert all(not m.startswith("K11:") for m in res["missing_rows"])


def test_non_verbatim_email_quote_flagged(answer_key, sample_email):
    brief = {"changes": [{"id": "C1", "element_type": "net_weight", "target_hint": "480 g",
                          "email_quote": "we are moving Berry Crunch from 480 g to 600 g"},
                         {"id": "C2", "element_type": "barcode", "target_hint": "barcode",
                          "email_quote": "the barcode will be ready soon"}]}
    ch = evaluate(brief, answer_key, email_text=sample_email)["changes"]
    assert ch["non_verbatim_quotes"] == ["C2"] and ch["found"] == 2


def test_bad_brief_input_does_not_crash(answer_key):
    res = evaluate({"rows": [{"id": "R1"}], "questions": [{}], "do_not_change": [{}]}, answer_key)
    assert res["false_rows"] == ["R1"] and res["recall"] == 0.0


def test_dev_mock_brief_scores_reasonably(answer_key):
    """The P0 mock brief is shaped like a good answer, so it should score high."""
    from app.dev_mocks import MOCK_EMAIL, mock_brief
    res = evaluate(mock_brief().model_dump(mode="json"), answer_key, email_text=MOCK_EMAIL)
    assert res["recall"] >= 0.8 and res["changes"]["non_verbatim_quotes"] == []


# ---------------- CLI ----------------
def test_cli_brief_file(tmp_path, answer_key, capsys):
    path = tmp_path / "brief.json"
    path.write_text(json.dumps(fake_brief_from_key(answer_key)), encoding="utf-8")
    out = tmp_path / "res.json"
    assert run_eval.main(["--brief", str(path), "--json-out", str(out), "--min-recall", "0.8"]) == 0
    assert "Recall (required rows): 100%" in capsys.readouterr().out
    assert json.loads(out.read_text())["recall"] == 1.0


def test_cli_min_recall_fails_on_empty(tmp_path):
    path = tmp_path / "empty.json"
    path.write_text("{}", encoding="utf-8")
    assert run_eval.main(["--brief", str(path), "--min-recall", "0.8"]) == 1


def test_cli_demo_mock(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    assert run_eval.main(["--demo", "--mock"]) == 0
    assert "Recall" in capsys.readouterr().out
