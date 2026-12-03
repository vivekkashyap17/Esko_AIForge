# RevBrief AI — bug list (P7 QA)

Owner of this file: **Vivek** (only Vivek edits it). Fixers: follow the TEST.md §5 fix loop, report in your own
`progress/P8_<name>.md` and tell Vivek. Vivek re-tests and sets the status to CLOSED.

Found on: Dec 3 2026, commit `08654ff`, backend with `MOCK_AI=1`, no LLM key. Every bug below was reproduced at
least twice, through the API (`qa/qa_api_checks.py`, check id in brackets) and/or in Chrome (`npm run qa:ui`).

**Re-test any bug:** start the backend, then `cd backend && python ../qa/qa_api_checks.py --out /tmp/qa-out`.
A fixed bug turns its check from `FAIL BUG-xx` to `PASS`.

| Bug | Severity | Owner | Summary | Check |
|---|---|---|---|---|
| BUG-01 | P0-blocker | Suchismita | Q10 answer "600 g" overwrites the servings row → "600 g servings per container" | B5a |
| BUG-08 | P1-major | Suchismita | An answer changes the value of an already-accepted row; the row stays "accepted" | B5e |
| BUG-07 | P1-major | Suchismita | Conflicting weights: R1 is pre-filled with "500g" at 95 % while the conflict question is open | D2b |
| BUG-02 | P1-major | Suchismita | Q5 "Keep the claim" leaves R9 needing input with no value | B5b |
| BUG-03 | P1-major | Suchismita | A confirming answer relabels email rows as "From your answer"; the email line is lost | B5d |
| BUG-04 | P2-minor | Suchismita (cc Narayan) | "Keep current values" creates no-op rows (Calories 166 → Calories 166) that go to the agency | C4b |
| BUG-05 | P2-minor | Rahul | A broken PDF upload shows the server's file path in the error message | D6b |
| BUG-06 | P2-minor | Narayan | The agency email leaves out answered decisions (carton size, ingredient order) | C4c |
| BUG-09 | P2-minor | Vivek | At fit zoom, pin 6 is hidden under pin 7 on the Nutrition Facts panel | qa:ui E1 |

Fix order: BUG-01 first. It is a P0 on the demo path, and BUG-08 makes it worse. Then the P1s, then the P2s
(P2s only before the 18:00 freeze).

---

## BUG-01  [P0-blocker]   Status: OPEN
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
Workaround for the recording until it is fixed: answer **Q10 before Q7** (checked: R6 then ends as "About 7 servings per container").

## BUG-08  [P1-major]   Status: OPEN
Owner: Suchismita        Area: `ai/answers.py` `_fill` (alternative: Rahul, `main.py` POST /answers)
Steps: 1) Try with sample files 2) Q7 "About 7" 3) Accept R6 4) answer Q7 again with "10" (API `POST /answers`), or answer Q10 (see BUG-01)
Expected: when an answer changes the value of a row the user already accepted, the row goes back to `pending`, so the user
approves the new value.
Actual: the value changes to "10 servings per container" and the status stays `accepted`. The user approved one value and a
different one is finalized. Together with BUG-01, the wrong servings value reaches the final brief without anyone seeing it.
Evidence: qa_api_checks B5e: `R6 accepted, then Q7='10' → '10 servings per container' status=accepted`

## BUG-07  [P1-major]   Status: OPEN
Owner: Suchismita        Area: `ai/conflicts.py` `_weight_qs` (conflict found but the linked row keeps a value) / `ai/email_rows.py`
Steps: 1) Upload samples/artwork_480g.pdf + samples/email_variants/conflict.txt 2) Generate brief
Expected: while Q7 "The email gives different new weights: 500 g, 600 g" is open, R1 has no value and "Needs your input"
(the question itself says "we will not pick one").
Actual: R1 shows **"500g" at 95 %** with Accept enabled, and "Accept all high-confidence (≥ 0.85)" accepts it. Finalize
stays blocked until Q7 is answered, and the answer then corrects R1, so it cannot reach the agency by itself. But the
screen shows one of the two conflicting values as a high-confidence fact (F4).
Evidence: qa/img/D2-conflict.jpg, qa_api_checks D2b: `while Q7 is open, R1 new='500g' conf=0.95 needs_input=False`

## BUG-02  [P1-major]   Status: OPEN
Owner: Suchismita        Area: `ai/answers.py` `_value_for` (handles OPT_REMOVE_CLAIM but not OPT_KEEP_CLAIM)
Steps: 1) Try with sample files 2) Answer → Q5 "Keep the claim" → Submit
Expected: R9 ("NO ADDED SUGAR") is resolved as "keep as is": closed as no change, or moved to Do-not-change with the answer as a note.
Actual: R9 keeps `needs_input = true` and `new_value = null`, so it can't be accepted. The user has to type the old text
again or reject the row. (Since P6b the UI opens the editor instead of a dead end.)
Evidence: qa_api_checks B5b: `Q5='Keep the claim' → R9 needs_input=True new=None`

## BUG-03  [P1-major]   Status: OPEN
Owner: Suchismita        Area: `ai/answers.py` `_fill` (always sets `source_type="user_answer"`, `source_ref="Qn answer"`)
Steps: 1) Try with sample files 2) Q10 "600 g" (the email value) 3) look at R1's badge, or the PDF/XLSX Source column
Expected: when an answer just confirms the value the email asked for, R1 keeps "Requested in email / Email line 1".
The answer is added as extra evidence.
Actual: R1 becomes "From your answer / Q10 answer". R4 does the same after Q8, whose answer is the email's own text. The email trace disappears
from the badge, the brief PDF and the XLSX "Source type" column (W2 source badges, W14 audit trail).
Evidence: qa/img/C1-brief-pdf-table.jpg (R1, R4 Source column), qa_api_checks B5d:
`R1 source email/'Email line 1' → user_answer/'Q10 answer'`

## BUG-04  [P2-minor]   Status: OPEN
Owner: Suchismita (`ai/answers.py`, OPT_KEEP_VALUES → `new_value = current_value`), cc Narayan (`export/*` could skip new == current)
Steps: 1) Try with sample files 2) Q1 "Keep current values — R&D confirmed no change" 3) accept R7/R8 4) Finalize → Export
Expected: R7/R8 marked "no change" (not listed as changes for the agency); the R&D confirmation kept as a note.
Actual: the brief PDF, annotated legend and agency email list "Calories 166 → Calories 166" and "46kcal → 46kcal" as changes.
Evidence: qa/img/C3-annotated-legend.jpg (R7, R8), qa_api_checks C4b: `rows sent to the agency as changes with new = current: ['R7', 'R8']`

## BUG-05  [P2-minor]   Status: OPEN
Owner: Rahul        Area: `main.py` job creation / `parsing/pdf_extract.py` (exception text passed to the user)
Steps: 1) Upload a file named broken.pdf whose content starts with `%PDF-1.7` but is not a valid PDF 2) Generate brief
Expected: "Could not read the artwork PDF. Please export it again." (no internals).
Actual: `Could not read the artwork PDF: Cannot open PDF: Failed to open file '/…/qa-data/jobs/<id>/artwork.pdf' as type pdf.`
It shows the server's folder layout. A text file named .pdf, an empty email and a .csv spec all give friendly messages (D6 pass).
Evidence: qa/img/BUG-05-broken-pdf.jpg, qa_api_checks D6b

## BUG-06  [P2-minor]   Status: OPEN
Owner: Narayan        Area: `export/agency_email.py` `render_agency_email`
Steps: 1) Try with sample files 2) answer Q6 (carton) and Q2 (ingredient order), finish, Finalize 3) Export → agency email
Expected: a short "DECISIONS" block for the designer, e.g. "Carton/dieline: same carton", "Ingredient order: same position"
(or the typed new order).
Actual: the email lists only rows, open questions, do-not-change and warnings. Answers that are only notes appear only in
the attached PDF Q&A page / XLSX "Questions and answers" sheet. "New carton (dieline to follow)" would also be missing.
Evidence: qa_api_checks C4c: `carton answer 'Same carton' in agency email: False`

## BUG-09  [P2-minor]   Status: OPEN
Owner: Vivek        Area: `frontend/src/components/ArtworkViewer.jsx` (pin placement)
Steps: 1) Try with sample files 2) Review at the default "Fit page" zoom
Expected: every row's pin can be seen and clicked (E1 "no overlapping").
Actual: pin 6 (servings) is drawn exactly under pin 7 (Nutrition Facts), and pins 2/3 touch. Zooming in separates them, and
clicking row R6 still zooms to it. The annotated PDF is fine (pins 6 and 7 are separate there).
Evidence: qa/img/A-review.jpg (no pin 6 visible), `npm run qa:ui` E1: `9 pins, 2 overlapping pair(s) at fit zoom`
