"""User answers → updated brief (F5). Deterministic, no LLM.

For each answer: store it on the question, then update the linked rows:
- value answers (free text, a copy option, "About 7", "600 g", "Keep current values",
  "Leave as TBD", a percentage …) fill `new_value`, set needs_input=False,
  source_type="user_answer", source_ref="Q3 answer" and add a `user_answer` evidence;
- confirmation answers ("Same carton", "Same position", "Yes", "Ask regulatory" …) only
  add `user_answer` evidence (row values stay as they are);
- "Ignore" rejects the linked rows; "Yes – add claim" creates a new row.
Maths stays in rules/ (weights via `format_like`, servings via `replace_servings_count`).

Example:
    >>> b = apply_answers(brief, [AnswerItem(question_id="Q1", answer="Keep current values — R&D confirmed no change")])
    >>> b.rows[0].source_type
    'user_answer'
"""
from __future__ import annotations

import re

from ..rules.servings import replace_servings_count
from ..rules.units import format_like, parse_net_weight_g
from ..schemas import AnswerItem, Brief, BriefRow, Evidence, Question
from . import conflicts as C

NOTE_ONLY_MARKERS = {C.OPT_SAME_POSITION, C.OPT_SAME_CARTON, C.OPT_WAIT_GS1}   # question types: answer = a note
NOTE_ANSWERS = {C.OPT_SAME_POSITION, C.OPT_SAME_CARTON, C.OPT_NEW_CARTON, C.OPT_NOT_SURE, C.OPT_NO, C.OPT_ASK_REG,
                C.OPT_YES, C.OPT_WAIT_GS1, C.OPT_SHOW_ME, C.OPT_KEEP_CLAIM, C.OPT_ENTER_VALUES, C.OPT_NEW_ORDER,
                C.OPT_ADD_NEW, C.OPT_NO_PCT, "Enter value"}
_PCT = re.compile(r"(\d+(?:[.,]\d+)?\s*%)")


def _value_for(row: BriefRow, q: Question, ans: str) -> str | None:
    """The new_value an answer gives this row, or None if the answer is only a note."""
    if ans == C.OPT_KEEP_VALUES:
        return row.current_value or C.TBD_VALUE
    if ans == C.OPT_TBD:
        return C.TBD_VALUE
    if ans == C.OPT_REMOVE_CLAIM:
        return "[REMOVE]"
    if ans in NOTE_ANSWERS or ans.startswith("Email (") or ans.startswith("Spec sheet ("):
        return None
    if row.element_type == "ingredients":
        pct = _PCT.search(ans)
        if pct and row.new_value:
            base = re.sub(r"\s*\(\s*\d+(?:[.,]\d+)?\s*%\s*\)", "", row.new_value)
            return f"{base} ({pct.group(1).replace(' ', '')})"
        return None if ans.startswith(C.OPT_SAME_PCT_PREFIX) else ans
    if row.element_type == "net_weight" and row.current_value:
        g = parse_net_weight_g(ans)
        if g:
            return format_like(g, row.current_value, parse_net_weight_g(row.current_value))
    if row.element_type == "servings" and row.current_value and re.search(r"\d", ans):
        try:
            return replace_servings_count(row.current_value, ans)
        except Exception:
            return ans
    return ans


def _note(row: BriefRow, q: Question, ans: str) -> None:
    row.evidence.append(Evidence(kind="user_answer", text=f"{q.text} → {ans}", ref=q.id))


def _fill(row: BriefRow, q: Question, value: str, ans: str) -> None:
    row.new_value = value
    row.needs_input = False
    row.source_type = "user_answer"
    row.source_ref = f"{q.id} answer"
    row.confidence = max(row.confidence, 0.9)
    _note(row, q, ans)


def _vegan_row(brief: Brief, q: Question, ans: str) -> BriefRow:
    return BriefRow(id=f"R{len(brief.rows) + 1}", element="Vegan claim (new)", element_type="claim",
                    current_value=None, new_value="[ADD] Vegan claim – wording/logo to confirm with regulatory",
                    location_text="To be placed by the designer", reason=f"User confirmed in {q.id}: add a vegan claim",
                    source_type="user_answer", source_ref=f"{q.id} answer",
                    evidence=[Evidence(kind="user_answer", text=f"{q.text} → {ans}", ref=q.id)],
                    confidence=0.9, verified_on_artwork=True, question_ids=[q.id])


def apply_answers(brief: Brief, answers: list[AnswerItem]) -> Brief:
    """A new Brief with the answers applied (the input brief is not modified).
    Unknown question id or empty answer → ValueError."""
    out = Brief.model_validate(brief).model_copy(deep=True)
    qmap = {q.id: q for q in out.questions}
    for item in answers:
        item = AnswerItem.model_validate(item)
        q = qmap.get(item.question_id)
        if q is None:
            raise ValueError(f"unknown question id: {item.question_id}")
        ans = (item.answer or "").strip()
        if not ans:
            raise ValueError(f"empty answer for {item.question_id}")
        q.answer = ans
        rows = [r for r in out.rows if r.id in q.related_row_ids]
        if ans == C.OPT_ADD_VEGAN:
            out.rows.append(_vegan_row(out, q, ans))
            q.related_row_ids.append(out.rows[-1].id)
            continue
        note_only = bool(NOTE_ONLY_MARKERS & set(q.options))
        for r in rows:
            if ans == C.OPT_IGNORE:
                r.status = "rejected"
                _note(r, q, ans)
                continue
            value = None if note_only else _value_for(r, q, ans)
            if value is None:
                _note(r, q, ans)
            else:
                _fill(r, q, value, ans)
    return out
