# RevBrief AI — frontend (owner: Vivek)

React 18 + Vite 7 + Tailwind 3. Screens and components follow `RevBrief_AI_project_files/DESIGN.md`;
data shapes follow `ARCHITECTURE.md` §4, API calls follow §5. Needs Node 20.19+.

```bash
npm install
npm run dev          # http://localhost:5173, real API (/api proxied to the backend on :8000)
npm run dev:mock     # same UI on src/mocks/*.json, no backend needed (VITE_USE_MOCKS=1 via .env.mock)
npm run test         # vitest (jsdom)
npm run build        # production build → dist/
npm run smoke        # headless-Chrome walk through every page in mock mode; fails on any console error
npm run smoke -- --live   # same full flow against the real backend on :8000 (CHROME_PATH=… if Chrome isn't found)
```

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
