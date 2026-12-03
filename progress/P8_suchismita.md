# P8 — Bug-fix round — Suchismita
Status: DONE
Gate: PASSED (for Suchismita's bugs)
Date/time: Dec 3 2026, ~22:45 IST

> Note: these fixes are after the 18:00 feature freeze (same as Rahul's BUG-05). They are bug fixes only, in my own files
> (`backend/app/ai/answers.py`, `backend/app/ai/conflicts.py`, `backend/tests/test_ai_*`). No new features. Please confirm
> the team is OK with pushing them before the recording.

## Bugs assigned to Suchismita (qa/BUGS.md)
| Bug | Severity | Status (fixer) | QA check |
|---|---|---|---|
| BUG-01 | P0-blocker | FIXED, ready for Vivek to re-test | B5a FAIL → PASS |
| BUG-08 | P1-major | FIXED, ready for Vivek to re-test | B5e FAIL → PASS |
| BUG-07 | P1-major | FIXED, ready for Vivek to re-test | D2b FAIL → PASS |
| BUG-02 | P1-major | FIXED, ready for Vivek to re-test | B5b FAIL → PASS |
| BUG-03 | P1-major | FIXED, ready for Vivek to re-test | B5d FAIL → PASS |
| BUG-04 | P2-minor | FIXED, ready for Vivek to re-test | C4b FAIL → PASS |

Fixed in the BUGS.md order (BUG-01 first). For each bug: the failing test first, then the fix, then the whole suite and the eval.
All regression tests are in `backend/tests/test_ai_p8_bugs.py`. They replay the QA steps through the real API (`/api/demo` →
`/analyze` → `/answers`, MOCK_AI=1).

## BUG-01 — answering "600 g" to the spec question overwrote the servings row
- **Cause:** `_spec_qs` linked the spec-vs-email weight question (Q10) to *every* row of C1, including servings (R6). Then
  `_value_for` turned "600 g" into "600 g servings per container".
- **Failing tests first:** `test_bug01_weight_answer_does_not_overwrite_servings`,
  `test_bug01_spec_weight_question_links_only_net_weight_rows`, `test_bug01_servings_row_ignores_a_weight_even_when_linked`
  (3 failed).
- **Fix:**
  - `conflicts.py`: the spec weight question links only `net_weight` rows; the spec ingredient question links only
    `ingredients` rows.
  - `answers.py`: a servings row only takes a count ("About 7", "10", "About 7 servings"). Anything else, such as a weight, is
    kept as a note and never written into the value.
- Before: `Q7='About 7' → 'About 7 servings per container'; Q10='600 g' → '600 g servings per container'`.
  After: R6 stays `About 7 servings per container`. The recording workaround (answer Q10 before Q7) is no longer needed.

## BUG-08 — an answer changed an accepted row and it stayed "accepted"
- **Failing test first:** `test_bug08_answer_changing_accepted_row_resets_status` (failed). Guard test:
  `test_bug08_same_value_keeps_accepted`.
- **Fix (`answers.py` `_fill`):** if an answer changes the value of an `accepted` or `edited` row, the row goes back to
  `pending` and gets a user_answer evidence: "Value changed by the Q7 answer after you approved '…'. Please review it again."
  The same value keeps the row accepted.
- After: `R6 accepted, then Q7='10' → '10 servings per container' status=pending`.

## BUG-07 — conflicting weights: R1 was pre-filled with "500g" at 95 %
- **Failing test first:** `test_bug07_conflicting_weights_leave_weight_row_empty` (failed: `'500g' is None`).
- **Fix (`conflicts.py` `_weight_qs`):** when the email gives different new weights, the linked net-weight rows get
  `new_value=None`, `needs_input=True` and confidence ≤ 0.5. A rule evidence says which value was removed and points to the
  conflict question. The answer ("600 g") then fills the row through `format_like` → `600g`.
- After: `while Q7 is open, R1 new=None conf=0.5 needs_input=True`. "Accept all high-confidence" can no longer accept it.

## BUG-02 — "Keep the claim" left R9 needing input with no value
- **Failing test first:** `test_bug02_keep_the_claim_resolves_row` (failed).
- **Fix (`answers.py`):** "Keep the claim" now resolves the linked row to `[NO CHANGE] keep as is` (`conflicts.NO_CHANGE_VALUE`),
  `needs_input=False`, with the answer as evidence. The row can be accepted. It tells the designer to leave the claim alone.
- After: `Q5='Keep the claim' → R9 needs_input=False new='[NO CHANGE] keep as is'`.

## BUG-03 — a confirming answer relabelled email rows as "From your answer"
- **Failing test first:** `test_bug03_confirming_answer_keeps_email_source` (failed). Guard test:
  `test_bug03_changing_answer_still_marks_user_answer` (an answer that really changes the value still says "From your answer").
- **Fix (`answers.py` `apply_answers`):** if the value an answer gives equals the row's current new value, it is only a
  confirmation. The row keeps its source (`email` / `Email line 1`), and the answer is added as `user_answer` evidence.
- After: `R1 source email/'Email line 1' → email/'Email line 1'`. The same applies to R4 when Q8 is answered with the email's own text.

## BUG-04 — "Keep current values" produced no-op rows (Calories 166 → Calories 166)
- **Failing test first:** `test_bug04_keep_current_values_is_marked_no_change` (failed).
- **Fix (`answers.py`):** "Keep current values — R&D confirmed no change" now sets `[NO CHANGE] keep as is` instead of copying
  the current text. The R&D confirmation stays in the row's evidence. The PDF, XLSX, legend and agency email now say "no
  change" instead of listing a fake change. The UI shows it as a "NO CHANGE" tag (existing `TaggedValue`).
- Updated one P3 test that asserted the old behaviour (`test_ai_answers.py::test_keep_values_and_tbd`).
- **Narayan (cc):** no export change is needed. If you want, the exports could leave `[NO CHANGE]` rows out of the
  "changes" list.

## Test results
- New regression tests: `pytest -q tests/test_ai_p8_bugs.py` → **10 passed** (8 failed before the fixes; the 2 guard tests
  passed throughout).
- Whole suite after every fix, and at the end: `cd backend && pytest -q` → **284 passed, 5 skipped, 0 failed** (the 5
  skips are `-m llm`, no API key). Before P8: 274 passed, 5 skipped.
- Eval after every fix: `python eval/run_eval.py --demo --min-recall 0.8` (MOCK_AI=1) → **recall 100% (7/7), value
  accuracy 100%, 0 false rows, 0 duplicates**, 5/5 changes, questions KQ1–KQ9, DNC KD1/2/3/4/6/7. Unchanged from before.
- `qa/qa_api_checks.py` against a live backend (MOCK_AI=1): **33 passed, 0 failed**. B5a, B5b, B5d, B5e, C4b and D2b went from
  `FAIL BUG-xx` to `PASS`. (C4c / D6b already PASS from Narayan's and Rahul's fixes.) The script needs `pypdf`, which
  is not in `requirements.txt`; I installed it in my local venv only.

## Notes
- **Vivek:** please re-test BUG-01, 02, 03, 04, 07, 08 (`python ../qa/qa_api_checks.py`) and set them to CLOSED. With BUG-01
  fixed, the demo can answer the questions in any order.
- **Rahul:** no change is needed in `main.py`. POST /answers already re-runs `verify_rows` after `apply_answers`.
- The real-LLM tests (`-m llm`) are still skipped (no key). These fixes are deterministic code, so they don't depend on the LLM.
