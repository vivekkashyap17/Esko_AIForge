# P8 — Bug-fix round — Narayan
Status: DONE
Gate: PASSED (for Narayan's bug)
Date/time: Dec 3 2026, 23:10 IST

## Bugs assigned to Narayan (qa/BUGS.md)
| Bug | Severity | Status (fixer) | Note |
|---|---|---|---|
| BUG-06 | P2-minor | FIXED, ready for Vivek to re-test | Fixed **after the 18:00 freeze**; proceeded with Rahul's OK per the TEST.md §5 exception (P2, own files only, low risk) |

BUG-04 cc's Narayan as an *alternative* place to skip no-op rows in `export/*`, but its owner is Suchismita
(`ai/answers.py` `OPT_KEEP_VALUES`). Not touched here, to avoid two competing fixes on the same bug.

## BUG-06 — agency email left out answered decisions (carton, ingredient order)
- **Reproduced:** with sample files, answer Q2 ("ingredient order?" → "Same position") and Q3 ("carton/dieline?" →
  "Same carton" / "New carton (dieline to follow)"). The answer is stored on the question and added as `user_answer`
  evidence on the linked rows, but `render_agency_email` never looked at it — the answer text only showed up in the
  brief PDF's Q&A page and the XLSX "Questions and answers" sheet, never in the email itself.
- **Failing test first** (re-checked by running against the pre-fix `agency_email.py` from `HEAD~1`):
  - `tests/test_export_email.py::test_decisions_block_lists_note_only_answers`: **FAILED** before the fix, passes after.
  - `tests/test_export_email.py::test_decisions_block_skips_questions_already_shown_as_row_changes`: regression guard.
    It passes before the fix too, because the old email had no DECISIONS block, so it never repeated an answer. It
    makes sure the new block doesn't repeat an answer already shown under CHANGES.
- **Fix:** `export/agency_email.py`
  - New `_decisions(brief)`: an answered question counts as a "decision" for the email when its answer never became
    a row's `new_value` (no row has `source_type="user_answer"` and `source_ref == "<qid> answer"`). This covers every
    note-only answer (carton, ingredient order, "Ask regulatory", etc.) without needing to import `ai/conflicts.py`'s
    option constants into `export/` (kept the owner boundary from CLAUDE.md §5). A question whose answer already
    filled a row (e.g. Q1 "Keep current values", Q4 tagline wording) is skipped — it's already visible under CHANGES,
    so it isn't duplicated.
  - `render_agency_email`: new "DECISIONS (for your reference, these do not change the measurements above)" block,
    placed after "STILL TO BE CONFIRMED" and before "OPEN QUESTIONS ON OUR SIDE", one line per decision:
    `- <question text> -> <answer>`.
- **Re-test:** `qa/qa_api_checks.py` C4c checks `carton["answer"].lower() in mail.lower()` — the carton answer is now
  in the email text, so this turns `FAIL BUG-06` → **PASS**. (Not run against a live backend this round — see Notes —
  but confirmed by hand against `mock_brief()`, see below.)

## Test results
- New tests: `pytest -q -k decisions_block` → **2 passed**.
- Whole suite: `cd backend && pytest -q` → **274 passed, 5 skipped, 0 failed** (the 5 skips are `-m llm`, no API key
  on this machine — same as Rahul's P8 run).
- Hand check: rendered `render_agency_email(mock_brief())` with Q2 answered "Same position" and Q3 answered
  "New carton (dieline to follow)" → output has:
  ```
  DECISIONS (for your reference, these do not change the measurements above)
  -----------------------------------------------------------------
  - Does the ingredient order change after replacing honey with date syrup? -> Same position

  - Will the carton size/dieline change for 600 g? -> New carton (dieline to follow)
  ```
  placed correctly between "STILL TO BE CONFIRMED" and "OPEN QUESTIONS ON OUR SIDE"; no change to any other section's
  wording/order.

## Notes
- **Vivek:** please re-test BUG-06 (`qa_api_checks.py` C4c) against a live backend and set it to CLOSED.
- **Team:** this machine's `backend/.venv` has Linux binaries (`pydantic_core`, `numpy`, … `.so` files) and can't run
  on native Windows Python here — every import crashes with `ImportError: cannot import name 'ArgsKwargs'`. I built a
  parallel `backend/.venv-win` (Windows-native venv, same `requirements.txt`) to run the suite; added to `.gitignore`
  (`backend/.venv-win/`). Didn't touch the existing `.venv` — if everyone else's `pytest` runs fine as-is, this is a
  me-only environment quirk, not a bug to fix.
- Also needed one machine-local git fix unrelated to the code: `git config --global --add safe.directory
  D:/Projects/RevBrief_AI` (the folder is owned by `Administrators`, session runs as `naray`) — otherwise every git
  command refused to run. Noting it here in case anyone else hits the same thing.
- BUG-01 (P0, Suchismita) is still OPEN — the recording workaround in `qa/BUGS.md` still applies (answer Q10 before
  Q7).

## Push (not done — run these yourself)
The code fix (`agency_email.py` + tests) is already committed and pushed in `f3af97f`. Left to commit: this file and
the `.gitignore` line. (The earlier `git add` failed because of the `safe.directory` problem above. With that fixed,
`git add` works.)
```bash
git add .gitignore progress/P8_narayan.md
git commit -m "[P8][narayan] BUG-06 progress report, ignore backend/.venv-win"
git push
```
