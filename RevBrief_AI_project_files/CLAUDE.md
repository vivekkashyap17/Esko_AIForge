# CLAUDE.md — Instructions for Claude Code

> Project: **RevBrief AI** — Esko AIForge, Problem 1: "Artwork Change Request → Revision Brief"
> Read this file fully before doing anything. Then read `ARCHITECTURE.md`, `FEATURES.md`, `TEST.md`, `DESIGN.md`, `DOC.md`.

---

## 0. START OF EVERY SESSION — do these steps in order

1. `git pull --rebase origin main`
2. Ask the user: **"Which team member are you? (Rahul / Suchismita / Vivek / Narayan / Ayush)"** — unless they already said it.
3. Read every file in `progress/` (one handoff file per finished phase, e.g. `progress/P2_rahul.md`).
4. Using the **Phase Table (section 3)** work out **which phase this person should do now**:
   - Their next phase whose status is not DONE.
   - Check its **start gate**: every phase listed under "Needs DONE" must have a `progress/P<n>_<name>.md` file with `Status: DONE` and `Gate: PASSED`.
   - If the gate is not met → STOP. Tell the user: *"Phase P<n> cannot start yet. Waiting for P<x> (<owner>)."* Exception: phases marked **early start allowed** may start using mocks.
5. Tell the user: *"You are <name>. Current phase: P<n> — <title>. Tasks: … Gate tests: …"* and wait for "go".
6. Do **only that phase's tasks** (listed in section 4 and in `Team_Work_Plan.pdf`). Only edit files the person owns (section 5).
7. At the end of the phase, run the **phase gate** from `TEST.md` §4. Fix and re-run until everything passes. Never mark a phase DONE with failing tests.
8. Write the handoff file `progress/P<n>_<name>.md` (template in section 6), commit, push, and tell the user:
   *"P<n> DONE. Tell <next owner> to start P<next>."*

---

## 1. What we are building (short)

A web app for a brand manager. Inputs:
- the **current packaging artwork** (PDF): Dancing Fish Berry Crunch Granola, 480 g, US carton
- the **change-request email** from the product team (plain text)
- optional: the **product content/spec sheet** (XLSX)

The app:
1. Extracts every change the email asks for.
2. Finds each affected element on the artwork, with its exact location (bounding box).
3. Infers changes the email did NOT mention but which follow from it (ripple effects).
4. Detects conflicts and missing information, and asks the user questions.
5. Produces a **revision brief table**: `Element | Current value | New value | Location | Reason | Source`.
6. Produces a separate **"Do NOT change"** list.
7. Lets the user **accept / edit / reject** every row, then finalize.
8. Exports: brief PDF, brief XLSX, **annotated artwork PDF** (numbered pins), copy-ready email to the agency.
9. Stretch: **Verify**. Upload the agency's revised artwork and check every accepted row was applied.

The email from Esko (verbatim, stored in `samples/email.txt`):

```
Hi team, we are moving Berry Crunch from 480 g to 600 g from the next production run. We are also simplifying the recipe: the oil is now sunflower oil only, and we are replacing the honey with date syrup. Please remove the line "Start tapping, swishing & shaking your tail fins!" as marketing is replacing it with new copy "Berry good mornings start with a splash of crunch". The new barcode is coming from the GS1 team next week, so leave that empty for now.
```

---

## 2. Golden rules (the judges score these, so never break them)

1. **Never invent data.** If a new value is not known (new nutrition numbers, ingredient order, barcode), the row gets `new_value = null`, `needs_input = true`, and a `Question` is created. The LLM must never guess numbers.
2. **Every row has evidence:** an email quote, artwork text + bounding box, a spec cell, or a user answer.
3. **Maths in code, not in the LLM.** Unit conversion, servings per container and rounding are deterministic Python in `backend/app/rules/`.
4. **Anti-hallucination guard.** Every `current_value` claimed by the AI must be found in the extracted artwork text (fuzzy match ≥ 88). If it isn't, set `verified_on_artwork = false`, lower the confidence, and show a warning.
5. **Separate "requested" from "inferred".** `source_type` is one of `email | inferred | user_answer | spec`, shown as a badge.
6. **Ask, don't assume.** Anything ambiguous becomes a `Question` with options and a "why we ask" line.
7. **Every phase ends with green tests.** Unit tests for the new code, plus the phase gate in `TEST.md`.
8. **Prototype over perfection.** A small thing that works end-to-end beats a big unfinished thing.

---

## 3. Phase Table (the build order)

The main line is **sequential**: a phase starts only when the phases it needs are DONE and their gate tests have passed.
Two side lanes (**B** and **C**) are allowed to run in parallel because they use mocks and touch only their owner's folder, so they can't conflict. Without them the work does not fit before the deadline.

| Phase | Owner | Title | Needs DONE (start gate) | Planned time (IST) |
|---|---|---|---|---|
| **P0** | Rahul | Repo, skeleton, schemas, mock API | – | Dec 2, 15:30–16:15 |
| **P1** | Ayush | Sample data, answer key, eval script, test harness | P0 | Dec 2, 16:15–18:30 |
| **P2** | Rahul | PDF parsing + search + deterministic rules | P1 | Dec 2, 18:30–22:30 |
| **P3** | Suchismita | All AI features | P2 | Dec 2 22:30 – Dec 3 04:30 |
| **P4** (lane B) | Narayan | Spec reader + all exports | P2 | Dec 2, 22:30 – Dec 3 02:00 |
| **P6a** (lane C) | Vivek | Full UI on mock data — **early start allowed** | P0 | Dec 2, 17:00–23:30 |
| **P5** | Rahul | Pipeline + real API + integration tests + eval | P3, P4 | Dec 3, 08:00–11:30 |
| **P6b** | Vivek | Connect UI to real API, polish, frontend tests | P5, P6a | Dec 3, 11:30–14:00 |
| **P7** | Vivek | **Full QA**: every feature, end-to-end; bug list | P6b | Dec 3, 14:00–15:30 |
| **P8** | Bug owners | Bug-fix round + regression; Vivek re-tests | P7 | Dec 3, 15:30–18:00 (**FEATURE FREEZE 18:00**) |
| **P9** | Ayush (+Vivek drives demo, Rahul submits) | Demo video + submission package + submit | P8 | Dec 3, 18:00–21:30, **submit by 22:00** |

Hard deadline: **Dec 3, 11:59 PM IST.**

---

## 4. Phase tasks (summary; full detail in `Team_Work_Plan.pdf`)

**P0 – Rahul:** create the folder structure from ARCHITECTURE.md §2 (with empty `__init__.py` in every Python package, plus `progress/` and `qa/` folders containing `.gitkeep`). Copy `schemas.py` exactly from ARCHITECTURE.md §4. Add `config.py`, `store.py`, `dev_mocks.py` (`mock_artwork()`, `mock_brief()` with ~12 realistic rows), and `main.py` with every route from §5 returning dev_mocks data. Also `requirements.txt`, `.gitignore`, `.env.example`, `run.sh`, `run.bat`, `pytest.ini`. Tests: `tests/test_api_routes_mock.py`.

**P1 – Ayush:** `samples/` (artwork, spec, email.txt, `email_variants/`), `eval/answer_key.json`, `eval/run_eval.py`, `backend/tests/conftest.py` (shared fixtures), `tests/test_eval_tool.py`, README skeleton.

**P2 – Rahul:** `parsing/` (extract, render, panels, search), `rules/` (units, servings, text_fit, ripple), `parsing/sample_artwork.json` produced from the real sample. Tests: `test_parsing_*.py`, `test_rules_*.py`.

**P3 – Suchismita:** everything in `ai/`: mocks, llm_client (with cache), prompts, email_extractor, element_labeler, locator, impact, vision, guard, conflicts, answers, do_not_change. Tests: `test_ai_*.py` (offline with `MOCK_AI=1`, and real-LLM tests marked `@pytest.mark.llm`).

**P4 – Narayan:** `spec/reader.py`, `export/` (brief_xlsx, brief_pdf, annotate, agency_email, `_try_exports.py`). Tests: `test_spec_*.py`, `test_export_*.py`.

**P5 – Rahul:** `pipeline.py` (run_analysis, merge_rows, status, audit), replace the mock routes with real ones, wire up the exports and `/api/demo`. Tests: `test_integration_pipeline.py`, `test_integration_api_flow.py`. Eval recall ≥ 80%.

**P6a – Vivek:** React + Vite + Tailwind app; every page and component from DESIGN.md built on `frontend/src/mocks/*.json`.
**P6b – Vivek:** switch to the real API, fix data-shape issues, polish. Frontend tests (`vitest`): Badge, ConfidenceBar, BriefTable actions, scale maths in ArtworkViewer. `npm run build` must pass.

**P7 – Vivek:** run the full QA checklist in TEST.md §6 and write `qa/BUGS.md` and `qa/QA_REPORT.md`.

**P8 – each bug owner:** fix the bugs assigned to them in `qa/BUGS.md`. For each one: write a failing test, fix it, run the full test suite, push, and note the fix in `progress/P8_<name>.md`. Vivek re-tests and marks bugs CLOSED.

**P9 – Ayush:** `submission/` (writeup, architecture.png, demo script, eval_result, pitch notes), final README, demo video (< 2 min; Vivek drives the UI). Rahul submits on HackerEarth.

---

## 5. Ownership Table (who edits what)

Pushing directly to `main` only works if nobody edits the same file. This table is law, in every phase.

| Owner | Owns these paths |
|---|---|
| **Rahul** | `backend/app/main.py`, `schemas.py`, `config.py`, `store.py`, `dev_mocks.py`, `pipeline.py`, `backend/app/parsing/**`, `backend/app/rules/**`, `backend/app/verify/**`, `backend/requirements.txt`, `backend/pytest.ini`, `.gitignore`, `.env.example`, `run.sh`, `run.bat`, `backend/tests/test_api_*.py`, `test_parsing_*.py`, `test_rules_*.py`, `test_integration_*.py`, `test_verify_*.py` |
| **Suchismita** | `backend/app/ai/**`, `backend/tests/test_ai_*.py` |
| **Vivek** | `frontend/**`, `qa/**` |
| **Narayan** | `backend/app/spec/**`, `backend/app/export/**`, `backend/tests/test_spec_*.py`, `backend/tests/test_export_*.py` |
| **Ayush** | `samples/**`, `eval/**`, `backend/tests/conftest.py`, `backend/tests/test_eval_*.py`, `submission/**`, `README.md` |
| **Each phase owner** | their own handoff file `progress/P<n>_<name>.md` (one file per phase, so no clashes) |
| Nobody (ask the whole team first) | `CLAUDE.md`, `ARCHITECTURE.md`, `FEATURES.md`, `DESIGN.md`, `DOC.md`, `TEST.md` |

If a change is needed in someone else's file: STOP. Tell the user *"This needs a change in `<file>` (owner: `<name>`). Add it to qa/BUGS.md or message them."* Then continue on your side with a workaround or mock.

New Python packages go through Rahul (`requirements.txt`). New npm packages are Vivek's call.

---

## 6. Handoff file template: `progress/P<n>_<name>.md`

```markdown
# P<n> — <title> — <name>
Status: DONE            # or IN PROGRESS / BLOCKED
Gate: PASSED            # or FAILED
Date/time: <IST>

## What was built
- <file>: <one line>

## How to run / use it
<commands, function names, example call>

## Test results
- Unit tests: <command> → <N passed, 0 failed>
- Phase gate (TEST.md §4 P<n>): <each check → pass>
- Eval (if relevant): recall <x>% , false rows <y>

## Known issues / limits
- …

## Notes for the next phase
- …
```

---

## 7. Git workflow

```bash
git pull --rebase origin main                    # start of every session
git add <only your files>                        # never `git add .` blindly
git commit -m "[P3][suchismita] email extractor with verbatim check"
git pull --rebase origin main
git push origin main
```
- Commit and push at least every hour **and** at the end of the phase.
- **Never** `git push --force`. **Never** commit `.env`, `node_modules/`, `.venv/`, `backend/data/`, `__pycache__/`.
- **Never** auto-format files you don't own.
- If a rebase conflict appears: `git rebase --abort` and tell the team. It means someone broke ownership.
- Have uncommitted work and need to pull? `git stash && git pull --rebase origin main && git stash pop`.

---

## 8. Tech stack (don't change without team agreement)

| Layer | Choice |
|---|---|
| Backend | Python 3.11, FastAPI, Uvicorn, Pydantic v2, pytest |
| PDF parsing | PyMuPDF (`pymupdf`). The artwork is a vector PDF with real text. OCR only as a fallback |
| Fuzzy matching | `rapidfuzz` |
| Spec sheet | `openpyxl` / `pandas` |
| LLM | Pluggable: Anthropic (`claude-sonnet-5-5`) **or** Gemini (model from env), chosen by `LLM_PROVIDER` |
| Exports | `reportlab`, `openpyxl`, PyMuPDF |
| Frontend | React 18 + Vite + JavaScript + Tailwind, `axios`, `vitest` + `@testing-library/react` |
| Storage | In-memory dict + files in `backend/data/jobs/<job_id>/` (no database) |

## 9. How to run

```bash
# backend
cd backend && python -m venv .venv
# Windows: .venv\Scripts\activate | Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env          # add your API key
uvicorn app.main:app --reload --port 8000
pytest -q                            # offline tests (MOCK_AI=1 set by conftest)
pytest -q -m llm                     # real LLM tests (needs a key)

# frontend
cd frontend && npm install && npm run dev      # http://localhost:5173
npm run test        # vitest
npm run build       # must pass before P6b is DONE
```
Mock switches: `MOCK_AI=1` (backend AI uses fixtures), `VITE_USE_MOCKS=1` (UI uses `src/mocks/*.json`).

## 10. Coding conventions

- Python: type hints, Pydantic models from `schemas.py` for everything passed between modules, pure functions where possible, a docstring with an example.
- `logging`, not `print`. A failed pipeline step never crashes the app: catch it, append to `brief.warnings`, continue.
- LLM calls only through `ai/llm_client.call_json`. Prompts live in `ai/prompts/*.md`.
- IDs: `R1…` rows, `Q1…` questions, `D1…` do-not-change, `C1…` changes, `E1…` elements, `B<page>_<n>` blocks.
- Coordinates in PDF points, origin top-left.
- Files under 300 lines.

## 11. Things Claude Code must NOT do

- Start a phase whose gate is not met (except early-start lanes on mocks).
- Mark a phase DONE with failing or skipped gate tests (only `@pytest.mark.llm` may be skipped when there is no key, and the handoff must say so).
- Edit files outside the current person's ownership.
- Add a database, auth, Docker or deployment.
- Build a chatbot as the main UI.
- Hardcode sample-specific answers in the pipeline (no `if "Berry Crunch" in text`).
- Commit secrets.
