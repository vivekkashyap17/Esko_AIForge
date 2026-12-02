"""Score a RevBrief brief against the hand-made answer key (eval/answer_key.json).

Usage (from the repo root or backend/):
    python eval/run_eval.py --brief out.json [--key eval/answer_key.json] [--with-spec]
    python eval/run_eval.py --demo [--mock] [--min-recall 0.8] [--json-out result.json]

Prints recall of expected rows, value accuracy, false rows, questions, warnings,
do-not-change coverage and the missing items. Exit code 1 if --min-recall is not met.

Example (library use, e.g. in tests):
    >>> key = load_key()
    >>> evaluate(fake_brief_from_key(key), key)["recall"]
    1.0
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

EVAL_DIR = Path(__file__).resolve().parent
REPO_ROOT = EVAL_DIR.parent
DEFAULT_KEY = EVAL_DIR / "answer_key.json"
PANEL_WORDS = ("front", "back", "side", "left", "right", "top", "bottom")


# ---------------- normalisation / helpers ----------------
def norm(text: Any) -> str:
    """'480 G' -> '480g', curly quotes -> straight, '&' -> 'and', lower case."""
    s = str(text or "").lower()
    s = s.replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
    s = s.replace("&", " and ").replace("–", "-").replace("—", "-")
    s = re.sub(r"(\d)\s+(g|oz|lb|kg|ml)\b", r"\1\2", s)
    return re.sub(r"\s+", " ", s).strip()


def has_any(text: str, words: list[str]) -> bool:
    t = norm(text)
    return any(norm(w) in t for w in words)


def has_all(text: str, words: list[str]) -> bool:
    t = norm(text)
    return all(norm(w) in t for w in words)


def load_key(path: str | Path = DEFAULT_KEY) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _row_text(row: dict) -> str:
    return f"{row.get('element', '')} {row.get('current_value') or ''}"


def _row_panel_ok(krow: dict, row: dict, strict: bool) -> bool:
    if not krow.get("panel"):
        return True
    where = norm(f"{row.get('location_text', '')} {row.get('element', '')}")
    if norm(krow["panel"]) in where:
        return True
    return not strict and not any(p in where for p in PANEL_WORDS)


def row_matches(krow: dict, row: dict, strict: bool = True) -> bool:
    """Element type + 'current' keyword (+ panel when the row names one)."""
    if row.get("element_type") not in krow.get("element_types", []):
        return False
    if not has_any(_row_text(row), krow.get("current_any", [])):
        return False
    return _row_panel_ok(krow, row, strict)


def value_ok(krow: dict, row: dict) -> bool:
    new = row.get("new_value")
    if krow.get("must_ask"):
        return new is None or bool(row.get("needs_input"))
    if krow.get("value_free"):
        return True
    if krow.get("ask_ok") and (new is None or row.get("needs_input")):
        return True
    if new is None:
        return False
    if krow.get("new_any") and not has_any(new, krow["new_any"]):
        return False
    return has_all(new, krow.get("new_all", []))


def evidence_ok(krow: dict, row: dict) -> bool | None:
    words = krow.get("evidence_any")
    if not words:
        return None
    blob = " ".join([row.get("reason", "")] + [e.get("text", "") for e in row.get("evidence", [])])
    return has_any(blob, words)


def _active(items: list[dict], spec_used: bool = True) -> list[dict]:
    return [i for i in items if i.get("on_artwork") is not False
            and (spec_used or not i.get("requires_spec"))]


# ---------------- matching ----------------
def assign_rows(key_rows: list[dict], rows: list[dict]) -> dict[str, int]:
    """Greedy one-to-one assignment key row id -> brief row index. Required rows first,
    strict panel pass before lenient. Rows in the same share_group may share one brief row."""
    order = sorted(key_rows, key=lambda k: not k.get("required"))
    used: dict[int, str | None] = {}            # brief row index -> share_group (or None)
    out: dict[str, int] = {}
    for strict in (True, False):
        for k in order:
            if k["id"] in out:
                continue
            group = k.get("share_group")
            for i, row in enumerate(rows):
                if i in used and (group is None or used[i] != group):
                    continue
                if row_matches(k, row, strict):
                    out[k["id"]], used[i] = i, group
                    break
    return out


def _match_list(expected: list[dict], texts: list[str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for e in expected:
        for i, t in enumerate(texts):
            if has_any(t, e["keywords_any"]):
                out[e["id"]] = i
                break
    return out


def _changes(key: dict, brief: dict, email_text: str | None) -> dict:
    found, bad_quotes = [], []
    changes = brief.get("changes", [])
    for kc in key.get("changes", []):
        for c in changes:
            blob = " ".join(str(c.get(f) or "") for f in ("target_hint", "old_value", "new_value", "email_quote"))
            if c.get("element_type") == kc["element_type"] and has_any(blob, kc["keywords_any"]):
                found.append(kc["id"])
                break
    if email_text is not None:
        bad_quotes = [c.get("id") for c in changes if c.get("email_quote", "") not in email_text]
    return {"expected": len(key.get("changes", [])), "found": len(found), "found_ids": found,
            "extracted": len(changes), "non_verbatim_quotes": bad_quotes}


def evaluate(brief: dict, key: dict, spec_used: bool = False, email_text: str | None = None) -> dict:
    """Score a Brief (dict, as from Brief.model_dump(mode='json')) against the answer key."""
    rows = list(brief.get("rows", []))
    key_rows = _active(key["rows"])
    required = [k for k in key_rows if k.get("required")]
    assigned = assign_rows(key_rows, rows)

    matched_req = [k for k in required if k["id"] in assigned]
    val_ok = [k["id"] for k in matched_req if value_ok(k, rows[assigned[k["id"]]])]
    ev_fail = [k["id"] for k in matched_req if evidence_ok(k, rows[assigned[k["id"]]]) is False]
    bonus = [k["id"] for k in key_rows if not k.get("required") and k["id"] in assigned]

    used = set(assigned.values())
    extras = key.get("acceptable_extra", [])
    false_rows, duplicates = [], []
    for i, row in enumerate(rows):
        if i in used:
            continue
        if any(row_matches(k, row, strict=False) for k in key_rows):
            duplicates.append(row.get("id", f"#{i}"))
        elif any(row.get("element_type") in x["element_types"] and has_any(_row_text(row), x["keywords_any"])
                 for x in extras):
            continue
        else:
            false_rows.append(row.get("id", f"#{i}"))

    qs = brief.get("questions", [])
    q_keys = _active(key.get("questions", []))
    q_hit = _match_list(q_keys, [q.get("text", "") for q in qs])
    w_keys = _active(key.get("warnings", []), spec_used)
    w_hit = _match_list(w_keys, brief.get("warnings", []))
    d_keys = _active(key.get("do_not_change", []))
    d_hit = _match_list(d_keys, [f"{d.get('element', '')} {d.get('current_value', '')}"
                                 for d in brief.get("do_not_change", [])])

    def req(items):
        return [i for i in items if i.get("required")]

    n_req = len(required)
    return {
        "recall": round(len(matched_req) / n_req, 4) if n_req else 1.0,
        "required_rows": n_req,
        "matched_rows": len(matched_req),
        "value_correct": len(val_ok),
        "value_accuracy": round(len(val_ok) / len(matched_req), 4) if matched_req else 0.0,
        "missing_rows": [f"{k['id']}: {k['description']}" for k in required if k["id"] not in assigned],
        "wrong_value_rows": [k["id"] for k in matched_req if k["id"] not in val_ok],
        "evidence_missing": ev_fail,
        "bonus_rows": bonus,
        "false_rows": false_rows,
        "duplicate_rows": duplicates,
        "total_rows": len(rows),
        "questions_asked": len(qs),
        "questions_found": [k["id"] for k in q_keys if k["id"] in q_hit],
        "questions_missing": [f"{k['id']}: {k['topic']}" for k in req(q_keys) if k["id"] not in q_hit],
        "warnings_missing": [f"{k['id']}: {k['topic']}" for k in req(w_keys) if k["id"] not in w_hit],
        "dnc_found": [k["id"] for k in d_keys if k["id"] in d_hit],
        "dnc_missing": [f"{k['id']}: {k['element']}" for k in req(d_keys) if k["id"] not in d_hit],
        "changes": _changes(key, brief, email_text),
        "unverified_key_items": [k["id"] for k in key["rows"] + key.get("do_not_change", [])
                                 if not k.get("verified_on_pdf")],
    }


# ---------------- perfect fake brief (for tests) ----------------
def fake_brief_from_key(key: dict, spec_used: bool = False) -> dict:
    """A brief that satisfies every active key item: recall must be 100%."""
    rows = []
    for n, k in enumerate(_active(key["rows"]), 1):
        if k.get("must_ask"):
            new = None
        else:
            new = " ".join(k.get("new_any", [])[:1] + k.get("new_all", [])) or k.get("expected_new_value") or "x"
        rows.append({
            "id": f"R{n}", "element": f"Fake {k['id']}", "element_type": k["element_types"][0],
            "current_value": k.get("current_text") or k["current_any"][0], "new_value": new,
            "location_text": f"{k['panel']} panel" if k.get("panel") else "",
            "reason": " ".join(k.get("evidence_any", [])[:1]) or "fake", "source_type": "inferred",
            "source_ref": "fake", "evidence": [], "needs_input": new is None})
    return {
        "job_id": "fake", "changes": [
            {"id": f"C{i}", "element_type": c["element_type"], "action": c["action"][0],
             "target_hint": c["keywords_any"][0], "email_quote": ""} for i, c in enumerate(key.get("changes", []), 1)],
        "rows": rows,
        "questions": [{"id": f"Q{i}", "text": q["keywords_any"][0]} for i, q in enumerate(key.get("questions", []), 1)],
        "warnings": [w["keywords_any"][0] for w in _active(key.get("warnings", []), spec_used)],
        "do_not_change": [{"id": f"D{i}", "element": d["keywords_any"][0], "current_value": ""}
                          for i, d in enumerate(key.get("do_not_change", []), 1)],
    }


# ---------------- CLI ----------------
def run_demo(mock: bool) -> tuple[dict, bool, str]:
    """POST /api/demo + /analyze in-process. Returns (brief, spec_used, email_text)."""
    if mock:
        os.environ["MOCK_AI"] = "1"
    sys.path.insert(0, str(REPO_ROOT / "backend"))
    from fastapi.testclient import TestClient  # noqa: E402
    from app.main import app  # noqa: E402
    with TestClient(app) as client:
        job_id = client.post("/api/demo").json()["job_id"]
        r = client.post(f"/api/jobs/{job_id}/analyze")
        r.raise_for_status()
        brief = r.json()
    email = REPO_ROOT / "samples" / "email.txt"
    return brief, (REPO_ROOT / "samples" / "spec_sheet.xlsx").exists(), \
        email.read_text(encoding="utf-8") if email.exists() else None


def format_report(res: dict) -> str:
    c = res["changes"]
    lines = [
        "=== RevBrief eval ===",
        f"Recall (required rows): {res['recall']:.0%}  ({res['matched_rows']}/{res['required_rows']})",
        f"Value accuracy:         {res['value_accuracy']:.0%}  ({res['value_correct']}/{res['matched_rows']})",
        f"False rows:             {len(res['false_rows'])}  {res['false_rows']}",
        f"Duplicate rows:         {len(res['duplicate_rows'])}  {res['duplicate_rows']}",
        f"Bonus (optional) rows:  {res['bonus_rows']}",
        f"Requested changes:      {c['found']}/{c['expected']} (extracted {c['extracted']})"
        + (f"  NON-VERBATIM QUOTES: {c['non_verbatim_quotes']}" if c["non_verbatim_quotes"] else ""),
        f"Questions asked:        {res['questions_asked']}  (matched {res['questions_found']})",
        f"Do-not-change matched:  {res['dnc_found']}",
    ]
    for label, field in [("Missing rows", "missing_rows"), ("Wrong new value", "wrong_value_rows"),
                         ("No text-fit evidence", "evidence_missing"), ("Missing questions", "questions_missing"),
                         ("Missing warnings", "warnings_missing"), ("Missing do-not-change", "dnc_missing")]:
        if res[field]:
            lines.append(f"{label}:")
            lines += [f"  - {x}" for x in res[field]]
    if res["unverified_key_items"]:
        lines.append(f"NOTE: answer-key items not yet checked against the PDF: {res['unverified_key_items']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--brief", help="brief JSON file (GET /api/jobs/{id}/export/json)")
    src.add_argument("--demo", action="store_true", help="run /api/demo + /analyze in-process")
    ap.add_argument("--key", default=str(DEFAULT_KEY))
    ap.add_argument("--mock", action="store_true", help="with --demo: force MOCK_AI=1")
    ap.add_argument("--with-spec", action="store_true", help="with --brief: the spec sheet was uploaded")
    ap.add_argument("--email", help="email text file to check quotes against (default samples/email.txt)")
    ap.add_argument("--json-out", help="also write the result as JSON")
    ap.add_argument("--min-recall", type=float, default=None, help="exit 1 if recall is below this (0-1)")
    a = ap.parse_args(argv)

    key = load_key(a.key)
    if a.demo:
        brief, spec_used, email = run_demo(a.mock)
    else:
        brief, spec_used = json.loads(Path(a.brief).read_text(encoding="utf-8")), a.with_spec
        email_path = Path(a.email) if a.email else REPO_ROOT / "samples" / "email.txt"
        email = email_path.read_text(encoding="utf-8") if email_path.exists() else None
    res = evaluate(brief, key, spec_used=spec_used, email_text=email)
    print(format_report(res))
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(res, indent=2), encoding="utf-8")
    if a.min_recall is not None and res["recall"] < a.min_recall:
        print(f"FAIL: recall {res['recall']:.0%} < {a.min_recall:.0%}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
