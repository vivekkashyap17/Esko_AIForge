# P0 — Repo, skeleton, schemas, mock API — Rahul
Status: DONE
Gate: PASSED
Date/time: Dec 2 2026, 16:09 IST

## What was built
- `backend/app/schemas.py`: copied exactly from ARCHITECTURE.md §4.
- `backend/app/config.py`: `get_settings()` reads env / `.env` (repo root). Relative `DATA_DIR` resolves against the repo root, so it works from `./` and `./backend`. Re-reads env on every call (tests can `monkeypatch.setenv`).
- `backend/app/store.py`: thread-safe in-memory `store` (jobs, status, artwork, brief) + audit trail (`add_audit`, `audit_for_row`). Files in `<DATA_DIR>/jobs/<job_id>/`.
- `backend/app/dev_mocks.py`: `mock_artwork()` (1 page, 20 blocks, 17 elements, 4 panels), `mock_brief()` (12 rows, 5 questions, 6 do-not-change, 2 warnings), `mock_changes()`, `mock_verify_report()`, `MOCK_EMAIL`.
- `backend/app/mock_files.py`: placeholder page PNG / brief PDF / XLSX (4 sheets) / annotated PDF / agency email for the mock routes. **Temporary, delete in P5.**
- `backend/app/main.py`: every route from ARCHITECTURE.md §5 + `GET /api/health`; CORS for `localhost:5173`.
- Packages with empty `__init__.py`: `parsing/ rules/ verify/ ai/ spec/ export/`; `ai/prompts/`; `progress/` and `qa/` with `.gitkeep`.
- `backend/requirements.txt`, `backend/pytest.ini` (adds `pythonpath = .`), `.env.example`, `run.sh`, `run.bat` (CRLF), `.gitignore` (+ `backend/data/`, `node_modules/`, `frontend/dist/`).
- `backend/tests/test_api_routes_mock.py`: 25 tests.

## How to run / use it
```bash
cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000      # http://localhost:8000/docs
pytest -q
# or from repo root: ./run.sh   (Windows: run.bat)
```
Mock flow: `POST /api/demo` → `POST /api/jobs/{id}/analyze` → `GET /brief`, `/artwork`, `/pages/0.png` → `POST /answers` → `PATCH /rows/{rid}` → `POST /finalize` → `GET /export/{pdf|xlsx|annotated|json|email}`.

Python:
```python
from app.dev_mocks import mock_brief, mock_artwork
brief = mock_brief("job1"); art = mock_artwork("job1")
```
Frontend mock JSON (Vivek): `cd backend && python -m app.dev_mocks --dump ../frontend/src/mocks`

## Test results
- Unit tests: `cd backend && pytest -q` → 25 passed, 0 failed
- Phase gate (TEST.md §4 P0):
  - `uvicorn app.main:app` starts with no errors → pass (health, demo, analyze, page PNG, CORS preflight checked over real HTTP)
  - every §5 route returns 200 / documented code with a schema-valid body → pass
  - `from app.schemas import *` works; `Brief(**dev_mocks.mock_brief().model_dump())` round-trips → pass
  - `.env` is in `.gitignore` → pass

## Known issues / limits
- All routes serve mock data; `/analyze` returns `mock_brief()` regardless of input.
- Mock artwork texts are placeholders shaped like the sample carton, **not** the real artwork. P2 produces `parsing/sample_artwork.json` from the real PDF.
- `/answers` is a simple stand-in (records the answer, fills linked `needs_input` rows). P5 wires `ai.answers.apply_answers` + guard.
- `PATCH` rows after finalize → 409. `GET /brief` and exports before analyze → 404.
- `schemas.py` uses `datetime.utcnow` (copied exactly), which gives a DeprecationWarning on Python 3.12. Harmless.
- Built and tested on Python 3.12 (spec says 3.11; no 3.12-only features used).
- The 6 .md files live in `RevBrief_AI_project_files/`, not the repo root, so Claude Code won't auto-load `CLAUDE.md`. Moving them needs team agreement (CLAUDE.md §5).

## Notes for the next phase
- **Ayush (P1):** `conftest.py` is yours. My test uses its own `api` fixture (tmp `DATA_DIR`) so it won't clash with your `client` fixture. `/api/demo` already reads `samples/artwork_480g.pdf`, `samples/email.txt`, `samples/spec_sheet.xlsx` when they exist.
- **Vivek (P6a, may start now):** API contract is live at `/docs`. Dump mocks with the command above. Row `status`, question `answer` and `finalized` persist in memory per job.
- **Narayan (P4):** build exports against `dev_mocks.mock_brief()` / `mock_artwork()`; `mock_files.py` shows the expected 4 XLSX sheets and 6 columns.
