# P6a — Full UI on mock data — Vivek
Status: DONE
Gate: PASSED
Date/time: Dec 2 2026, 19:55 IST

## What was built
All in `frontend/` (React 18.3 + Vite 7.3 + Tailwind 3.4, JavaScript, axios, react-router 7, lucide-react icons, Inter font bundled offline).
- `package.json`, `vite.config.js` (dev proxy `/api → :8000`, vitest config), `tailwind.config.js`, `postcss.config.js`, `index.html`, `.env.mock` (`VITE_USE_MOCKS=1`), `README.md`.
- `src/api.js`: every route from ARCHITECTURE.md §5; turns FastAPI errors into clear messages ("Can't reach the RevBrief server…" when the backend is down). Uses `src/mockApi.js` when `VITE_USE_MOCKS=1`.
- `src/mockApi.js`: in-browser copy of the P0 mock routes (status steps, answers fill linked rows, PATCH edit → "edited", finalize 409 → 200, exports, verify). Jobs are kept in sessionStorage, so a page refresh keeps your decisions.
- `src/mocks/brief.json`, `artwork.json`: dumped with `python -m app.dev_mocks --dump`; `page-0.png` and `public/mock-exports/*` come from `mock_files.py`.
- `src/context/BriefContext.jsx`: one context (no Redux) for brief + artwork + actions (row patch, bulk accept, answers + 1 s row flash, finalize).
- Pages (DESIGN.md §3):
  - `UploadPage`: PDF/XLSX drop zones, email box, validation (PDF required, email ≥ 20 chars, spec .xlsx), "Try with sample files".
  - `AnalyzingPage`: 6 steps driven by `/status` polled every 1 s, live facts, error + retry.
  - `ReviewPage`: artwork 45% / brief 55%, questions banner, warnings banner, filters with counts, "Accept all high-confidence (≥ 0.85)", Do-NOT-change list, progress bar and Finalize with the DESIGN.md tooltip.
  - `ExportPage`: summary, 4 download cards, agency email with Copy, link to Verify.
  - `VerifyPage`: revised PDF → applied / not applied / partial / can't verify, plus "Unexpected changes".
- Components (DESIGN.md §4):
  - `ArtworkViewer`: image + SVG pins, `scale = image_width / page.width`; click row ↔ pin, zoom to bbox, pulsing pin, hover tooltip, zoom/fit, do-not-change boxes, legend.
  - `BriefTable` + `BriefRowView`: two-line rows with the 6 columns + confidence + ✓ ✎ ✗ and undo.
  - Others: `RowEditor`, `QuestionPanel` (drawer, option buttons + free text + "Why we ask"), `DoNotChangeList`, `Badge`, `ConfidenceBar`, `EvidencePopover`, `StepProgress`, `WarningsBanner`, `FileDrop`, `AppHeader`, `StatusViews` (loading / error states, never a blank screen).
- `src/utils/`:
  - `theme.js`: colour tokens, shared with the Tailwind config.
  - `labels.js`: DESIGN.md §5 wording, used exactly.
  - Helpers: `briefUtils.js`, `geometry.js`, `errors.js`, `download.js`.
- Tests: `Badge.test.jsx`, `ConfidenceBar.test.jsx`, `BriefTable.test.jsx`, `ArtworkViewer.test.jsx` (scale maths), `briefUtils.test.js`, `mockApi.test.js`, `pages/pages.test.jsx` (every page renders, fails on any console.error/warn).
- `scripts/smoke.mjs` (`npm run smoke`): headless Chrome walks the full flow at 1366×768, takes screenshots, and fails on any browser console error.

## How to run / use it
```bash
cd frontend && npm install
npm run dev:mock        # UI on mock data, no backend: http://localhost:5173
npm run dev             # UI on the real API (start backend on :8000 first, or ./run.sh)
npm run test            # vitest
npm run build
npm run smoke           # browser check, mock mode   |  npm run smoke -- --live  (backend running)
```

## Test results
- Unit tests: `cd frontend && npm run test` → **90 passed, 0 failed** (7 files)
- Phase gate (TEST.md §4 P6a), "all pages render with mocks; no console errors":
  - `npm run smoke` (mock mode, real Chrome 1366×768) → **65 checks passed, 0 console errors, 0 warnings** → pass
  - It covers Upload (validation errors), Analyzing (6 steps), Review (rows, badges, not-found chip, needs-input, row ↔ pin, evidence popover, all 5 filters = tab counts, accept / edit / reject / undo, bulk accept only ≥ 0.85, Finalize disabled + tooltip, questions → rows update + flash → Finalize), Export (4 downloads open, JSON finalized, Copy), Verify, refresh keeps decisions, unknown job, unknown route.
  - `pages.test.jsx` (jsdom): Upload / Analyzing / Review / Export / Verify render with no console.error or console.warn → pass
- Checked early (P6b items):
  - `npm run build` and `npm run build:mock` succeed.
  - `npm run smoke -- --live` against Rahul's P0 FastAPI mock backend → **65/65, 0 console errors**: the UI matches the API contract.
  - Fits 1366×768 and 1366×657 (a 768 screen minus browser chrome): no page scroll, Finalize visible.
  - Backend stopped (QA D7): Upload and Review show "Can't reach the RevBrief server…" with Try again, not a blank screen.
- Whole repo: `cd backend && pytest -q` → 59 passed (backend untouched; 11 warnings are the known `utcnow` DeprecationWarning).
- `npm audit` → 0 vulnerabilities.

## Known issues / limits
- Mock artwork + page image are the P0 placeholders from `dev_mocks.py` (1224×792 pt), not the real sample (1292×1081 pt). Pins line up with the placeholder image.
- In mock mode, PDF / XLSX / annotated downloads are static placeholder files (`public/mock-exports/`) and don't reflect your decisions. JSON and the agency email are built live. "Generate brief" in mock mode ignores the uploaded files, like the P0 backend does.
- Accept is disabled for rows that still need input (`new_value == null`): answer the question, edit the value, or reject. This follows golden rule 1 (never invent data); say so if the team prefers otherwise.
- With the P0 backend, `/analyze` sets every status step at once, so the step-by-step ticking only shows in mock mode until P5's pipeline updates the status as it runs.
- Not built: keyboard shortcuts / dark mode (FEATURES S3 stretch).
- npm choices (Vivek's call):
  - react-router-dom **7** instead of 6, because 6.x has a high-severity advisory.
  - Vite 7 / vitest 4 / jsdom 26, because Vite 8, vitest 5 and jsdom 27 need Node 22+ (the team has Node 20).
  - playwright-core for the smoke test: it uses the installed Chrome, no browser download.
- Root `.gitignore` (Rahul) has a Python `lib/` rule that would silently ignore any `frontend/**/lib/` folder. Helpers live in `src/utils/` instead. Nothing to fix now, just FYI.

## Notes for the next phase
- **Vivek (P6b, after Rahul's P5 is DONE):** `npm run dev` already talks to the real API, so there is no code switch to flip. On the real pipeline, check:
  - the page `image_url` and pins on the real dieline (4 panels, back panel holds most copy)
  - long ingredient text in table cells
  - real `/status` timing
  - export error bodies

  The TEST.md P6 vitest tests already exist (Badge colours, ConfidenceBar thresholds, BriefTable callbacks, ArtworkViewer scale maths): extend them, don't rewrite. `npm run smoke -- --live` is ready for P7 E2E.
- **Rahul (P5):** the UI relies on these (all true for the P0 routes; please keep them):
  - `/analyze` runs synchronously while `/status` is readable (the UI polls every 1 s during the call), and status is set as each step starts.
  - `/finalize` 409 `detail = {message, pending_rows, unanswered_questions}`.
  - `/export/{fmt}` sends `Content-Disposition` with a filename.
  - `/export/email` returns text/plain.
- **Everyone:** P6a is a side lane; nobody waits on it. P6b starts when P5 is DONE.
