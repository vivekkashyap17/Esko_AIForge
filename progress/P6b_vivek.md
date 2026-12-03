# P6b — UI on the real API, polish, frontend tests — Vivek
Status: DONE
Gate: PASSED
Date/time: Dec 3 2026, 15:03 IST

## What was built
All changes are in `frontend/` (plus this file). `npm run dev` talks to the real FastAPI backend through the Vite proxy (`/api → :8000`); `npm run dev:mock` still runs the UI without a backend.

Data-shape fixes found by running the UI against Rahul's P5 pipeline:
- **Answers sent to `POST /answers` (data bug, fixed).**
  - The bug: the question drawer sent "option: details" (e.g. `Keep current values — R&D confirmed no change: checked with lab`). `apply_answers()` matches option text exactly, so that string became the Nutrition Facts `new_value` (reproduced with curl on the real backend).
  - Now: each card sends either the exact option text or the typed text, never both. "Enter …" options (`Upload/enter values`, `Enter new order`, `Enter value`) focus the text box and need a value before Submit; only the value is sent. Files: `utils/briefUtils.js` (`answerFromDraft`, `optionNeedsText`, `incompleteDrafts`), `components/QuestionPanel.jsx`.
- **Analyzing page no longer re-runs analysis.** It reads `/status` first:
  - `done` → loads the saved brief.
  - Mid-run → follows it by polling ("already running" + Start again).
  - Only a fresh job (`parsing`, 0 %) calls `POST /analyze`.
  - Before this, a page refresh or a second visit to `/analyzing` started a new pipeline and wiped every decision. File: `pages/AnalyzingPage.jsx` (`analysisMode`).
- **Warnings stay fresh after edits.** PATCH returns only the row, but the backend recalculates `brief.warnings`, so the context now re-reads them from `GET /brief`. File: `context/BriefContext.jsx`.
- **Needs-input cell, no dead end.** It now points to the first *open* linked question. When every linked question is answered but the value is still unknown (e.g. Q5 "Keep the claim" leaves R9 needs-input), the cell opens the inline editor instead. File: `components/BriefRowView.jsx`.
- **Backend markers shown as tags.** `[EMPTY PLACEHOLDER] …`, `[REMOVE]`, `[TBD – value pending]` and `[ADD] …` render as small tags on Review and Verify; exports keep the raw text. (`TaggedValue`)
- **`GET /api/health` (Rahul's P5 note).** New `components/ServerNotice.jsx` on Upload:
  - red "Can't reach the RevBrief server…" + Check again, before the user even clicks
  - amber "No AI key on the server…" when `llm_key` and `mock_ai` are both false
  - grey note for `MOCK_AI=1`
- **Failed pipeline steps.** `"<step> failed: …"` warnings show in a red block above the yellow banner. If they leave no rows, the empty table explains that instead of saying "Check the email text". File: `components/WarningsBanner.jsx` (`splitWarnings`).

Polish (DESIGN.md):
- The expanded warnings list (11 warnings on the real demo) scrolls inside the banner, so the table and Finalize stay visible at 1366×768 and 1366×657.
- Placeholder wording in the question cards now matches the behaviour ("…or type your own answer").

Tests:
- `src/test/fixtures/demo_brief.json` + `demo_artwork.json` are the real `/api/demo` output (P5 pipeline, MOCK_AI=1, 9 rows, 11 questions, 16 do-not-change, page 1292×1081 pt → 2693×2253 px).
- TEST.md P6 tests, extended (not rewritten):
  - Badge colours per type (7 types)
  - ConfidenceBar thresholds
  - BriefTable accept / edit / reject callbacks, on mock data **and** on the real brief
  - ArtworkViewer `scale = image_width / page.width` maths, on mock data **and** on the real page (every real bbox inside the image)
- New test files:
  - `src/api.test.js`: real axios client against a fake adapter: multipart field names, `{answers:[…]}` body, PATCH body, timeouts, Content-Disposition filenames, 400 / 409 (detail object) / 422 / network-down / Blob error bodies.
  - `QuestionPanel.test.jsx`: exact strings sent for the real questions.
  - `ServerNotice.test.jsx`
- New cases in `pages.test.jsx`: Analyzing load / resume (no re-run), warnings refresh after edit, red failed-step banner.
- `scripts/smoke.mjs` now picks rows from what is on screen (works on mock data and on the real pipeline). Helpers moved to `scripts/smoke-lib.mjs`.
  - New live-only checks: health notice, spec warnings (D5), answers are exact options or typed values, edit + note survive in the JSON export, re-opening Analyzing doesn't re-run.

## How to run / use it
```bash
cd backend && uvicorn app.main:app --port 8000        # real backend (MOCK_AI=1 for offline)
cd frontend && npm install
npm run dev               # UI on the real API: http://localhost:5173
npm run test              # vitest
npm run build
npm run smoke -- --live   # full browser flow against the backend on :8000
npm run smoke             # same walk in mock mode (no backend)
```

## Test results
- Unit tests: `cd frontend && npm run test` → **134 passed, 0 failed** (10 files; 90 at the end of P6a).
- Phase gate (TEST.md §4 P6b):
  - `npm run test` green (Badge colours per type, ConfidenceBar thresholds, BriefTable accept/edit/reject callbacks, ArtworkViewer `scale = image_width / page.width`) → pass
  - `npm run build` succeeds → pass
  - Full flow against the real backend with `/api/demo`: `npm run smoke -- --live` against Rahul's P5 backend (MOCK_AI=1) → **70 checks passed, 0 console errors, 0 warnings** → pass
    - covers upload + spec, demo, review, pins, evidence, filters, accept / edit / reject / undo, bulk ≥ 0.85, questions, finalize 409 → 200, the 4 downloads (real PDF / XLSX / annotated / JSON), copy email, verify, refresh, unknown job
  - Fits 1366×768 → pass. Also 1366×657, with warnings collapsed and expanded: no page scroll, Finalize visible.
- Mock mode: `npm run smoke` → **68 checks passed, 0 console errors**.
- Extra checks by hand (scripted, real Chrome):
  - **No-key backend** (MOCK_AI=0, no key): Upload shows the amber hint. Review shows the red "reading_email failed: LLMUnavailable…" block and the "part of the analysis failed" empty state. No console errors.
  - **Backend stopped (D7):** Upload shows the red notice on load, "Try with sample files" and Review show "Can't reach the RevBrief server…". No JS errors (only Chrome's own "Failed to load resource" network lines).
- Whole repo: `cd backend && pytest -q` → **269 passed, 5 skipped** (the 5 skips are the `-m llm` tests; no key). Backend untouched.

## Known issues / limits
- **Backend bugs found while testing (not my files, to go into `qa/BUGS.md` in P7):**
  1. **Q10 answer overwrites the servings row** (`ai/conflicts.py` links Q10 to R1 *and* R6; `ai/answers.py` applies it). Answering Q10 "600 g" sets R6 to `600 g servings per container` and overwrites Q7's servings answer. Owners: Suchismita (answers / conflicts), Rahul (pipeline).
  2. **Q5 "Keep the claim" leaves R9 needs-input** with `new_value = null`, so the row can't be accepted; the user has to edit or reject it. The UI now handles it (the cell opens the editor) but the backend should resolve the row (owner: Suchismita, `ai/answers.py`).
  3. Before this fix, `POST /answers` silently accepted any string as a new value ("Keep the claim: legal ok" became the claim text). A combined answer was the UI's fault, but the backend could reject or strip option prefixes. Low priority now that the UI sends exact strings.
- Not measured with a real LLM: no API key on this machine. With MOCK_AI=1, `/analyze` returns in ~0.2 s, so the Analyzing page jumps straight to "Brief ready". Step-by-step ticking with a real model is untested; please check once a key is in `.env` (P7 A1).
- The production bundle still contains the mock data module (`api.js` imports it statically); it is unused in live mode. Only costs ~90 kB.
- An empty brief whose analysis failed can still be finalized (backend allows it). The red banner explains the failure.
- Mocks in `src/mocks/` are still the P0 `dev_mocks.py` data (12 rows, placeholder artwork). The real-data shapes are covered by `src/test/fixtures/`.

## Notes for the next phase
- **Vivek (P7, QA):** start P7 now (P6b is DONE).
  - Use `npm run smoke -- --live` as the E2E base, then do TEST.md §6 by hand.
  - Log backend bugs 1–2 above in `qa/BUGS.md`.
  - Run A1 and D8 with a real key.
- **Suchismita / Rahul:** see bugs 1–2 above.
- **Refresh the test fixtures** after pipeline changes:
  1. Start the backend with `MOCK_AI=1`.
  2. `POST /api/demo`, then `POST /analyze`.
  3. Save the brief to `frontend/src/test/fixtures/demo_brief.json` and `artwork.pages` to `demo_artwork.json`.
