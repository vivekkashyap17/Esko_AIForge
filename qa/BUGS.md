# RevBrief AI — bug list (P7 QA, re-tested in P8)

Owner of this file: **Vivek** (only Vivek edits it). Fixers: follow the TEST.md §5 fix loop, report in your own
`progress/P8_<name>.md` and tell Vivek. Vivek re-tests and sets the status to CLOSED.

- **P7 (Dec 3 2026, commit `08654ff`):** BUG-01 … BUG-09 found.
- **P8 re-test (Dec 4 2026, commit `3cf6fe3` + Vivek's P8 frontend changes):** all 9 are CLOSED. The P8 round found 7 new bugs:
  BUG-10 … BUG-16, all P2-minor. The 2 frontend ones (BUG-10, BUG-15) are fixed and CLOSED; the other 5 are OPEN.
- **P8 run check (Dec 4, Vivek's machine):** the app would not start → BUG-17 (P0, mine, fixed, CLOSED) and BUG-18 (P2, OPEN).
- **P8 real-AI run (Dec 4, Gemini `gemini-3.5-flash-lite`, first real-model run of the project):** BUG-19 … BUG-26 found.
  With Vivek's go-ahead ("fix all now") Claude fixed them in the owners' files, failing test first, and they are CLOSED.
  **Owners: please review the diffs in your files** (commit commands are split per owner).
  **Totals: 20 CLOSED, 6 OPEN (all P2-minor).**
- Backend run with `MOCK_AI=1`. Every bug was reproduced through the API (`qa/qa_api_checks.py`, check id in the table)
  and/or in Chrome (`npm run qa:ui`). P7 "before" screenshots are in git history: `git show 984ddf2:qa/img/<file>`.

**Re-test any bug:** start the backend, then `cd backend && python ../qa/qa_api_checks.py --out /tmp/qa-out`
(+ `cd frontend && npm run qa:ui -- --revised /tmp/qa-out/revised_artwork.pdf` for the UI ones).
A fixed bug turns its check from `FAIL BUG-xx` to `PASS`.

| Bug | Severity | Owner | Summary | Check | Status |
|---|---|---|---|---|---|
| BUG-01 | P0-blocker | Suchismita | Q10 answer "600 g" overwrites the servings row → "600 g servings per container" | B5a, qa:ui | CLOSED |
| BUG-08 | P1-major | Suchismita | An answer changes the value of an already-accepted row; the row stays "accepted" | B5e, qa:ui | CLOSED |
| BUG-07 | P1-major | Suchismita | Conflicting weights: R1 is pre-filled with "500g" at 95 % while the conflict question is open | D2b | CLOSED |
| BUG-02 | P1-major | Suchismita | Q5 "Keep the claim" leaves R9 needing input with no value | B5b, qa:ui | CLOSED |
| BUG-03 | P1-major | Suchismita | A confirming answer relabels email rows as "From your answer"; the email line is lost | B5d | CLOSED |
| BUG-04 | P2-minor | Suchismita (cc Narayan) | "Keep current values" creates no-op rows (Calories 166 → Calories 166) that go to the agency | C4b | CLOSED |
| BUG-05 | P2-minor | Rahul | A broken PDF upload shows the server's file path in the error message | D6b, qa:ui | CLOSED |
| BUG-06 | P2-minor | Narayan | The agency email leaves out answered decisions (carton size, ingredient order) | C4c | CLOSED |
| BUG-09 | P2-minor | Vivek | At fit zoom, pin 6 is hidden under pin 7 on the Nutrition Facts panel | vitest, qa:ui E1 | CLOSED |
| BUG-10 | P2-minor | Vivek | The new "[NO CHANGE] keep as is" value shows an amber "waiting for input" tag | vitest, qa:ui | CLOSED |
| BUG-11 | P2-minor | Narayan (cc Suchismita) | "[NO CHANGE]" rows are still listed and counted as changes for the agency (email, PDF, red pins) | P8a | OPEN |
| BUG-12 | P2-minor | Narayan | Agency email DECISIONS block repeats row values and lists internal spec-sheet questions | P8b | OPEN |
| BUG-13 | P2-minor | Rahul | Verify says "can't verify" for "keep as is" and "[REMOVE]" rows instead of checking the old text (unchanged / gone) | P8c | OPEN |
| BUG-14 | P2-minor | Rahul | The API accepts a blank new value and accepting a row that still needs input; finalize lets both through | P8d | OPEN |
| BUG-15 | P2-minor | Vivek | Clearing a row's note in the editor did not remove the note | vitest | CLOSED |
| BUG-16 | P2-minor | Rahul (cc Narayan) | A broken .xlsx spec is accepted at upload; analysis then shows "parsing failed: ValueError: …" | P8e | OPEN |
| BUG-17 | P0-blocker | Vivek | `npm run dev` quits with "Port 5173 is already in use" when another app holds 5173: the UI can't start | vitest | CLOSED |
| BUG-18 | P2-minor | Rahul (`run.sh`), Ayush (README) | `run.sh` and README always say `http://localhost:5173`, even when Vite had to use 5174 | by hand | OPEN |
| BUG-20 | P1-major | Suchismita | Busy / rate-limited AI provider (Gemini 503 on ~1 call in 4) is not retried → a step fails, brief empty or partial | pytest | CLOSED |
| BUG-21 | P1-major | Rahul | Real AI: the tagline appears twice (R4 "tagline" + R7 "marketing_copy", same box, same change) | pytest, eval | CLOSED |
| BUG-19 | P2-minor | Vivek | A failed AI step shows the raw provider error (`503 UNAVAILABLE. {'error': …}`) and there is no way to re-run | vitest | CLOSED |
| BUG-22 | P2-minor | Suchismita | Real AI: the "NO ADDED SUGAR" claim row (A7) is missing: the check was left to the model, which never flagged it | pytest | CLOSED |
| BUG-23 | P2-minor | Suchismita | Real AI: the new ingredient value is "Sunflower Oil Only" | pytest | CLOSED |
| BUG-24 | P2-minor | Suchismita | Real AI, conflict.txt: 2 net-weight rows, duplicate questions and a wrong one ("480 g, 600 g. Which is correct?") | pytest | CLOSED |
| BUG-25 | P2-minor | Suchismita | Real AI, missing_info.txt: the tagline gets "[REMOVE]" at 95 % (no question) although its new line comes later (D3) | pytest, D3 | CLOSED |
| BUG-26 | P2-minor | Rahul | `.env.example` has no Gemini model name; the 2.5 models are closed to new keys → "GEMINI_MODEL is not set" | by hand | CLOSED |

**Freeze (TEST.md §5):** after 18:00 Dec 3, only P0 fixes, with Rahul's OK. All open bugs are P2. Rahul decides, per bug,
whether it is fixed before the recording (with his OK, like BUG-05/06) or set to WONTFIX for the submission. None of
them changes the demo path's data. My own fixes need the same OK before they are pushed: P2 BUG-09, 10, 15, and the
P0 BUG-17 (without it the UI does not start on a machine where port 5173 is taken), and the real-AI fixes BUG-19 … 26
(made in Suchismita's and Rahul's files with Vivek's go-ahead; owners should review).

---

## BUG-01  [P0-blocker]   Status: CLOSED
Owner: Suchismita        Area: `ai/conflicts.py` `_spec_qs` (links Q10 to every C1 row, including servings) + `ai/answers.py` `_value_for` (servings branch)
Steps: 1) Try with sample files 2) Answer → Q7 "About 7" → Submit 3) Answer → Q10 "600 g" → Submit
Expected: R6 stays "About 7 servings per container". Q10 (spec sheet 480g vs email 600 g) only confirms the net weight R1.
Actual: R6 becomes **"600 g servings per container"**, shown at 90 % with the badge "From your answer". The nonsense value goes into
the brief PDF, the annotated legend ("R6 … 8 servings per container -> 600 g servings per container") and the agency email
("Change to: 600 g servings per container").
Evidence: qa/img/BUG-01-servings.jpg, qa/img/C3-annotated-legend.jpg (R6 line), qa_api_checks B5a:
`Q7='About 7' → 'About 7 servings per container'; then Q10='600 g' → '600 g servings per container'`
Why P0: wrong data is shown as correct, on the demo path (the spec sheet is uploaded in the demo).
Hint: a weight/spec conflict answer should only fill `net_weight` rows. `replace_servings_count()` must only take a count
(e.g. "About 7"), never a weight.
Workaround (no longer needed): answer Q10 before Q7.
Fixed: Suchismita, `ef853d6` (spec weight question links only net-weight rows; a servings row only takes a count).
**Re-test P8: PASS.** B5a `Q7='About 7' → 'About 7 servings per container'; then Q10='600 g' → 'About 7 servings per container'`.
qa:ui: "R6 keeps 'About 7 servings per container' after Q10" (qa/img/BUG-01-servings.jpg). PDF + legend + agency email now say
"About 7 servings per container" (qa/img/C1-brief-pdf-table.jpg, C3-annotated-legend.jpg). P7 images: `git show 984ddf2:qa/img/BUG-01-servings.jpg`.

## BUG-08  [P1-major]   Status: CLOSED
Owner: Suchismita        Area: `ai/answers.py` `_fill` (alternative: Rahul, `main.py` POST /answers)
Steps: 1) Try with sample files 2) Q7 "About 7" 3) Accept R6 4) answer Q7 again with "10" (API `POST /answers`), or answer Q10 (see BUG-01)
Expected: when an answer changes the value of a row the user already accepted, the row goes back to `pending`, so the user
approves the new value.
Actual: the value changes to "10 servings per container" and the status stays `accepted`. The user approved one value and a
different one is finalized. Together with BUG-01, the wrong servings value reaches the final brief without anyone seeing it.
Evidence: qa_api_checks B5e: `R6 accepted, then Q7='10' → '10 servings per container' status=accepted`
Fixed: Suchismita, `ef853d6` (`_fill` puts an accepted/edited row back to pending when an answer changes its value).
**Re-test P8: PASS.** B5e `… status=pending`; qa:ui: accepted R1, then Q10 → "480g", the row is back to pending in the table.

## BUG-07  [P1-major]   Status: CLOSED
Owner: Suchismita        Area: `ai/conflicts.py` `_weight_qs` (conflict found but the linked row keeps a value) / `ai/email_rows.py`
Steps: 1) Upload samples/artwork_480g.pdf + samples/email_variants/conflict.txt 2) Generate brief
Expected: while Q7 "The email gives different new weights: 500 g, 600 g" is open, R1 has no value and "Needs your input"
(the question itself says "we will not pick one").
Actual: R1 shows **"500g" at 95 %** with Accept enabled, and "Accept all high-confidence (≥ 0.85)" accepts it. Finalize
stays blocked until Q7 is answered, and the answer then corrects R1, so it cannot reach the agency by itself. But the
screen shows one of the two conflicting values as a high-confidence fact (F4).
Evidence: qa_api_checks D2b: `while Q7 is open, R1 new='500g' conf=0.95 needs_input=False`
Fixed: Suchismita, `ef853d6`. **Re-test P8: PASS.** D2b `while Q7 is open, R1 new=None conf=0.5 needs_input=True`;
answering "600 g" then fills R1 with `600g` (checked by hand through the API).

## BUG-02  [P1-major]   Status: CLOSED
Owner: Suchismita        Area: `ai/answers.py` `_value_for` (handles OPT_REMOVE_CLAIM but not OPT_KEEP_CLAIM)
Steps: 1) Try with sample files 2) Answer → Q5 "Keep the claim" → Submit
Expected: R9 ("NO ADDED SUGAR") is resolved as "keep as is": closed as no change, or moved to Do-not-change with the answer as a note.
Actual: R9 keeps `needs_input = true` and `new_value = null`, so it can't be accepted. The user has to type the old text
again or reject the row. (Since P6b the UI opens the editor instead of a dead end.)
Evidence: qa_api_checks B5b: `Q5='Keep the claim' → R9 needs_input=True new=None`
Fixed: Suchismita, `ef853d6` (→ `[NO CHANGE] keep as is`). **Re-test P8: PASS.** B5b `R9 needs_input=False new='[NO CHANGE] keep as is'`;
qa:ui: R9 shows the NO CHANGE tag and Accept is enabled (qa/img/P8-no-change-rows.jpg). Follow-ups: BUG-10 (UI tag colour, fixed), BUG-11.

## BUG-03  [P1-major]   Status: CLOSED
Owner: Suchismita        Area: `ai/answers.py` `_fill` (always sets `source_type="user_answer"`, `source_ref="Qn answer"`)
Steps: 1) Try with sample files 2) Q10 "600 g" (the email value) 3) look at R1's badge, or the PDF/XLSX Source column
Expected: when an answer just confirms the value the email asked for, R1 keeps "Requested in email / Email line 1".
The answer is added as extra evidence.
Actual: R1 becomes "From your answer / Q10 answer". R4 does the same after Q8, whose answer is the email's own text. The email trace disappears
from the badge, the brief PDF and the XLSX "Source type" column (W2 source badges, W14 audit trail).
Evidence: qa/img/C1-brief-pdf-table.jpg (R1, R4 Source column), qa_api_checks B5d:
`R1 source email/'Email line 1' → user_answer/'Q10 answer'`
Fixed: Suchismita, `ef853d6`. **Re-test P8: PASS.** B5d `R1 source email/'Email line 1' → email/'Email line 1'`; brief PDF shows R1 and R4 as
"Requested in email · Email line 1 / 3" (qa/img/C1-brief-pdf-table.jpg). Side effect: BUG-12 (DECISIONS now repeats R4's text).

## BUG-04  [P2-minor]   Status: CLOSED
Owner: Suchismita (`ai/answers.py`, OPT_KEEP_VALUES → `new_value = current_value`), cc Narayan (`export/*` could skip new == current)
Steps: 1) Try with sample files 2) Q1 "Keep current values — R&D confirmed no change" 3) accept R7/R8 4) Finalize → Export
Expected: R7/R8 marked "no change" (not listed as changes for the agency); the R&D confirmation kept as a note.
Actual: the brief PDF, annotated legend and agency email list "Calories 166 → Calories 166" and "46kcal → 46kcal" as changes.
Evidence: qa_api_checks C4b: `rows sent to the agency as changes with new = current: ['R7', 'R8']`
Fixed: Suchismita, `ef853d6` (→ `[NO CHANGE] keep as is`). **Re-test P8: PASS.** C4b `… new = current: none`. The rows are no longer a
fake change, but they are still listed and counted as changes for the agency, now logged separately as BUG-11.

## BUG-05  [P2-minor]   Status: CLOSED
Owner: Rahul        Area: `main.py` job creation / `parsing/pdf_extract.py` (exception text passed to the user)
Steps: 1) Upload a file named broken.pdf whose content starts with `%PDF-1.7` but is not a valid PDF 2) Generate brief
Expected: "Could not read the artwork PDF. Please export it again." (no internals).
Actual: `Could not read the artwork PDF: Cannot open PDF: Failed to open file '/…/qa-data/jobs/<id>/artwork.pdf' as type pdf.`
It shows the server's folder layout. A text file named .pdf, an empty email and a .csv spec all give friendly messages (D6 pass).
Evidence: qa_api_checks D6b (P7 image: `git show 984ddf2:qa/img/BUG-05-broken-pdf.jpg`)
Fixed: Rahul, `ee5311c`. **Re-test P8: PASS.** D6b `broken '%PDF' file → 400 'Could not read the artwork PDF. Please export it again.'`;
qa:ui shows the same message, with no path (qa/img/BUG-05-broken-pdf.jpg). The same fix covers `/verify`.

## BUG-06  [P2-minor]   Status: CLOSED
Owner: Narayan        Area: `export/agency_email.py` `render_agency_email`
Steps: 1) Try with sample files 2) answer Q6 (carton) and Q2 (ingredient order), finish, Finalize 3) Export → agency email
Expected: a short "DECISIONS" block for the designer, e.g. "Carton/dieline: same carton", "Ingredient order: same position"
(or the typed new order).
Actual: the email lists only rows, open questions, do-not-change and warnings. Answers that are only notes appear only in
the attached PDF Q&A page / XLSX "Questions and answers" sheet. "New carton (dieline to follow)" would also be missing.
Evidence: qa_api_checks C4c: `carton answer 'Same carton' in agency email: False`
Fixed: Narayan, `f3af97f` (new DECISIONS block). **Re-test P8: PASS.** C4c `carton answer 'Same carton' in agency email: True`;
ingredient order "Same position" is listed too. Follow-up: BUG-12 (the block also repeats row values and spec-sheet questions).

## BUG-09  [P2-minor]   Status: CLOSED
Owner: Vivek        Area: `frontend/src/components/ArtworkViewer.jsx` (pin placement)
Steps: 1) Try with sample files 2) Review at the default "Fit page" zoom
Expected: every row's pin can be seen and clicked (E1 "no overlapping").
Actual: pin 6 (servings) is drawn exactly under pin 7 (Nutrition Facts), and pins 2/3 touch. Zooming in separates them, and
clicking row R6 still zooms to it. The annotated PDF is fine (pins 6 and 7 are separate there).
Evidence: P7 `git show 984ddf2:qa/img/A-review.jpg` (no pin 6 visible), `npm run qa:ui` E1: `9 pins, 2 overlapping pair(s) at fit zoom`
Fixed: Vivek, P8. Failing tests first (`ArtworkViewer.test.jsx` "pins never overlap (BUG-09)": `R2/R3, R6/R7` overlapping at
614×650, 600×500 and 1000×800). Fix: `utils/geometry.js` `spreadPins()` moves a pin that would touch an earlier one to the first
free spot around its anchor (left first). Once you zoom in far enough, every pin is back on its own box corner.
**Re-test P8: PASS.** vitest 8 new tests green; qa:ui E1 `9 pins, 0 overlapping pair(s) at fit zoom` (qa/img/A-review.jpg).

---

# Found in the P8 round (Dec 4 2026)

## BUG-10  [P2-minor]   Status: CLOSED
Owner: Vivek        Area: `frontend/src/components/BriefRowView.jsx` `TaggedValue`
Steps: 1) Try with sample files 2) answer Q1 "Keep current values — R&D confirmed no change" and Q5 "Keep the claim"
Expected: R7/R8/R9 show "NO CHANGE keep as is" as a settled decision (neutral tag).
Actual: unknown tags fell back to the amber `need-*` tone, so a decided "keep as is" looked like "waiting for input".
This came with the P8 backend's new `[NO CHANGE] keep as is` value (BUG-02/04 fix).
Fixed: Vivek, P8. Failing test first (`BriefTable.test.jsx` "[NO CHANGE] renders as a neutral tag…"), then a slate tone for `NO CHANGE`.
**Re-test P8: PASS.** vitest green; qa:ui "NO CHANGE tag (neutral) on R7, R8, R9" (qa/img/P8-no-change-rows.jpg).

## BUG-11  [P2-minor]   Status: OPEN
Owner: Narayan (`export/agency_email.py`, `export/brief_pdf.py`, `export/annotate.py`), cc Suchismita (row `reason`)
Steps: 1) Try with sample files 2) Q1 "Keep current values — R&D confirmed no change", answer the rest, accept, Finalize 3) Export
Expected: "keep as is" rows are not counted or listed as changes. They go in a short "Confirmed unchanged" list (or are left
out), without a red "change to make" pin.
Actual: the agency email subject says "(9 changes)" and lists `7. [R7] … Change to: "[NO CHANGE] keep as is"` with
the Why "Recipe change … changes nutrient values". The brief PDF has them under "Changes for the agency", and the annotated
legend draws them as red "change to make" pins (qa/img/C1-brief-pdf-table.jpg R7/R8, qa/img/C3-annotated-legend.jpg pins 7/8).
Evidence: qa_api_checks P8a `'keep as is' rows ['R7', 'R8']; listed under CHANGES …: ['R7', 'R8']`

## BUG-12  [P2-minor]   Status: OPEN
Owner: Narayan        Area: `export/agency_email.py` `_decisions`
Steps: 1) Try with sample files 2) answer every question with its first option, finalize 3) Export → agency email
Expected: DECISIONS lists only answers that are new information for the designer (carton, ingredient order, vegan claim).
Actual:
- It also lists "Exact text for the new line? -> Berry good mornings…", which is already R4 under CHANGES.
  Since the BUG-03 fix, a confirming answer keeps `source_ref = "Email line n"`, so `_decisions` no longer sees it was used.
- It lists "Spec sheet says 480g, email says 600 g -> 600 g", an internal spec-sheet decision. Spec warnings are already
  filtered out of the agency email.
- Wrapped lines lose their indent, and every item is followed by a blank line.
Evidence: qa_api_checks P8b `DECISIONS repeats row values ['R4']; lists spec-sheet questions: True`

## BUG-13  [P2-minor]   Status: OPEN
Owner: Rahul        Area: `verify/diff.py`
Steps: 1) brief with R7/R8 = "[NO CHANGE] keep as is", accepted, finalized 2) Verify → upload the unchanged sample artwork
Expected: "keep as is" rows are checked like do-not-change items: Applied/unchanged if the current text is still there,
flagged if it changed.
Actual: `cannot_verify` with the note "No final text value to check (placeholder, image or pending input)". So an
accidental edit to the Nutrition Facts would not be caught (qa/img/F1-verify.jpg, 4 "can't verify").
Evidence: qa_api_checks P8c `'keep as is' rows → {'R7': 'cannot_verify', 'R8': 'cannot_verify'}`

Also (found Dec 4, real-AI walk-through): a `[REMOVE]` row (Q5 "Remove the claim" → R9 'NO ADDED SUGAR') is "Can't verify"
too, even with the old artwork where the text is still there. Same cause: `verify/diff.py` `_checkable()` skips every value
starting with "[". Expected: `[REMOVE]` → applied if the old text is gone, not applied if it is still there.

## BUG-14  [P2-minor]   Status: OPEN
Owner: Rahul        Area: `main.py` `patch_row` / `finalize`
Steps (API only; the UI blocks both): 1) `PATCH /rows/R2 {"new_value": ""}` 2) `PATCH /rows/R6 {"status": "accepted"}` while R6
still needs input 3) answer the blocking questions, accept the rest, `POST /finalize`
Expected: 400/422 for a blank `new_value`, and 409 for accepting a row with no value. Finalize refuses rows that still need input.
Actual: both PATCHes return 200 and finalize returns 200. The agency email then tells the designer `[R2] … Change: Remove this text.`
(the ingredients line!) and R6 is finalized with no value. In the UI, the editor's Save is disabled for a blank value and
Accept is disabled on needs-input rows, so a normal user cannot do this. Other API clients or scripts can.
Evidence: qa_api_checks P8d `PATCH accept R6 (needs input, no value) → 200; PATCH R1 new_value='  ' → 200`

## BUG-15  [P2-minor]   Status: CLOSED
Owner: Vivek        Area: `frontend/src/components/RowEditor.jsx`
Steps: 1) Edit a row, add the note "QA edit", Save 2) Edit it again, clear the note, Save 3) Export
Expected: the note is gone (row and PDF/email "Note:" line).
Actual: the editor sent `user_note: undefined`, which JSON drops; the backend only changes the note when the field is present,
so the old note stayed.
Fixed: Vivek, P8. Failing test first (`RowEditor.test.jsx` "clearing an existing note sends an empty note…"); the editor now sends
`user_note: ""` when an existing note was cleared. **Re-test P8: PASS** (vitest; backend stores "" and the exports skip empty notes).

## BUG-16  [P2-minor]   Status: OPEN
Owner: Rahul (`main.py` upload checks), cc Narayan (`spec/reader.py` message)
Steps: 1) Upload the sample artwork + email + a file named spec.xlsx that is not a real .xlsx 2) Generate brief
Expected: 400 at upload, like the PDF check: "Could not read the spec sheet. Please export it again as .xlsx."
Actual: the upload is accepted. After analysis the red block says `parsing failed: ValueError: Could not read spec sheet spec.xlsx:
not a valid .xlsx file`. That is technical text, and "parsing failed" reads as if the artwork failed. The brief is built
without the spec checks.
Evidence: qa_api_checks P8e

## Not bugs (checked in P8)
- `MOCK_AI=1` only extracts the sample email and its variants. A free-form email ("change 480 g → 600 g") gave 0 rows.
  This is expected offline. Re-check custom emails with a real model.
- Suchismita's P8 note says `pypdf` is missing from `requirements.txt`. It is there (`backend/requirements.txt` line 16);
  her local venv was older.

# Found in the P8 run check (Dec 4 2026, "I can't run anything")

## BUG-17  [P0-blocker]   Status: CLOSED
Owner: Vivek        Area: `frontend/vite.config.js`
Steps: 1) have another app on port 5173 (on Vivek's machine: a Docker container serving "BhashaBridge" through nginx)
2) `cd frontend && npm run dev` (or `./run.sh`)
Expected: the UI starts.
Actual: `error when starting dev server: Error: Port 5173 is already in use`. Vite quits, because the config had
`strictPort: true`, so nothing runs. And `http://localhost:5173` opens the other app. The automated tests never saw this,
because smoke/qa:ui start Vite on their own ports (5195/5196).
Why P0: the demo cannot start at all on such a machine (TEST.md §5: "demo flow breaks").
Fixed: Vivek, P8. `strictPort: false`: Vite moves to 5174, 5175, … and prints the real URL. Regression test
`src/devServerPort.test.js`: it holds a port, then starts Vite with the project config and expects another port. It fails
with the old setting (`Error: Port … is already in use`) and passes with the fix. Documented in `frontend/README.md`.
**Re-test P8: PASS.** `npm run dev` → `Port 5173 is in use, trying another one… ➜ Local: http://localhost:5174/`.
`./run.sh` also starts both parts. Chrome on :5174: demo → 9 rows, 9 pins, answers correct, 0 console errors.

## BUG-18  [P2-minor]   Status: OPEN
Owner: Rahul (`run.sh`, `run.bat`), Ayush (root `README.md`)
Steps: same as BUG-17, after the fix, run `./run.sh`
Expected: the start message points to the address the UI really uses.
Actual: `run.sh` always prints `Frontend: http://localhost:5173`, and the README says to open 5173. Vite's own line
below it says `Local: http://localhost:5174/`. Opening 5173 shows the other app, which looks like "RevBrief is broken".
Suggested: print "Frontend: see the Vite 'Local:' line below (usually http://localhost:5173)", and add one line to the README.

## Not a bug: empty brief after `cp .env.example .env`
`.env.example` has `MOCK_AI=0` and no key. So a fresh `.env` gives "reading_email failed: … no API key for
LLM_PROVIDER=anthropic" and an empty brief. That is the designed no-key behaviour, and the Upload page shows the amber
"No AI key" notice. Fix on your machine: set `MOCK_AI=1` in `.env` (offline), or add a key, and restart the backend.

# Found in the P8 real-AI run (Dec 4 2026, Gemini)

First run of the project with a live model. Setup: `LLM_PROVIDER=gemini`, `GEMINI_MODEL=gemini-3.5-flash-lite`, `MOCK_AI=0`
(Vivek's `GEMINI_API_KEY`). Model choice: `gemini-2.5-flash` / `2.5-pro` answer 404 "no longer available to new users";
`gemini-3.5/3.6/3.7/3.8-flash` mostly answered 503 "high demand" (one answer took 35 s); `gemini-3.5-flash-lite` answered
in ~1 s and is the model Google's 404 message recommends. Before the fixes: eval 100 % recall, but the issues below; 5 of 18
calls in one session failed with 503. All fixes have a failing test first; the full suites were re-run after each one.

## BUG-19  [P2-minor]   Status: CLOSED
Owner: Vivek        Area: `frontend/src/components/WarningsBanner.jsx`, `utils/failures.js`, `pages/AnalyzingPage.jsx`
Actual: a 503 in "Finding hidden impacts" showed `inferring failed: LLMUnavailable: gemini call failed: 503 UNAVAILABLE.
{'error': {'code': 503, …}}` in red, and the only way out was a new upload.
Fixed: plain words ("Finding hidden impacts didn't run: the AI service (gemini) was busy (HTTP 503).") with the raw text
under "Technical details", and a **Run the analysis again** button (says how many decisions it clears; hidden for setup
errors such as no key, where a re-run can't help). `?again=1` re-runs that job; the flag is removed from the URL.
**Re-test: PASS.** vitest (failures.test.js + 4 page tests). Real backend: job with the 503 → button → 14 s → the missing
step ran (10 rows, NO ADDED SUGAR row added), red banner gone, 0 console errors.

## BUG-20  [P1-major]   Status: CLOSED
Owner: Suchismita   Area: `backend/app/ai/llm_client.py`
Actual: any provider exception became `LLMUnavailable` at once. One 503 in "reading_email" → empty brief (seen with
missing_info.txt and in `smoke --live`).
Fixed: 408/429/5xx and network errors are retried 3 times after 2 s, 5 s, 10 s (max 17 s per call); 400/401/404 fail at
once. Tests: `test_ai_llm_client.py` (4 new). **Re-test: PASS.** 3 uncached demo runs: run 1 hit 3 × 503, all retried,
brief complete in 52 s (< 90 s).

## BUG-21  [P1-major]   Status: CLOSED
Owner: Rahul        Area: `backend/app/pipeline.py` (`_same_target`)
Actual: the email extractor called the tagline change `marketing_copy`, the artwork labeller `tagline`; `merge_rows` only
merged rows of the same type, so the demo showed the tagline twice (eval: "Duplicate rows: R7"; 1 in 3 runs).
Fixed: rows of the same change whose boxes overlap are one row, whatever the type label. A test checks that rows of one
change in different places (weight + servings) and rows of other changes in the same box stay separate.
**Re-test: PASS.** eval (real AI, no cache) "Duplicate rows: 0", 3/3 runs one tagline row.

## BUG-22  [P2-minor]   Status: CLOSED
Owner: Suchismita   Area: `backend/app/ai/impact.py`
Actual: offline, a code rule adds the "NO ADDED SUGAR" claim row (date syrup is an added sugar). With a live model only
the LLM was asked; Flash-Lite returned `[]` in 4 of 4 demo runs → A7 row missing.
Fixed: the deterministic checks (`mocks.mock_impacts`: claims naming a removed ingredient, "no added sugar" + a syrup) now
run in both modes; the LLM adds to them. **Re-test: PASS.** 3/3 real runs have the row; eval bonus K14 + K15.

## BUG-23  [P2-minor]   Status: CLOSED
Owner: Suchismita   Area: `backend/app/ai/email_extractor.py` + prompt
Actual: "the oil is now sunflower oil only" → new value "Sunflower Oil Only" (would be printed in the ingredients list).
Fixed: code drops a leading "only/just" and a trailing "only" from ingredient values (never from copy); prompt rule added.
**Re-test: PASS.** All real runs: "Sunflower Oil".

## BUG-24  [P2-minor]   Status: CLOSED
Owner: Suchismita   Area: `backend/app/ai/email_extractor.py`
Actual: conflict.txt (480 → 500 g, then "the new 600 g pack") → 2 net_weight changes → 2 weight rows, 2 carton and 2
servings questions, and "The email gives different new weights: 480 g, 600 g" (480 g is the old weight).
Fixed: the prompt rule "two values for the same thing → extract the first" is now enforced in code for net weight,
servings and barcode; the conflict check still asks. **Re-test: PASS.** Real AI: 1 weight row (needs input, 50 %),
"The email gives different new weights: 500 g, 600 g. Which is correct?" (D2).

## BUG-25  [P2-minor]   Status: CLOSED
Owner: Suchismita   Area: `backend/app/ai/email_extractor.py`
Actual: missing_info.txt ("remove the line … as marketing is replacing it with a new line, which they will share later")
→ Gemini said `remove` → R4 "[REMOVE]", 95 %, no question: the designer would delete the line. QA check D3 failed.
Fixed: a "remove" whose email sentence says the text is being replaced is a replace; with no new copy → needs input
and the question "What is the exact new text replacing …?". The whole sentence counts (Gemini's quote sometimes stops
before "as marketing is replacing it"). **Re-test: PASS.** `qa_api_checks.py` on the real backend: D3 PASS.

## BUG-26  [P2-minor]   Status: CLOSED
Owner: Rahul        Area: `.env.example`
Actual: `GEMINI_MODEL=` was empty ("put the current Gemini Flash/Pro model name"); the obvious names (2.5) are closed to new keys.
Fixed: `GEMINI_MODEL=gemini-3.5-flash-lite` with a note. **Re-test: PASS** (parsed by python-dotenv; used for every run above).

## Real-AI results after the fixes (Dec 4)
- eval `--demo --min-recall 0.8`, no cache: recall **100 % (7/7)**, value accuracy 100 %, 0 false, 0 duplicate rows,
  5/5 requested changes, KQ1–KQ9 asked. `pytest -m llm`: **5 passed** (was 3/5).
- Upload → Review in Chrome: 32 s cold (52 s with 3 retries), **2.5 s** with the warm cache; same 11 rows on repeat runs.
- `qa_api_checks.py`: 33 PASS, only the 5 known open bugs fail (same as offline). `smoke --live` 70, `qa:ui` 17, 0 console errors.
- Uncached runs differ a little in the low-confidence AI rows (2 or 3 vegan-claim rows): expected from a live model.
  The disk cache makes the recorded demo repeat exactly (TEST.md §7).
