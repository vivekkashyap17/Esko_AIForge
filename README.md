# RevBrief AI — change email → designer-ready revision brief

Esko AIForge, Problem 1: *Artwork Change Request → Revision Brief*.

A brand manager uploads the current packaging artwork (PDF), pastes the change-request
email and (optionally) the spec sheet (XLSX). RevBrief AI:

1. extracts every change the email asks for (each tied to a verbatim email quote),
2. finds each affected element on the artwork with its exact location,
3. infers the changes the email did **not** mention (oz value, servings per container,
   honey claims and imagery, nutrition values…),
4. asks about anything missing or conflicting — it never invents numbers,
5. produces a brief: `Element | Current value | New value | Location | Reason | Source`
   plus a separate **Do NOT change** list,
6. lets the user accept / edit / reject each row, then exports a brief PDF, an Excel
   file, an annotated artwork PDF and a copy-ready email to the agency.

> Status: in development (hackathon build). Sections marked *TODO* are filled in P9.

## Repository layout

| Path | What |
|---|---|
| `backend/` | FastAPI app (`app/`), tests (`tests/`) |
| `frontend/` | React + Vite + Tailwind UI |
| `samples/` | Sample artwork PDF, spec sheet, change email and 4 email variants |
| `eval/` | Answer key + scoring script (`run_eval.py`) |
| `progress/` | One handoff file per finished build phase |
| `RevBrief_AI_project_files/` | Team docs: CLAUDE.md, ARCHITECTURE.md, FEATURES.md, TEST.md, DESIGN.md, DOC.md |

## Setup

Requirements: Python 3.11+ and Node 18+.

```bash
# backend
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env            # add ANTHROPIC_API_KEY or GEMINI_API_KEY
uvicorn app.main:app --reload --port 8000     # API docs: http://localhost:8000/docs

# frontend
cd frontend
npm install
npm run dev                           # http://localhost:5173
```

Or start both from the repo root: `./run.sh` (Mac/Linux) or `run.bat` (Windows).

`MOCK_AI=1` in `.env` runs the backend without any LLM calls (fixtures only).

## Try it

Open http://localhost:5173 and click **Try with sample files** — it loads
`samples/artwork_480g.pdf`, `samples/email.txt` and `samples/spec_sheet.xlsx`.

## Tests

```bash
cd backend
pytest -q              # offline suite (conftest sets MOCK_AI=1)
pytest -q -m llm       # real-LLM tests (need an API key; skipped otherwise)
```

## Evaluation

`eval/answer_key.json` is a hand-made list of every row, question, warning and
do-not-change item the brief for the sample should contain (FEATURES.md §3).

```bash
python eval/run_eval.py --demo                 # run the sample in-process and score it
python eval/run_eval.py --demo --mock          # same, without LLM calls
python eval/run_eval.py --brief brief.json     # score a saved brief (GET /api/jobs/{id}/export/json)
python eval/run_eval.py --demo --min-recall 0.8   # exit code 1 below 80% recall
python eval/dump_artwork_text.py --hits-only   # list artwork text lines that hit answer-key keywords
```

Reported: recall of required rows, value accuracy, false rows, duplicate rows,
requested changes found (and non-verbatim email quotes), questions, warnings and
do-not-change coverage.

*TODO (P9): eval result on the sample.*

## Architecture

*TODO (P9): diagram (`submission/architecture.png`).* See `RevBrief_AI_project_files/ARCHITECTURE.md`.

## AI models & technologies

*TODO (P9).* LLM: Anthropic Claude or Gemini (`LLM_PROVIDER`), temperature 0, JSON +
Pydantic validation. PyMuPDF, rapidfuzz, FastAPI, React + Tailwind, reportlab, openpyxl.

## Team

Rahul (backend lead) · Suchismita (AI lead) · Vivek (frontend + QA) · Narayan (spec + exports) · Ayush (data, eval, docs, demo)
