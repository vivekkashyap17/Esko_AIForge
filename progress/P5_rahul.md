# P5 — Pipeline + real API + integration tests + eval — Rahul
Status: DONE
Gate: PASSED (offline). The real-LLM gate items (`-m llm`: /api/demo < 90 s, eval recall ≥ 80% with the real model) were SKIPPED: no API key on this machine (allowed by CLAUDE.md §11). **Run them once a key is in `.env`** (commands below).
Date/time: Dec 3 2026, 14:25 IST

## What was built
- `backend/app/pipeline.py`:
  - `prepare_artwork(job_id)`: parse + render at upload.
  - `run_analysis(job_id)`: ARCHITECTURE §1 order (label → spec → email → email rows → ripple → merge → impacts → vision → merge → guard → questions → do-not-change → warnings); status updated at each step.
  - Every step is wrapped: a failure adds `"<step> failed: <Type>: <msg>"` to `brief.warnings` and the pipeline continues.
  - `merge_rows(*lists)`: same element_type + overlapping bbox (or same text when no bbox) = duplicate. Priority email > spec > user_answer > rule > AI. The loser's evidence and question ids are kept; a rule value fills an unknown. Two email rows for different changes in one element (oil + honey) stay separate. Renumbers R1…Rn.
  - `refresh_warnings()`.
- `backend/app/main.py`: all mock routes replaced with real calls.
  - `/jobs`, `/demo`: parse the PDF at upload. A bad PDF → 400. `/demo` → 404 if `samples/` is missing.
  - `/analyze`: runs the pipeline (409 if finalized).
  - `/answers`: `apply_answers` + guard again + warnings refresh; ValueError → 400.
  - PATCH rows: edit → "edited" + user evidence + audit.
  - `/finalize`: 409 → 200 rules. After finalize, PATCH and answers → 409.
  - `/export/{pdf,xlsx,annotated,json,email}`: Narayan's functions.
  - `/verify`: real diff.
  - `/health` also reports `llm_key`.
- `backend/app/verify/diff.py` (stretch S1): `verify_revision(brief, old, new)`. Each accepted/edited row is applied / not_applied / partially_applied / cannot_verify; do-not-change text that disappeared → `unexpected_changes`.
- `backend/app/store.py`: `Job.base_warnings` (step failures + spec warnings, kept across answer refreshes), `store.drop()`.
- `backend/requirements.txt`: + `pypdf` (Narayan's request).
- **Removed** `backend/app/mock_files.py` (P0 placeholders) and `tests/test_api_routes_mock.py` (replaced by `test_api_routes.py`). `dev_mocks.py` stays: P4 tests and the frontend mocks still use it.
- Tests:
  - `test_integration_pipeline.py`: steps, 6 failure-injection cases, bad spec, no key, variants, `merge_rows`, eval gate offline + `llm`.
  - `test_integration_api_flow.py`: full flow + verify with a redacted "revised" PDF.
  - `test_api_routes.py`: error paths.
  - `test_verify_diff.py`.

## How to run / use it
```bash
cd backend
pytest -q                                   # offline, MOCK_AI=1
python ../eval/run_eval.py --demo --mock    # offline eval
# with a key in ../.env (ANTHROPIC_API_KEY=… or LLM_PROVIDER=gemini + GEMINI_API_KEY=…):
pytest -q -m llm                            # real-LLM gate (P3 + P5)
python ../eval/run_eval.py --demo --min-recall 0.8
uvicorn app.main:app --reload --port 8000
```

## Test results
- Unit + integration: `cd backend && pytest -q` → **269 passed, 5 skipped, 0 failed** (whole suite; the 5 skips are `@pytest.mark.llm`: 4 from P3, 1 from P5).
- Phase gate (TEST.md §4 P5):
  - `test_integration_pipeline.py` (MOCK_AI=1): Brief valid; status goes parsing → reading_email → locating → ripple → inferring → checking → questions → done; a failing step (6 different steps tested) adds a warning instead of crashing → pass
  - `test_integration_api_flow.py` (MOCK_AI=1): /demo → /analyze → /answers → PATCH accept/edit/reject → /finalize 409 then 200 → /export/{pdf,xlsx,annotated,json,email} → /verify → pass
  - All 4 email variants end-to-end, no crash (irrelevant → 0 rows; conflict → conflict question) → pass
  - Whole suite green → pass
  - Real LLM: /api/demo < 90 s; recall ≥ 80%, ≤ 2 false rows, ≥ 4 questions → **SKIPPED (no API key)**
- Eval `python eval/run_eval.py --demo --mock` (full pipeline through the API, MOCK_AI=1):
  - **recall 100% (7/7), value accuracy 100%, 0 false rows, 0 duplicates**, bonus K14 + K15
  - changes 5/5, 11 questions (KQ1–KQ9 all matched), do-not-change KD1/2/3/4/6/7
  - demo + analyze ≈ 1.3 s
- Eval `--demo` with MOCK_AI=0 and **no key**: no crash; warning `reading_email failed: LLMUnavailable: no API key …`; 0 rows. This is the expected degraded mode, not the real result.
- Real server smoke test (uvicorn): /demo, /analyze, /status, all 4 file exports → 200, no errors in the log.

## Known issues / limits
- Real-LLM recall/latency not measured yet (no key). The pipeline uses ≤ 5 LLM calls + 1 vision call; responses are cached in `backend/data/llm_cache/`.
- `/analyze` is synchronous (as specified). With MOCK_AI=1 it finishes before the UI's first status poll, so the UI will mostly see `done` immediately.
- Without a key and with MOCK_AI=0, the brief is empty except do-not-change; the warning explains why (UI should show the yellow banner).
- Verify is text-based: image changes and barcode graphics are `cannot_verify`.

## Notes for the next phase
- **Vivek (P6b):** switch to the real API. Shapes are unchanged from P0, but ids/rows are real now (9 rows, 11 questions on the demo).
  - `/answers` and PATCH → 409 after finalize.
  - Upload errors → 400 with `detail` text.
  - `warnings` include `"<step> failed: …"` when something breaks.
  - `/api/health` has `llm_key` (show a hint when false and `mock_ai` is false).
- **Team:** someone with an API key, please run `pytest -q -m llm` and `python eval/run_eval.py --demo --min-recall 0.8` and paste the numbers here (or in P7).
