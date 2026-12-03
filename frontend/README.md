# RevBrief AI — frontend (owner: Vivek)

React 18 + Vite 7 + Tailwind 3. Screens and components follow `RevBrief_AI_project_files/DESIGN.md`;
data shapes follow `ARCHITECTURE.md` §4, API calls follow §5. Needs Node 20.19+.

```bash
npm install
npm run dev          # http://localhost:5173 (or the next free port, see below), real API (/api proxied to the backend on :8000)
npm run dev:mock     # same UI on src/mocks/*.json, no backend needed (VITE_USE_MOCKS=1 via .env.mock)
npm run test         # vitest (jsdom)
npm run build        # production build → dist/
npm run smoke        # headless-Chrome walk through every page in mock mode; fails on any console error
npm run smoke -- --live   # same full flow against the real backend on :8000 (CHROME_PATH=… if Chrome isn't found)
npm run qa:ui -- --out /tmp/qa-img --revised /tmp/qa-out/revised_artwork.pdf   # P7/P8 QA walk (see qa/QA_REPORT.md)
```

**Port:** the dev server prefers 5173. If another app already uses it (e.g. a Docker container), Vite moves to
5174, 5175, … and prints the real address on the `➜  Local:` line. Open that one: `localhost:5173` would show the
other app. The backend must run on :8000 (the `/api` proxy target).

**Empty brief with a red "Understanding the email didn't run: no AI key …" block** = the backend has `MOCK_AI=0` and no
key for `LLM_PROVIDER`. Set `MOCK_AI=1` in the root `.env` (offline, saved AI answers), or add a key, and restart the backend.

**Real AI with Gemini** (root `.env`): `LLM_PROVIDER=gemini`, `GEMINI_API_KEY=…`, `GEMINI_MODEL=gemini-3.5-flash-lite`,
`MOCK_AI=0`. A failed AI step (e.g. Gemini busy, HTTP 503) shows in red in plain words, with the raw error under
"Technical details" and a **Run the analysis again** button (`/jobs/<id>/analyzing?again=1`; successful AI answers are
cached, so only the failed part is asked again). The backend itself retries a busy provider 3 times first.

Real API notes (P6b):
- Answers go to `POST /answers` as the **exact option text** or the **typed text**, never both glued together
  (the backend matches option strings exactly). "Enter …" options need a typed value.
- Opening `/jobs/<id>/analyzing` never re-runs a finished analysis (that would wipe decisions); a run already in
  progress is followed by polling `/status`.
- After a row PATCH the warnings are re-read from `GET /brief` (the backend recomputes them).
- The Upload page reads `GET /health`: red if the backend is down, amber if there is no AI key, grey for `MOCK_AI=1`.
- `"<step> failed: …"` warnings are shown in red above the yellow ones.

| Path | What |
|---|---|
| `src/api.js` | axios client for every route; picks `src/mockApi.js` when `VITE_USE_MOCKS=1` |
| `src/mockApi.js` | in-browser copy of the P0 mock backend (answers, row patch, finalize 409, exports, verify), kept in sessionStorage |
| `src/mocks/` | `brief.json`, `artwork.json`, `page-0.png` from `backend/app/dev_mocks.py` |
| `public/mock-exports/` | placeholder PDF / XLSX files the mock API downloads |
| `src/context/BriefContext.jsx` | the one context: current brief + artwork + actions |
| `src/pages/` | Upload, Analyzing, Review, Export, Verify |
| `src/components/` | ArtworkViewer, BriefTable (+ BriefRowView, RowEditor), QuestionPanel, DoNotChangeList, Badge, ConfidenceBar, EvidencePopover, StepProgress, WarningsBanner, … |
| `src/utils/` | colour tokens, UI wording (DESIGN.md §5), brief helpers, bbox → pixel maths |
| `scripts/smoke.mjs` | browser smoke test (playwright-core + the system Chrome); helpers in `smoke-lib.mjs`. Rows are picked from the screen, so it runs on mock data and on the real pipeline |
| `src/test/fixtures/` | real `/api/demo` output from the P5 pipeline (MOCK_AI=1): `demo_brief.json`, `demo_artwork.json` (pages only) |

Refresh the mocks after `dev_mocks.py` changes:
`cd backend && python -m app.dev_mocks --dump ../frontend/src/mocks`

Note: the root `.gitignore` ignores every `lib/` folder (Python rule), so don't create `frontend/**/lib/`.
