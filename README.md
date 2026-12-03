# RevBrief AI — change email → designer-ready revision brief

Esko AIForge, Problem 1: *Artwork Change Request → Revision Brief*.

A brand manager uploads the current packaging artwork (PDF), pastes the change-request
email and (optionally) the spec sheet (XLSX). RevBrief AI:

1. extracts every change the email asks for (each tied to a verbatim email quote),
2. finds each affected element on the artwork with its exact location,
3. infers the changes the email did **not** mention (servings per container, Nutrition Facts,
   claims such as "No added sugar", barcode, text fit …),
4. asks about anything missing or conflicting — it never invents numbers,
5. produces a brief: `Element | Current value | New value | Location | Reason | Source`
   plus a separate **Do NOT change** list,
6. lets the user accept / edit / reject each row, then exports a brief PDF, an Excel
   file, an annotated artwork PDF and a copy-ready email to the agency, and finally
   **verifies** the agency's revised artwork.

## Quick start

Requirements: **Python 3.11+**, **Node.js 20.19+** (or 22.12+), and a Google Gemini or
Anthropic API key (optional — without a key the sample demo runs offline).

```bash
git clone https://github.com/vivekkashyap17/RevBrief_AI.git
cd RevBrief_AI
cp .env.example .env              # Windows: copy .env.example .env
```

Choose the AI in `.env` (one option):

| Option | Set in `.env` |
|---|---|
| Google Gemini | `LLM_PROVIDER=gemini` and `GEMINI_API_KEY=<your key>` (`GEMINI_MODEL=gemini-3.5-flash-lite` is preset) |
| Anthropic Claude | `LLM_PROVIDER=anthropic` and `ANTHROPIC_API_KEY=<your key>` |
| No key (offline) | `MOCK_AI=1` — saved AI answers, works for the sample files only |

A key exported in the shell (e.g. `export GEMINI_API_KEY=…`) works too; it wins over `.env`.

Start both servers from the repo root — the first start installs everything (2–3 minutes):

```bash
./run.sh          # Mac/Linux (Ctrl+C stops both)
run.bat           # Windows (opens two windows)
```

Or start them by hand in two terminals:

```bash
# terminal 1: backend
cd backend
python3 -m venv .venv                 # Windows: python -m venv .venv
source .venv/bin/activate             # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000     # API docs: http://localhost:8000/docs

# terminal 2: frontend
cd frontend
npm install
npm run dev
```

Open the `Local:` address Vite prints — normally **http://localhost:5173**. If that port is
busy, Vite takes the next free one (5174, …).

If the Upload page shows a yellow *"no AI key"* box, set a key or `MOCK_AI=1` in `.env` and
restart the backend.

## Try it

1. Click **Try with sample files** — it loads `samples/artwork_480g.pdf`, `samples/email.txt`
   and `samples/spec_sheet.xlsx`. With live AI the first analysis takes about 30 s; repeated
   runs are cached and take a few seconds.
2. **Review**: click a row to zoom to it on the artwork, click a pin to select its row, click a
   source badge to see the evidence (email sentence + artwork text).
3. Click **Answer** and answer the questions (servings, weight conflict, nutrition values …):
   the rows fill in.
4. Accept, edit or reject rows (**Accept all high-confidence** does the safe ones), then
   **Finalize brief**.
5. **Export**: brief PDF, Excel, annotated artwork PDF, JSON, and **Copy** the agency email.
6. **Verify**: upload the agency's revised artwork PDF to see which changes were applied.

Or upload your own artwork PDF and paste your own change email (needs a live AI key).
More test emails are in `samples/email_variants/` (conflict, missing info, extra change,
irrelevant).

## Architecture

```mermaid
flowchart LR
  A["Artwork PDF"] --> P1["1. Read the artwork<br/>PyMuPDF text + positions, AI labels"]
  E["Change email"] --> P2["2. Understand the email<br/>LLM + code checks"]
  S["Spec sheet XLSX<br/>(optional)"] --> P6
  P1 --> P3["3. Locate every change<br/>fuzzy search, LLM fallback"]
  P2 --> P3
  P3 --> P4["4. Hidden impacts<br/>rules + LLM + vision"]
  P4 --> P5["5. Guard and merge<br/>values must exist on the artwork"]
  P5 --> P6["6. Ask, don't guess<br/>questions, do-not-change list"]
  P6 --> UI["Review UI<br/>pins, evidence, accept / edit / reject"]
  UI -- answers --> P6
  UI --> X["Exports<br/>brief PDF, Excel, annotated PDF, agency email"]
  X --> V["Verify the revised artwork"]
```

AI is used where language needs understanding (email, element labels, impact reasoning,
imagery); deterministic code does everything that must be exact (positions, weights and
units, servings maths, text fit, merging, the anti-hallucination guard, spec-sheet checks).
Each pipeline step can fail without crashing the brief — the UI shows the failure in plain
words with **Run the analysis again**. Details: `RevBrief_AI_project_files/ARCHITECTURE.md`.

## AI models & technologies

- **LLM**: Google **Gemini 3.5 Flash-Lite** (`gemini-3.5-flash-lite`, `google-genai`) or
  Anthropic **Claude** (`anthropic`), chosen with `LLM_PROVIDER`. One client for all calls:
  JSON-only answers validated with Pydantic (re-asked if invalid), temperature 0, automatic
  retry when the provider is busy, and a disk cache (`backend/data/llm_cache`) so the same
  input gives the same brief.
- **Vision**: the page images are checked for imagery tied to removed ingredients.
- **Backend**: Python, FastAPI, Pydantic, PyMuPDF, rapidfuzz, pandas, openpyxl, reportlab, pypdf.
- **Frontend**: React 18, Vite 7, Tailwind CSS 3.
- **Tests**: pytest, Vitest + Testing Library, Playwright (headless Chrome) end-to-end runs.

## Evaluation

`eval/answer_key.json` is a hand-made list of every row, question, warning and
do-not-change item the brief for the sample should contain (FEATURES.md §3).

Result on the sample with live **Gemini 3.5 Flash-Lite**, no cache:

| Metric | Result |
|---|---|
| Required brief rows found (recall) | **100 % (7 / 7)** |
| Correct new values | **100 % (7 / 7)** |
| False rows / duplicate rows | **0 / 0** |
| Requested changes extracted | **5 / 5** (all quotes verbatim) |
| Key questions asked | **9 / 9** (all 4 required) |
| Do-not-change items matched | **6 / 7** (all 3 required) |
| Upload → finished brief | about **30 s** live, a few seconds cached |

The offline mode (`MOCK_AI=1`) scores the same. The four email variants all behave as
expected: conflict question, *Needs your input* plus a question, the extra allergen row, and
*No changes found*.

```bash
# run from the repo root with the backend venv (backend/.venv/bin/python on Mac/Linux)
python eval/run_eval.py --demo                    # run the sample in-process and score it
python eval/run_eval.py --demo --mock             # same, without LLM calls
python eval/run_eval.py --brief brief.json        # score a saved brief (GET /api/jobs/{id}/export/json)
python eval/run_eval.py --demo --min-recall 0.8   # exit code 1 below 80% recall
python eval/dump_artwork_text.py --hits-only      # artwork text lines that hit answer-key keywords
```

Reported: recall of required rows, value accuracy, false rows, duplicate rows,
requested changes found (and non-verbatim email quotes), questions, warnings and
do-not-change coverage.

## Tests

```bash
cd backend
pytest -q              # offline suite (conftest sets MOCK_AI=1): 294 tests
pytest -q -m llm       # 5 real-LLM tests (need an API key; skipped otherwise)

cd ../frontend
npm run test           # 158 unit/component tests
npm run build          # production build
npm run smoke          # end-to-end in headless Chrome on mock data (needs Google Chrome)
npm run smoke -- --live    # same against the running backend on :8000
```

QA checklist results and the bug list are in `qa/QA_REPORT.md` and `qa/BUGS.md`.

## Repository layout

| Path | What |
|---|---|
| `backend/` | FastAPI app (`app/`: parsing, ai, rules, spec, export, verify) and tests (`tests/`) |
| `frontend/` | React + Vite + Tailwind UI, unit tests and browser test scripts |
| `samples/` | Sample artwork PDF, spec sheet, change email and 4 email variants |
| `eval/` | Answer key + scoring script (`run_eval.py`) |
| `qa/` | QA report, bug list, API check scripts, screenshots |
| `progress/` | One handoff file per finished build phase |
| `RevBrief_AI_project_files/` | Team docs: ARCHITECTURE.md, FEATURES.md, TEST.md, DESIGN.md, DOC.md |

## Limitations

- One artwork and one language per job; multi-SKU ranges and translations are next.
- Verify cannot yet check placeholder rows (barcode, TBD) or removed text.
- A few minor open bugs are listed in `qa/BUGS.md`.

## Team

Rahul (backend lead) · Suchismita (AI lead) · Vivek (frontend + QA) · Narayan (spec + exports) · Ayush (data, eval, docs, demo)
