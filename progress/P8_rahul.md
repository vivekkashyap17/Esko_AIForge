# P8 — Bug-fix round — Rahul
Status: DONE
Gate: PASSED (for Rahul's bugs)
Date/time: Dec 3 2026, 21:58 IST

## Bugs assigned to Rahul (qa/BUGS.md)
| Bug | Severity | Status (fixer) | Note |
|---|---|---|---|
| BUG-05 | P2-minor | FIXED, ready for Vivek to re-test | Fixed **after the 18:00 freeze** with Rahul's explicit OK (exception to TEST.md §5; P2, own files only, low risk) |

BUG-08 lists `main.py POST /answers` as an *alternative* place for the fix, but its owner is Suchismita. Not touched here,
to avoid two competing fixes.

## BUG-05 — broken PDF upload showed the server's file path
- **Reproduced:** upload `broken.pdf` whose content starts with `%PDF-1.7` but is not a PDF → 400
  `Could not read the artwork PDF: Cannot open PDF: Failed to open file '/…/jobs/<id>/artwork.pdf' as type pdf.`
- **Failing tests first** (all 3 failed before the fix):
  - `tests/test_api_routes.py::test_bug05_broken_pdf_upload_message_has_no_path`
  - `tests/test_api_routes.py::test_bug05_broken_revised_pdf_message_has_no_path` (same leak on `/verify`)
  - `tests/test_parsing_extract.py::test_bug05_open_pdf_error_has_no_path`
- **Fix:**
  - `parsing/render.py` `open_pdf`: the PyMuPDF message (which contains the path) goes to the server log only. The raised
    ValueError says "The file is damaged or is not a real PDF".
  - `main.py`: upload → `Could not read the artwork PDF. Please export it again.`; verify → `Could not read the revised PDF.
    Please export it again.` (details logged).
  - The export 500 message no longer includes the exception text either (same kind of leak).
- **Re-test:** `qa/qa_api_checks.py` D6b: `FAIL BUG-05` → **PASS** (`broken '%PDF' file → 400 'Could not read the artwork PDF.
  Please export it again.'`). No other check changed.

## Test results
- Regression: `pytest -q -k bug05` → 3 passed.
- Whole suite: `cd backend && pytest -q` → **272 passed, 5 skipped, 0 failed** (the 5 skips are `-m llm`, no API key).
- `qa_api_checks.py` against a live backend (MOCK_AI=1): every check PASS except the still-open bugs owned by others:
  B5a BUG-01, B5d BUG-03, B5e BUG-08, B5b BUG-02, C4b BUG-04, C4c BUG-06, D2b BUG-07.

## Notes
- **Vivek:** please re-test BUG-05 (D6b) and set it to CLOSED.
- **Team:** BUG-01 (P0) is still OPEN (Suchismita). Until it's fixed, the recording workaround in BUGS.md applies: answer Q10 before Q7.
