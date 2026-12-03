# RevBrief AI — QA report (P7, re-tested in P8)

Tester: **Vivek** · P7: **Dec 3 2026, 15:40 IST**, commit `08654ff` · P8 re-test: **Dec 4 2026**, commit `3cf6fe3` + Vivek's P8 frontend fixes
Bugs: see [`qa/BUGS.md`](BUGS.md). After P8: 20 CLOSED, **6 OPEN, all P2-minor**, no P0/P1 open. Screenshots: `qa/img/` (P8 state).

## P8 real-AI run (Dec 4) — summary

First run of the project with a live model: Gemini `gemini-3.5-flash-lite` (`LLM_PROVIDER=gemini`, `MOCK_AI=0`). It found
BUG-19 … BUG-26 (2 × P1: no retry when Gemini is busy, duplicate tagline row). All fixed test-first and re-tested (details
and the model choice in `qa/BUGS.md`).

| Check (real AI) | Result |
|---|---|
| eval `--demo --min-recall 0.8`, no cache | exit 0: recall **100 % (7/7)**, value accuracy 100 %, 0 false, **0 duplicate**, 5/5 requested changes |
| `pytest -m llm` | **5 passed** (3/5 before the fixes) |
| A1: Upload → Review in Chrome | **32 s** cold (52 s with 3 retried 503s), **2.5 s** with the warm cache; steps tick visibly |
| D2 conflict / D3 missing info / D4 irrelevant | PASS: 1 weight row + "500 g, 600 g. Which is correct?" / tagline needs input + question / "No changes found" |
| D8: 3 uncached runs | the required rows are identical; the low-confidence vegan-claim rows vary (2 or 3). The warm cache repeats exactly |
| `qa_api_checks.py` / `smoke --live` / `qa:ui` | 33 PASS + the 5 known open bugs / **70** / **17**, 0 console errors |
| Offline again (`MOCK_AI=1`) | pytest **294 passed**; eval 100 %; vitest **158**; build OK; smoke 68 |

**Verdict:** ready to record in real-AI mode. Warm the cache first (run the demo once, check the brief, then record);
Gemini Flash-Lite is the model to use today. Rahul still decides on the 6 open P2s and OKs the post-freeze fixes;
Suchismita and Rahul should review the changes made in their files.

## P8 re-test (Dec 4) — summary

| Check | Result |
|---|---|
| BUG-01 … BUG-09 (P7 bugs) | all **CLOSED**: each failing check is now PASS (B5a, B5b, B5d, B5e, C4b, C4c, D2b, D6b; BUG-09 in vitest + qa:ui E1) |
| `cd backend && pytest -q` | **284 passed**, 5 skipped (`-m llm`) |
| eval `--demo --mock --min-recall 0.8` | exit 0: recall **100 % (7/7)**, value accuracy 100 %, 0 false rows, KQ1–KQ9 |
| `qa_api_checks.py` | **33 / 33** P7 checks PASS; the 5 new P8 checks (P8a–P8e) fail = open BUG-11, 12, 13, 14, 16 |
| `npm run test` / `npm run build` | **148 passed** (134 → 148: BUG-09, BUG-10, BUG-15, BUG-17 tests) / OK |
| Run check (`npm run dev`, `./run.sh`, your `backend/.venv`) | **BUG-17 (P0) found and fixed**: Vite quit because Docker holds 5173; it now uses 5174. Everything above re-run with your venv: same results |
| `npm run smoke` / `smoke -- --live` | 68 / 70 checks, 0 console errors |
| `npm run qa:ui` | **17 checks**, 0 console errors (UI re-tests of BUG-01, 02, 04, 05, 08, 09, 10) |
| Section A again (A1–A11) | **all PASS** (API checks + qa:ui A1/A8 + smoke); details in `progress/P8_vivek.md` |
| Exit criteria (A + B6 + C1–C3 + D1) | **pass**. B5, which failed in P7, now **passes** |

**P8 verdict:** no P0/P1 bug is open, and the demo path gives correct data in any answer order. Two things are still needed
before recording:
- Rahul decides on the 6 open P2s (fix with his OK or WONTFIX), plus my fixes (P2 BUG-09/10/15, P0 BUG-17; freeze rule).
- ~~The real-model checks are still not run.~~ Done the same day with Gemini: see "P8 real-AI run" above.

The P7 report below is kept as it was written on Dec 3.

---

## Verdict (P7, Dec 3)

**TEST.md exit criteria are met** (all of section A + B6 + C1–C3 + D1 pass, with the offline backend). **The build is not yet
ready for the demo recording**, for two reasons:

1. **BUG-01 (P0-blocker)**, on the demo path. Answering Q10 "600 g" after Q7 turns the servings row into "600 g servings per
   container", and that value goes into the PDF, the annotated legend and the agency email. Fix it before the 18:00 freeze.
   Until it is fixed, the recording can avoid it by answering **Q10 before Q7** (checked).
2. **Nothing was run with a real LLM.** This machine has no API key, so all runs used `MOCK_AI=1` (saved AI answers).
   Before recording, someone with the key must run the *Not run* items below (A1 timing, D8, eval, `pytest -m llm`).

## Environment

| | |
|---|---|
| OS / browser | Ubuntu Linux · Google Chrome 153 (headless, via playwright-core) · viewport 1366×768 (and 1366×657 in P6b) |
| Backend | FastAPI from `backend/` on :8000 · Python 3.12.3 venv from `backend/requirements.txt` · `MOCK_AI=1`, no `ANTHROPIC_API_KEY` / `GEMINI_API_KEY` · `DATA_DIR` in a temp folder (nothing written to `backend/data/`) |
| Frontend | Node 20.20.2 · Vite dev server on the real API (`/api` proxy → :8000) |
| Inputs | `samples/artwork_480g.pdf`, `samples/email.txt`, `samples/spec_sheet.xlsx`, `samples/email_variants/*.txt` |

## Automated tests and eval

| Suite | Command | Result |
|---|---|---|
| Backend unit + contract + integration | `cd backend && pytest -q` | **269 passed, 5 skipped**, exit 0 (28 s) |
| Real-LLM tests | `cd backend && pytest -q -m llm -rs` | **Not run**: all 5 skipped, "no LLM API key" (`test_ai_email_extractor` ×4, `test_integration_pipeline` ×1) |
| Eval, offline | `cd backend && python ../eval/run_eval.py --demo --mock --min-recall 0.8` | **exit 0.** Recall **100 % (7/7)** · value accuracy **100 % (7/7)** · 0 false rows · 0 duplicates · bonus rows K14, K15 · requested changes 5/5 · 11 questions (KQ1–KQ9 all matched) · do-not-change KD1–KD4, KD6, KD7 (KD5 website is not on the artwork) |
| Eval, no key and no mock | `MOCK_AI=0 python ../eval/run_eval.py --demo` | exit 1, recall 0 %: the `reading_email` step fails with "no API key". This is the expected degraded mode, and it is why the demo needs a key (see risks) |
| Frontend unit (vitest) | `cd frontend && npm run test` | **134 passed** (10 files) |
| Frontend build | `cd frontend && npm run build` | **OK** |
| Browser E2E, mock data | `cd frontend && npm run smoke` | **68 checks passed, 0 console errors/warnings** |
| Browser E2E, real backend | `cd frontend && npm run smoke -- --live` | **70 checks passed, 0 console errors/warnings** |
| QA API checks (new) | `cd backend && python ../qa/qa_api_checks.py --out /tmp/qa-out` | **25 pass, 8 fail.** The 8 failures are exactly BUG-01…BUG-08 (`FAIL BUG-xx` in the output) |
| QA browser checks (new) | `cd frontend && npm run qa:ui -- --revised /tmp/qa-out/revised_artwork.pdf` | **12 checks passed, 0 console errors**; BUG-01 and BUG-05 reproduced on screen; screenshots → `qa/img/` |

## Checklist (TEST.md §6), line by line

PASS = works as written. FAIL = a bug in `BUGS.md`. NOT RUN = needs something this machine doesn't have.
"api" = `qa_api_checks.py` check id; "smoke" = `npm run smoke -- --live`; "qa:ui" = `npm run qa:ui`.

### A. Happy path with sample files

| # | Result | What was checked / evidence |
|---|---|---|
| A1 | **PASS (offline)** / NOT RUN (real model) | "Try with sample files" → Analyzing → Review in **2.7 s** in Chrome (api A1: `/analyze` 0.2 s). The 6 steps are shown, but with saved AI answers they finish at once, so no ticking is visible. **< 90 s and step-by-step ticking need a run with the key.** img: A-review.jpg |
| A2 | PASS | api A2: 5 changes, 5 rows "Requested in email"; each row's email line number and quote match `samples/email.txt` |
| A3 | PASS | api A3: "480g" occurs **once** on the artwork (back panel, matches the answer key) → 1 row, 480g → **600g** (current format mirrored, grams only). The US units "NET WT 21.2 OZ (1 LB 5.2 OZ)" are given in the row's rule evidence (21 CFR 101.105), as the answer key allows |
| A4 | PASS | api A4: R6 servings row is there; the serving size on the artwork has no gram value, so it is **needs-input** (Q7, Q10) instead of a computed number |
| A5 | PASS | api A5: R2 "Vegetable Oil (Rapeseed and Sunflower…)" → "Sunflower Oil"; R3 "Honey (1%)" → "Date Syrup" (+ percentage question Q3) |
| A6 | PASS | api A6: R7 Nutrition Facts and R8 front-of-pack icons show **"Needs your input"**, with no numbers invented |
| A7 | PASS | api A7: R9 "NO ADDED SUGAR" **AI-inferred**, with a reason (date syrup counts as an added sugar) + Q5; vegan question Q4. The artwork has no honey imagery (answer key) |
| A8 | PASS | api A8 + qa:ui: R4 old tagline at "Back panel, top-left"; evidence popover shows the text-fit note; new copy = email text. img: A8-evidence.jpg |
| A9 | PASS | api A9: R5 barcode → `[EMPTY PLACEHOLDER] barcode pending – keep size and quiet zone`; yellow banner "Not print-ready: barcode / UPC is pending" |
| A10 | PASS | api A10: 16 do-not-change items: brand/logo, product name (front + back), allergen statement, manufacturer, storage, unaffected claims |
| A11 | PASS | api A11: nutrition = Q1, ingredient order = Q2, carton size = Q6, tagline punctuation = Q8, vegan = Q4; all 11 questions have "Why we ask" (smoke: "Why we ask" on every card) |

### B. Interaction

| # | Result | What was checked / evidence |
|---|---|---|
| B1 | PASS | smoke: click row R1 → pin R1 selected + zoom + pulse; click pin R9 → row R9 selected; hover → tooltip |
| B2 | PASS | smoke: evidence popover opens, email sentence highlighted, artwork text, rule evidence; Esc closes |
| B3 | PASS | smoke: accept R1; edit R2 (value + note) → "Edited by user"; reject R9 → strikethrough; undo; page refresh keeps all of it (re-fetched from the API); JSON export keeps the edit + note |
| B4 | PASS | smoke: "Accept all high-confidence (≥ 0.85)" accepted 4 rows, all ≥ 85 %; lower ones and needs-input rows untouched |
| B5 | **FAIL** (BUG-01, BUG-02, BUG-03, BUG-08) | The mechanics work (smoke: linked rows update, flash, "From your answer"). But the data is wrong: Q10 corrupts R6 (**BUG-01, P0**); "Keep the claim" leaves R9 unresolved (BUG-02); confirming answers drop the email source (BUG-03); an answer can change an accepted row without un-accepting it (BUG-08). img: BUG-01-servings.jpg |
| B6 | PASS | smoke: Finalize disabled + tooltip while rows are pending; enabled when all are decided + blocking questions answered → Export. api B6: `/finalize` 409 (8 pending, 5 open questions) → 200 → later PATCH 409 (locked) |
| B7 | PASS | smoke: each filter tab's count = rows shown (Requested 5, AI-inferred 4, Needs input 4, Rejected 0, All 9) |

### C. Exports

| # | Result | What was checked / evidence |
|---|---|---|
| C1 | PASS | api C1: brief.pdf opens, 4 pages, all 6 columns, every non-rejected row id. Rendered and checked by eye: the same rows, values, sources and statuses as the Review screen; rejected R9 in its own "NOT for the agency" table. img: C1-brief-pdf-cover.jpg, C1-brief-pdf-table.jpg |
| C2 | PASS | api C2: brief.xlsx opens with 4 sheets: Brief, Do not change, Questions and answers, Warnings |
| C3 | PASS | api C3: annotated PDF = 1 artwork page + 1 legend page; legend numbers = row ids. Checked by eye: pins 1 (480g), 2–3 (ingredients), 4 (tagline), 5 (barcode), 6–7 (Nutrition Facts), 8 (nutrition icons) sit on the right elements; do-not-change items in green dashed boxes. img: C3-annotated-pins.jpg, C3-annotated-legend.jpg |
| C4 | PASS (copy) / content issues | smoke: email loads, "Copy" → "Copied", clipboard holds it. api C4: subject line, every accepted/edited row, the rejected row left out, do-not-change listed. Content issues: R6 from BUG-01, no-op rows R7/R8 (BUG-04), carton/order decisions missing (BUG-06) |

### D. Trust & robustness

| # | Result | What was checked / evidence |
|---|---|---|
| D1 | PASS | qa:ui: an email with only the weight change → R2 servings / R3 barcode at 60 % show **amber** confidence bars + "Needs your input" (meter `data-level=medium`); red is below 50 % (vitest ConfidenceBar thresholds). The "Not found on artwork — please check" chip shows in mock mode (smoke) and in vitest (Badge); the real demo has no not-found rows. img: D1-low-confidence.jpg |
| D2 | PASS (BUG-07) | api + qa:ui: conflict.txt → conflict question "The email gives different new weights: 500 g, 600 g. Which is correct?" with both options. But R1 meanwhile shows "500g" at 95 % (**BUG-07**). img: D2-conflict.jpg |
| D3 | PASS | api D3 + qa:ui: missing_info.txt → tagline R4 "Needs your input → Q8", `new_value` empty, no copy invented. img: D3-missing-info.jpg |
| D4 | PASS | api D4 + qa:ui: irrelevant.txt → 0 rows, status done, empty state "No changes found. Check the email text.", no crash. img: D4-irrelevant.jpg |
| D5 | PASS | api D5 + qa:ui: no spec → 9 rows, 0 spec warnings; with spec → 7 "Spec sheet …" warnings (smoke shows them too) |
| D6 | PASS (BUG-05) | api D6 + qa:ui + smoke: text file named .pdf → "Artwork must be a PDF file."; empty email → "Please paste the change-request email."; .csv spec → "Spec sheet must be an .xlsx file."; missing PDF / short email caught on the page. A broken `%PDF` file shows the server path (**BUG-05**). img: BUG-05-broken-pdf.jpg |
| D7 | PASS | P6b run (scripted Chrome, backend stopped): Upload shows the red "Can't reach the RevBrief server…" notice on load; demo/Review show the same message with Retry; no blank screen, no JS errors |
| D8 | PASS (offline) / NOT RUN (real model) | api D8: 3 demo runs → 9 identical rows (element, values, location, source). With `MOCK_AI=1` this is expected; **cache + temperature 0 with the real model is untested** |

### E. UX

| # | Result | What was checked / evidence |
|---|---|---|
| E1 | PASS (BUG-09) | smoke: Review fits 1366×768 with no page scroll, Finalize visible (1366×657 also checked in P6b); table text 12–14 px; the smallest text is the 10 px question chips and value tags, which are readable in the screenshots. At the default fit zoom, pin 6 is hidden under pin 7 (**BUG-09, P2**); zoom in separates them |
| E2 | PASS | Copy comes from `frontend/src/utils/labels.js`, which uses the DESIGN.md §5 strings (badges, "Needs your input", empty state, Finalize tooltip, errors); smoke checks the Finalize tooltip, qa:ui the empty-state wording. Extra copy not in §5: the server notices and "Question answered. Click to type the value, or reject the row." |
| E3 | PASS | 0 console errors and 0 warnings in smoke (mock), smoke (live) and qa:ui. Expected 400/404 responses in error tests are the only network log lines, and they are filtered |

### F. Stretch

| # | Result | What was checked / evidence |
|---|---|---|
| F1 | PASS | api F1 + qa:ui. Revised PDF made from the sample with 480g→600g, the new tagline, and the allergen statement removed. Results: R1 + R4 **applied**; R2, R3 (ingredients not changed) and R6 **not applied**; R5 barcode **can't verify**; the removed allergen statement is flagged red under "Unexpected changes". All correct for that file. img: F1-verify.jpg |

## Not run / risks

1. **Real LLM path (no key here):** A1 (< 90 s, steps ticking), D8 (same rows ×3 with cache + temperature 0), eval recall
   with the real model, and `pytest -m llm`. Whoever holds the key (Rahul), please run before the freeze:
   `cd backend && pytest -q -m llm && python ../eval/run_eval.py --demo --min-recall 0.8`, then the demo 3× in the UI
   (warms the LLM cache, TEST.md §7).
2. **Without a key and with `MOCK_AI=0`, the brief is empty.** The UI explains it (red failed-step block), but the recording must use
   a key or a warmed cache.
3. **`MOCK_AI=1` only knows the sample email and the 4 variants.** A custom email ("replace the claim X with Y") produced
   no row for that change. This is not a bug in offline mode, but don't demo custom emails without a key.
4. **Freeze 18:00 Dec 3:** after that only P0 fixes, with Rahul's OK. So BUG-01 must land before 18:00, or the recording
   uses the Q10-before-Q7 workaround.

## How to re-run this QA

```bash
# 1) backend (offline mode; drop MOCK_AI=1 and set a key in backend/.env for the real-model run)
cd backend && MOCK_AI=1 uvicorn app.main:app --port 8000
# 2) automated suites
cd backend && pytest -q && python ../eval/run_eval.py --demo --mock --min-recall 0.8
cd frontend && npm run test && npm run build && npm run smoke && npm run smoke -- --live
# 3) checklist checks (backend must be running)
cd backend && python ../qa/qa_api_checks.py --out /tmp/qa-out        # A2–A11, B5, B6, C1–C4, D2–D8, F1; also saves exports + PNG renders
cd frontend && npm run qa:ui -- --revised /tmp/qa-out/revised_artwork.pdf   # A1, A8, E1, D1–D6 and F1 in Chrome; screenshots → qa/img/
```
`qa_api_checks.py` exits 1 while any check fails. Each known bug prints `FAIL BUG-xx`, so a P8 fix shows up as that line
turning `PASS`. Results are also written to `/tmp/qa-out/qa_api_results.json`.
