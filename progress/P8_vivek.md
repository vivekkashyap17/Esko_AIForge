# P8 — Bug-fix round: re-test, frontend fixes, section A re-run — Vivek
Status: DONE
Gate: PASSED. No P0/P1 bug is open; section A passes again; all suites are green; the app starts with `npm run dev` / `./run.sh`;
the real-AI run (Gemini) passes: eval 100 %, `pytest -m llm` 5/5. 6 P2 bugs are open (owners: Rahul, Narayan, Ayush).
Date/time: Dec 4 2026, 02:30 IST

> Freeze note (TEST.md §5): my fixes (P2 BUG-09/10/15, P0 BUG-17) were made after the 18:00 Dec 3 freeze, like BUG-05/06. They need
> Rahul's OK before they are pushed. They are small and in my own files only (`frontend/`, `qa/`).

## Open bugs at the start of P8 (qa/BUGS.md)
Everyone else had already reported their bugs FIXED: Suchismita BUG-01/02/03/04/07/08 (`ef853d6`), Rahul BUG-05
(`ee5311c`), Narayan BUG-06 (`f3af97f`). Only BUG-09 (mine) was still open.

## Re-test of every FIXED bug → status set in qa/BUGS.md
| Bug | Sev. | Re-test (backend `MOCK_AI=1`, commit `3cf6fe3`) | Status |
|---|---|---|---|
| BUG-01 | P0 | API B5a: R6 stays "About 7 servings per container" after Q10. qa:ui: same, on screen. PDF, legend and email say "About 7" | CLOSED |
| BUG-08 | P1 | API B5e: accepted row → back to `pending` after an answer changes it. qa:ui: accept R1, Q10 → "480g" → pending | CLOSED |
| BUG-07 | P1 | API D2b: R1 empty / needs input / 50 % while the conflict is open; answer "600 g" → R1 `600g` | CLOSED |
| BUG-02 | P1 | API B5b: R9 → `[NO CHANGE] keep as is`. qa:ui: NO CHANGE tag, Accept enabled | CLOSED |
| BUG-03 | P1 | API B5d: R1 keeps `email / Email line 1`; PDF Source column shows "Requested in email" for R1 and R4 | CLOSED |
| BUG-04 | P2 | API C4b: no row with new = current. The rows are now `[NO CHANGE]`, but they are still listed as changes → new BUG-11 | CLOSED |
| BUG-05 | P2 | API D6b + qa:ui: "Could not read the artwork PDF. Please export it again." (no path) | CLOSED |
| BUG-06 | P2 | API C4c: carton and ingredient-order answers are in the email's DECISIONS block. Side issues → new BUG-12 | CLOSED |
| BUG-09 | P2 | mine, fixed below; vitest + qa:ui E1 `0 overlapping pair(s)` | CLOSED |

## What I fixed (failing test first, own files only)
- **BUG-09: pins overlapped at fit zoom.**
  - Failing tests: `ArtworkViewer.test.jsx` "pins never overlap (BUG-09)" reported `R2/R3, R6/R7` overlapping in 3 panel sizes.
  - Fix: new `utils/geometry.js` `spreadPins()`. A pin that would touch an earlier one moves to the first free spot around
    its anchor (left first, inside the image). `ArtworkViewer.jsx` uses it with the current pin radius, so zooming in puts
    every pin back on its box. The layout depends on row order only.
  - 8 new tests: spreadPins unit tests, zoom-in returns pins to their corners, identical anchors.
- **BUG-10: the new `[NO CHANGE]` value showed an amber tag.** It came with the backend fix for BUG-02/04.
  - Failing test in `BriefTable.test.jsx`, then a neutral slate tone in `TaggedValue`.
- **BUG-15: clearing a note didn't remove it.** `RowEditor` sent `user_note: undefined`, which JSON drops.
  - Failing test in the new `RowEditor.test.jsx`. The editor now sends `""` when an existing note is cleared.
  - Checked end to end on the API: the email "Note:" line goes away.
- `src/test/fixtures/demo_brief.json`: synced with the P8 pipeline. Only 4 links changed: R6→Q7, R9→Q5, Q10→R1, Q11→R3.

## New bugs found in P8 (exploratory pass over the API, exports and UI) → qa/BUGS.md
All are P2-minor. None changes the demo path's data. Each has a re-test check that prints `FAIL BUG-xx` until it's fixed.
- **BUG-11** (Narayan): `[NO CHANGE]` rows are still listed and counted as changes for the agency (email, PDF, red pins). Check P8a.
- **BUG-12** (Narayan): the DECISIONS block repeats R4's text and lists spec-sheet questions. Check P8b.
- **BUG-13** (Rahul): Verify says "can't verify" for "keep as is" rows. Check P8c.
- **BUG-14** (Rahul): the API accepts a blank `new_value` (→ "Remove this text." in the email) and accepting a needs-input row;
  finalize lets both through. The UI blocks both. Check P8d.
- **BUG-16** (Rahul, cc Narayan): a broken .xlsx spec is accepted at upload → "parsing failed: ValueError: …" after analysis. Check P8e.
- Also checked and fine: unknown ids → 404, calls before analyze → 404 "Brief not ready", bad status → 422, unknown/empty
  answer → 400, bad export format → 400, page out of range → 404, 200 KB / unicode emails don't crash.

## QA section A, re-run (Dec 4, backend `MOCK_AI=1`)
| # | Result | Evidence |
|---|---|---|
| A1 | PASS (offline) | demo → Review 2.7 s in Chrome, `/analyze` 0.2 s; 6 steps shown. Real model (< 90 s, steps ticking) still not run |
| A2 | PASS | 5 changes, 5 "Requested in email" rows, email line + quote match |
| A3 | PASS | the one "480g" on the artwork → `600g`; US units in the rule evidence |
| A4 | PASS | R6 needs input, linked to Q7 only (Q10 no longer touches it) |
| A5 | PASS | Sunflower Oil; Honey (1%) → Date Syrup |
| A6 | PASS | R7/R8 "Needs your input", no numbers |
| A7 | PASS | R9 "NO ADDED SUGAR" AI-inferred; vegan question Q4 |
| A8 | PASS | R4 at Back panel, top-left; evidence popover shows the text-fit note (qa/img/A8-evidence.jpg) |
| A9 | PASS | barcode `[EMPTY PLACEHOLDER] …` + "Not print-ready" warning |
| A10 | PASS | 16 do-not-change items |
| A11 | PASS | Q1 nutrition, Q2 order, Q6 carton, Q8 punctuation, Q4 vegan; all 11 have "why" |

Exit criteria (A + B6 + C1–C3 + D1): **pass**. B5, which failed in P7, now passes too.

## Test results
- Backend: `cd backend && pytest -q` → **284 passed, 5 skipped** (`-m llm`). Eval `--demo --mock --min-recall 0.8` → exit 0, recall 100 %, value accuracy 100 %.
- `qa/qa_api_checks.py` → 33/33 P7 checks PASS; P8a–P8e FAIL = the 5 open bugs (exit 1 by design until they're fixed).
- Backend after the real-AI fixes: `pytest -q` → **294 passed**, 5 skipped; `pytest -m llm` (Gemini) → **5 passed**.
- Frontend: `npm run test` → **158 passed** (13 files; 134 before P8). `npm run build` → OK.
- `npm run smoke` → 68 checks, `npm run smoke -- --live` → 70 checks, `npm run qa:ui` → 17 checks; all with 0 console errors.

## Run check: "I can't run anything" (Dec 4)
Followed the README / run steps on this machine and found 2 problems:
1. **BUG-17 (P0, mine, fixed).** Port 5173 is held by a Docker container from another project ("BhashaBridge", nginx).
   `vite.config.js` had `strictPort: true`, so `npm run dev` quit with "Port 5173 is already in use" and the UI never
   started. Fix: `strictPort: false` → Vite uses 5174 and prints it. Regression test `src/devServerPort.test.js` fails with
   the old setting and passes now. `frontend/README.md` explains the port. `run.sh` and the root README still say 5173:
   BUG-18 (Rahul / Ayush).
2. **Root `.env` has `MOCK_AI=0` and no key** (copied from `.env.example`), so the demo gave 0 rows with "reading_email failed:
   no API key for LLM_PROVIDER=anthropic". Not a code bug, and I did not edit the personal `.env` file. **Set `MOCK_AI=1` in `.env`**
   (or add a key) and restart the backend.

After the fix, with the user's own `backend/.venv`:
- `npm run dev` → :5174. `./run.sh` → backend :8000 + UI :5174.
- Chrome on :5174: demo → 9 rows, 9 pins, Q7/Q10 → "About 7 servings", 0 console errors.
- pytest 284 passed; eval 100 %; qa_api_checks 33 PASS + 5 known open bugs.
- vitest 148, build OK, smoke 68/70, qa:ui 17, all with 0 console errors.

## Real-AI run with Gemini (Dec 4, Vivek's go-ahead)
First live-model run of the project (`LLM_PROVIDER=gemini`, `GEMINI_MODEL=gemini-3.5-flash-lite`, `MOCK_AI=0`).
- Model: 2.5 models answer 404 (closed to new users); 3.x Flash mostly 503 "high demand"; 3.5 Flash-Lite answers in ~1 s.
- Found BUG-19 … BUG-26 (details in `qa/BUGS.md`). Vivek chose "fix all now", so Claude fixed them in the owners'
  files too, failing test first: retry when the provider is busy (`ai/llm_client.py`), duplicate tagline row
  (`pipeline.py`), "NO ADDED SUGAR" rule in real mode (`ai/impact.py`), "Sunflower Oil Only", two weights, "[REMOVE]"
  for a line that is being replaced (`ai/email_extractor.py` + prompt), Gemini model name (`.env.example`).
  Mine: BUG-19, plain-words failed steps + "Run the analysis again" (`WarningsBanner`, `utils/failures.js`, `?again=1`).
- After the fixes: eval (no cache) 100 % recall / 100 % values / 0 duplicates; `pytest -m llm` 5/5; Upload → Review
  32 s cold, 2.5 s warm; `qa_api_checks` 33 PASS + 5 known open; `smoke --live` 70; `qa:ui` 17; 0 console errors.
- Re-run, plus the offline suites, after every fix.

## How to run / use it
```bash
cd backend && MOCK_AI=1 uvicorn app.main:app --port 8000
cd backend && python ../qa/qa_api_checks.py --out /tmp/qa-out          # P7 checks + P8a–P8e
cd frontend && npm run test && npm run qa:ui -- --revised /tmp/qa-out/revised_artwork.pdf
```

## Known issues / limits
- 6 open P2 bugs (BUG-11 … 14, 16, 18). The real-model checks are done (Gemini, above).
- With a live model, uncached runs differ a little in low-confidence AI rows (vegan claims). The cache in
  `backend/data/llm_cache` makes the recording repeat exactly: run the demo once before recording.
- `MOCK_AI=1` can't read free-form emails (expected). Custom emails need the real model.

## Notes for the next phase
- **Rahul:** please OK (or not) the post-freeze P2 fixes: mine (BUG-09, 10, 15) and the open BUG-13/14/16 (yours). Then the
  real-model run: `LLM_PROVIDER=gemini` or an Anthropic key → `pytest -q -m llm`, eval, the demo 3× (warms the cache, TEST.md §7).
- **Narayan:** BUG-11, BUG-12 (if Rahul OKs them).
- **Vivek:** re-test anything that gets fixed (`qa_api_checks.py` P8a–P8e) and close it in `qa/BUGS.md`.
