# TEST.md — How we test, find bugs and fix them

Goal: at the end, a product that **works every time on the sample files**, handles unexpected input calmly, and never shows invented data.

---

## 1. Test levels

| Level | What it checks | Tool | Who writes | When |
|---|---|---|---|---|
| **Unit** | One function, alone (e.g. `format_us_net_weight(600)`) | `pytest`, `vitest` | Each phase owner, for their own code | During the phase |
| **Contract** | Output matches `schemas.py` (Pydantic validates) | `pytest` | Each phase owner | During the phase |
| **Integration** | Several parts together (pipeline, API flow) | `pytest` + FastAPI `TestClient` | Rahul (P5) | P5 and every phase after |
| **Eval (quality)** | Is the brief *correct*? Recall vs answer key | `eval/run_eval.py` | Ayush (P1), run by Rahul (P5) and Vivek (P7) | P5, P7, P8 |
| **End-to-end (E2E)** | Real user flow in the browser | Manual checklist (§6) | Vivek (P7) | P7, after P8 |
| **Regression** | Fixes didn't break anything | All of the above, re-run | Every bug fixer | P8 |
| **Robustness** | Odd inputs: other emails, missing spec, bad PDF | Email variants in `samples/email_variants/` | Ayush makes them; P5/P7 run them | P5, P7 |

Test file naming (keeps ownership clean, see CLAUDE.md §5):
`backend/tests/test_<area>_<thing>.py` — `test_api_*`, `test_parsing_*`, `test_rules_*`, `test_integration_*` (Rahul) · `test_ai_*` (Suchismita) · `test_spec_*`, `test_export_*` (Narayan) · `test_eval_*` + `conftest.py` (Ayush). Frontend tests: `frontend/src/**/*.test.jsx` (Vivek).

---

## 2. Commands

```bash
cd backend
pytest -q                       # all offline tests (conftest sets MOCK_AI=1)
pytest -q tests/test_rules_*.py # one area
pytest -q -m llm                # real-LLM tests (need API key; slower)
pytest -q -m "not llm" --maxfail=1

python ../eval/run_eval.py --demo                 # runs /api/demo pipeline in-process, scores vs answer key
python ../eval/run_eval.py --brief out.json --key ../eval/answer_key.json

cd ../frontend
npm run test                    # vitest
npm run build                   # must succeed
```

`pytest.ini` (Rahul, P0):
```ini
[pytest]
testpaths = tests
markers =
    llm: needs a real LLM API key (skipped if none)
    slow: takes > 10 s
```

`conftest.py` (Ayush, P1) provides fixtures:
`sample_pdf`, `sample_spec`, `sample_email`, `email_variants`, `answer_key`, `client` (FastAPI TestClient), `mock_ai` (sets `MOCK_AI=1`), `sample_artwork` (loads `parsing/sample_artwork.json` if it exists, else skips), and skips `llm` tests when no key.

---

## 3. Rules for every phase

1. Write unit tests **with** the code, not after.
2. Every public function has at least: 1 normal-case test, 1 edge-case test, 1 bad-input test.
3. A test must never call the real LLM unless marked `@pytest.mark.llm`.
4. Before marking a phase DONE: `pytest -q` is fully green (whole suite, not just your files) + the phase gate (§4) passes.
5. Paste the exact test output summary into your handoff file.

---

## 4. Phase gates (must ALL pass before Status: DONE)

### P0 — Rahul (skeleton)
- [ ] `uvicorn app.main:app` starts with no errors.
- [ ] `tests/test_api_routes_mock.py`: every route in ARCHITECTURE.md §5 returns 200 (or the documented code) and a body that validates against its schema.
- [ ] `from app.schemas import *` works; `Brief(**dev_mocks.mock_brief().model_dump())` round-trips.
- [ ] `.env` is in `.gitignore`.

### P1 — Ayush (data + eval)
- [ ] `samples/artwork_480g.pdf`, `samples/spec_sheet.xlsx`, `samples/email.txt` (byte-exact email) exist.
- [ ] `samples/email_variants/`: at least 4: `missing_info.txt` (no new tagline given), `conflict.txt` (says 500 g in one line, 600 g in another), `extra_change.txt` (adds an allergen change), `irrelevant.txt` (no packaging changes).
- [ ] `eval/answer_key.json` covers every item in FEATURES.md §3 that exists on the artwork, checked by hand against the PDF.
- [ ] `tests/test_eval_tool.py`: run_eval gives 100% on a perfect fake brief, 0% on an empty brief, and counts false rows correctly.
- [ ] `pytest -q` green.

### P2 — Rahul (parsing + rules)
- [ ] `extract_artwork(sample)` returns blocks with non-empty text, valid bboxes inside page size, font sizes > 0; page PNGs exist.
- [ ] `find_occurrences(art, "480 g")` finds every occurrence in the answer key; `"480g"` and `"480 G"` give the same result.
- [ ] `find_occurrences(art, "Start tapping, swishing & shaking your tail fins")` finds the line (curly/straight quote and `&` normalisation).
- [ ] `grams_to_oz(600) ≈ 21.16`; `format_us_net_weight(600, pattern_example=<current artwork string>)` mirrors the format with 21.2 OZ / 1 LB 5.2 OZ / 600 g.
- [ ] `servings_per_container(600, 55) == "About 11"`; edge cases: serving size None → None, 0 → error handled.
- [ ] `apply_ripple_rules` on hand-made ChangeRequests produces: all weight rows, servings row, nutrition-values row with `new_value=None` + `needs_input=True`, barcode placeholder row.
- [ ] `parsing/sample_artwork.json` committed.
- [ ] `pytest -q` green.

### P3 — Suchismita (AI)
- [ ] Offline (`MOCK_AI=1`): every ai function returns schema-valid output.
- [ ] `test_ai_llm_client.py`: retry works when the fake provider first returns invalid JSON; cache hit returns the same result without calling the provider.
- [ ] `test_ai_guard.py`: a row with a fake `current_value` ("Contains peanuts" not on artwork) → `verified_on_artwork=False`, confidence halved; row with `new_value=None` → `needs_input=True`.
- [ ] `test_ai_conflicts.py`: recipe change → nutrition question; weight change → carton question; new copy without punctuation → copy question.
- [ ] `test_ai_answers.py`: answering a question fills linked rows with `source_type="user_answer"`.
- [ ] Real LLM (`-m llm`): sample email → exactly 5 changes, every `email_quote` is a substring of the email; run 3 times → same 5 changes (stability).
- [ ] Real LLM on `email_variants/conflict.txt` → a conflict question is produced; on `irrelevant.txt` → 0 changes, no crash.
- [ ] No inferred row contains a number that isn't in the email, artwork, spec, rules output or a user answer (test scans the rows).
- [ ] `pytest -q` green.

### P4 — Narayan (spec + exports)
- [ ] `read_spec(sample)` returns non-empty fields incl. net weight and ingredients (check against the xlsx by hand).
- [ ] `spec_vs_artwork` returns no warnings on matching data, and a warning when a field is changed.
- [ ] `_try_exports.py` creates all 4 outputs from `dev_mocks.mock_brief()` and from `parsing/sample_artwork.json`.
- [ ] Tests: XLSX has the 4 sheets and 6 required columns; PDF opens with pypdf and contains every row id; annotated PDF has page count = original + 1 (legend), and the pin rectangles are inside page bounds; agency email contains every accepted row.
- [ ] Open each file by hand once: it looks right.
- [ ] `pytest -q` green.

### P5 — Rahul (pipeline + integration)
- [ ] `test_integration_pipeline.py` (MOCK_AI=1): `run_analysis` → Brief valid, status goes through every step to `done`, a failing step adds a warning instead of crashing.
- [ ] `test_integration_api_flow.py` (MOCK_AI=1): `/demo → /analyze → /answers → PATCH rows (accept/edit/reject) → /finalize (409 first, 200 after all decided) → /export/{pdf,xlsx,annotated,json,email}` all OK.
- [ ] Real LLM (`-m llm`): `/api/demo` finishes in **< 90 s**; `eval/run_eval.py --demo` → **recall ≥ 80%** of answer-key rows, ≤ 2 false rows, ≥ 4 questions.
- [ ] All 4 email variants run end-to-end with no crash.
- [ ] Whole suite `pytest -q` green (everyone's tests).

### P6a / P6b — Vivek (frontend)
- [ ] P6a: all pages render with mocks; no console errors.
- [ ] P6b: `npm run test` green: Badge colours per type, ConfidenceBar thresholds, BriefTable accept/edit/reject callbacks, ArtworkViewer `scale = image_width / page.width` maths.
- [ ] `npm run build` succeeds.
- [ ] Full flow works against the real backend at least once with `/api/demo`.
- [ ] Fits 1366×768.

### P7 — Vivek (QA): see §6. Output: `qa/QA_REPORT.md` + `qa/BUGS.md`.

### P8 — bug owners
- [ ] Every P0/P1 bug in `qa/BUGS.md` is FIXED and re-tested by Vivek → CLOSED.
- [ ] Each fix has a regression test that failed before the fix.
- [ ] Full suite green + eval recall not lower than in P5.

### P9 — Ayush: see DOC.md §1 checklist; all items ticked.

---

## 5. Bug workflow (P7 → P8)

**Where:** `qa/BUGS.md` (owned by Vivek, the only person who edits it). Fixers report fixes in their own `progress/P8_<name>.md`; Vivek updates the status.

**Bug template:**
```markdown
## BUG-07  [P0-blocker | P1-major | P2-minor]   Status: OPEN | FIXED | CLOSED | WONTFIX
Owner: Suchismita        Area: ai/impact.py
Steps: 1) Try with sample files 2) open Review
Expected: row for honey claim on back panel
Actual: missing; only ingredients row present
Evidence: screenshot qa/img/bug07.png, eval output line …
```

**Severity:**
- **P0 blocker:** demo flow breaks, wrong data shown as correct, crash, invented number. Must fix.
- **P1 major:** a feature from FEATURES.md P0/P1 is wrong or missing. Fix if possible.
- **P2 minor:** cosmetic. Fix only after P0/P1 bugs are cleared, and before the freeze.

**Fix loop (each fixer):**
1. Reproduce the bug locally.
2. Write a test that **fails** because of the bug.
3. Fix the code (only in your own files).
4. Run your test → green; run the **full** suite → green; run eval if AI/pipeline touched.
5. Commit `[P8][name] fix BUG-07 honey claim inference`, push.
6. Add the bug to `progress/P8_<name>.md`; tell Vivek → he re-tests → CLOSED.

**Freeze rule:** after **18:00 Dec 3**, only P0-blocker fixes, and only with Rahul's OK.

---

## 6. Final QA checklist (P7, Vivek). Do every line, mark pass/fail in `qa/QA_REPORT.md`

### A. Happy path with sample files
- [ ] A1 "Try with sample files" starts analysis; steps tick through; finishes < 90 s.
- [ ] A2 All 5 requested changes appear with "Requested in email" badge and the right email line.
- [ ] A3 Net weight rows: grams **and** US units correct (21.2 oz / 1 lb 5.2 oz), every occurrence on the artwork.
- [ ] A4 Servings per container row present, value computed (or needs-input if serving size unknown).
- [ ] A5 Ingredients row: oil wording + honey → date syrup.
- [ ] A6 Nutrition values row shows **"Needs your input"** (no invented numbers).
- [ ] A7 Honey-related claims/copy/images found (AI-inferred badge, reason explains why).
- [ ] A8 Old tagline row with location + text-fit note; new copy correct.
- [ ] A9 Barcode row = empty placeholder; warning "not print-ready" shown.
- [ ] A10 Do-not-change list present and sensible (logo, product name, address…).
- [ ] A11 Questions: nutrition, ingredient order, carton size, tagline punctuation (+ vegan confirm) each with "why we ask".

### B. Interaction
- [ ] B1 Click row → artwork zooms to the right spot; click pin → row selected.
- [ ] B2 Evidence popover shows email sentence / artwork text / rule.
- [ ] B3 Accept, Edit (new value + note → "edited" badge), Reject (strikethrough) all work and survive page refresh (re-fetched from API).
- [ ] B4 "Accept all high-confidence" only accepts ≥ 0.85.
- [ ] B5 Answer questions → linked rows update, badge "From your answer", rows flash.
- [ ] B6 Finalize disabled with tooltip until all decided + blocking answered; then works.
- [ ] B7 Filters (Requested / AI-inferred / Needs input / Rejected) correct counts.

### C. Exports
- [ ] C1 Brief PDF opens; 6 columns; matches the screen.
- [ ] C2 Excel opens; 4 sheets.
- [ ] C3 Annotated artwork: pins on the right places, numbers match rows; legend page.
- [ ] C4 Agency email: copy button works; content correct.

### D. Trust & robustness
- [ ] D1 Low-confidence / not-found rows visibly flagged.
- [ ] D2 `email_variants/conflict.txt` → conflict question shown.
- [ ] D3 `missing_info.txt` → question for the missing value, no guess.
- [ ] D4 `irrelevant.txt` → "No changes found" empty state, no crash.
- [ ] D5 Upload without spec sheet works; with spec → spec warnings shown.
- [ ] D6 Upload a non-PDF / empty email → friendly error.
- [ ] D7 Backend stopped → UI shows clear error, not a blank screen.
- [ ] D8 Run the demo 3 times → same rows each time (cache + temperature 0).

### E. UX
- [ ] E1 Fits 1366×768; no overlapping text; readable font sizes.
- [ ] E2 Wording matches DESIGN.md §5.
- [ ] E3 No console errors in the browser.

### F. Stretch (only if built)
- [ ] F1 Verify page: revised artwork → applied / not applied correct.

**Exit criteria for QA:** all of section A + B6 + C1–C3 + D1 pass → ready for demo recording.

---

## 7. Demo-readiness check (before recording, P9)

- [ ] Fresh clone → follow README → app runs (Ayush tests this on his own machine).
- [ ] LLM cache warmed (run demo once).
- [ ] Eval score written in `submission/eval_result.md`.
- [ ] Browser zoom 90%, notifications off, clean tab.
