# P7 — Full QA (TEST.md §6), bug list — Vivek
Status: DONE
Gate: PASSED (QA exit criteria met). **Not yet demo-ready:** BUG-01 (P0) is open, and the real-LLM checks still need a key.
Date/time: Dec 3 2026, 15:45 IST

## What was done
- Went through every line of the TEST.md §6 checklist (A1–F1) and marked each one in `qa/QA_REPORT.md`, with the
  evidence and the exact command used.
- Ran all the automated tests and the eval (results below).
- `qa/BUGS.md`: 9 bugs in the TEST.md §5 template, each with an owner, severity, steps, expected, actual and evidence.
- New QA tools, so P8 fixes can be re-tested in one command:
  - `qa/qa_api_checks.py` (+ `qa/qa_lib.py`): checks A2–A11, B5/B6, C1–C4, D2–D8 and F1 against a running backend. It
    builds a "revised artwork" PDF for F1 and renders the exports to PNG. Each known bug prints `FAIL BUG-xx`.
  - `frontend/scripts/qa-ui.mjs` (`npm run qa:ui`) covers A1 timing, A8, E1 pins, D1–D6 through the real Upload form,
    F1 Verify, and BUG-01 on screen. Screenshots (JPEG) go to `qa/img/`.
  - `frontend/scripts/smoke-lib.mjs`: new `allow400` (filters the expected 400s in error tests) and a JPEG screenshot option.
- No app code changed. I didn't touch any backend files.

## How to run / use it
```bash
cd backend && MOCK_AI=1 uvicorn app.main:app --port 8000
cd backend && python ../qa/qa_api_checks.py --out /tmp/qa-out
cd frontend && npm run qa:ui -- --revised /tmp/qa-out/revised_artwork.pdf
```

## Test results
- `cd backend && pytest -q` → **269 passed, 5 skipped** (the 5 are `-m llm`, no key).
- Eval `python ../eval/run_eval.py --demo --mock --min-recall 0.8` → exit 0. Results: recall **100 % (7/7)**, value accuracy 100 %,
  0 false rows, 0 duplicates, 5/5 requested changes, KQ1–KQ9 matched.
- `cd frontend && npm run test` → **134 passed**. `npm run build` → OK.
- `npm run smoke` → 68 checks, 0 console errors. `npm run smoke -- --live` → 70 checks, 0 console errors.
- `qa_api_checks.py` → 25 pass, 8 fail (= BUG-01…08). `npm run qa:ui` → 12 checks, 0 console errors.
- Checklist: everything passes except **B5 FAIL** (BUG-01/02/03/08). A1 and D8 passed offline only.
  Exit criteria (A + B6 + C1–C3 + D1) → **pass**.

## Known issues / limits
- **BUG-01 (P0, Suchismita):** Q10 "600 g" turns R6 into "600 g servings per container", and it reaches the exports and the agency email.
  For the recording until it's fixed: answer Q10 before Q7.
- P1s: BUG-07, BUG-02, BUG-03, BUG-08 (Suchismita). P2s: BUG-04 (Suchismita), BUG-05 (Rahul), BUG-06 (Narayan), BUG-09 (Vivek).
- Not run (no key on this machine): A1 < 90 s with the real model, D8 with the real model, eval with the real model, `pytest -m llm`.

## Notes for the next phase
- **Suchismita (P8):** BUG-01 first (before the 18:00 freeze), then BUG-08, BUG-07, BUG-02, BUG-03, BUG-04. Each has a failing
  check in `qa_api_checks.py`; it should print `PASS` after the fix.
- **Rahul:** BUG-05. Please also run the real-key checks: `pytest -q -m llm`, `python ../eval/run_eval.py --demo --min-recall 0.8`,
  and the demo 3× in the UI (A1 time, D8, warms the cache).
- **Narayan:** BUG-06.
- **Vivek (P8):** BUG-09 (pin overlap). Re-test each fix and set CLOSED in `qa/BUGS.md`.
