# FEATURES.md — What RevBrief AI does

Priority: **P0** = must have for submission (judges asked for it) · **P1** = makes us win · **P2** = stretch, only if time.
Owner names in brackets. Which phase builds each part: Rahul P0/P2/P5 · Ayush P1 · Suchismita P3 · Narayan P4 · Vivek P6a/P6b (see CLAUDE.md §3). How each feature is tested: TEST.md §4 and §6.

---

## 1. Required features (from the problem statement) — all P0

| # | Feature | Owner | Acceptance test |
|---|---|---|---|
| F1 | **Read email, extract every requested change** as atomic `ChangeRequest`s with a verbatim email quote | Suchismita | Sample email → 5 changes: weight, oil, honey→date syrup, tagline replace, barcode leave empty. Every `email_quote` is a substring of the email |
| F2 | **Read artwork, locate each affected element** (text + bbox + panel), ALL occurrences | Rahul (parsing) + Suchismita (labeling/locating) | "480" found on every panel where it appears; old tagline found with bbox |
| F3 | **Find unmentioned changes** that follow from the email (ripple effects) | Rahul (rules) + Suchismita (AI inference + vision) | See §3 list — `eval/run_eval.py` recall ≥ 80% |
| F4 | **Detect conflicts** between email, artwork and spec sheet → ask user | Suchismita | Conflict questions appear with options |
| F5 | **Ask follow-up questions** for missing info | Suchismita | Nutrition values, ingredient order, carton size asked; never guessed |
| F6 | **Brief table**: Element · Current value · New value · Location · Reason · Source | Vivek (UI) + Narayan (exports) | Table shows all 6 columns; same in PDF and XLSX |
| F7 | **Do-NOT-change list** shown separately | Suchismita (logic) + Vivek (UI) | Logo, product name, brand colours, address, unaffected claims listed |
| F8 | **Review: accept / edit / reject each row** before finalising | Vivek (UI) + Rahul (API) | Edited row shows "Edited by user"; finalize blocked until all decided + blocking questions answered |

---

## 2. Winning features (P1) — what makes us different

| # | Feature | Why judges care | Owner |
|---|---|---|---|
| W1 | **Annotated artwork** — numbered red pins/boxes on the real artwork for each row; click row ↔ highlight on artwork | Designers work visually; "where exactly" becomes obvious. Strongest demo moment | Vivek (live viewer) + Narayan (PDF export) |
| W2 | **Source badges**: `Requested in email` / `AI-inferred` / `From your answer` / `From spec sheet` | Trust + traceability (15 pts) | Vivek |
| W3 | **Confidence score + "not found on artwork" warning** (anti-hallucination guard) | Handling incorrect AI outputs (explicitly asked) | Suchismita |
| W4 | **Evidence popover** — click any row: shows email sentence, artwork crop, rule used | Evidence (15 pts) | Vivek (UI) + Rahul (crop endpoint optional) |
| W5 | **Deterministic maths** — g → oz → lb+oz, servings per container with FDA rounding, mirrors the existing artwork format | Correctness; LLMs are bad at maths | Rahul |
| W6 | **Text-fit check** — new tagline is X% longer than old; may not fit at same font size | Real designer pain | Rahul |
| W7 | **Spec sheet cross-check** — spec still says 480 g / honey → warning "update spec sheet too" | Shows we understand the real workflow | Narayan |
| W8 | **Vision imagery check** — finds honey pictures/icons that must change after honey → date syrup | "Think beyond find text"; multimodal AI | Suchismita |
| W9 | **Smart questions with options + "why we ask"** | UX + uncertainty handling | Suchismita (content) + Vivek (UI) |
| W10 | **Exports**: Brief PDF (with artwork thumbnail + pins), XLSX, annotated artwork PDF, copy-ready email to agency | Usable output the brand manager can send today | Narayan |
| W11 | **One-click demo** button (loads sample files) | Smooth 2-minute demo | Rahul (API) + Vivek (button) |
| W12 | **Step progress** during analysis ("Reading email… Locating 5 changes… Finding hidden impacts…") | UX, shows the AI pipeline | Rahul (status) + Vivek (UI) |
| W13 | **Print-readiness warnings** — "Do not send to print: barcode pending from GS1", "Nutrition values pending" | Real-world safety | Suchismita |
| W14 | **Audit trail** — each row records who/what decided (AI, user edit, answer Q3) and when | Traceability | Rahul (store) |

## 2b. Stretch (P2)

| # | Feature | Owner |
|---|---|---|
| S1 | **Verify revised artwork (closed loop)** — upload agency's new PDF → each accepted row: Applied / Not applied / Partially; and any do-not-change item that changed is flagged | Rahul (diff) + Suchismita (semantic check) + Vivek (page) |
| S2 | Regulatory hints (e.g. US net quantity must be in the bottom 30% of the front panel and in both metric and US units — 21 CFR 101.105) shown as info on rows | Suchismita |
| S3 | Dark/light toggle, keyboard shortcuts (A = accept, R = reject) | Vivek |

---

## 3. Hidden / ripple changes the system MUST catch (answer key basis)

> Ayush must confirm each against the actual artwork PDF and write `eval/answer_key.json`. The logic must be **generic** (not hardcoded to this product).

**From weight 480 g → 600 g (C1):**
1. Net weight on front panel — grams AND US units. 480 g ≈ 16.9 oz (1 LB 0.9 OZ) → 600 g ≈ **21.2 oz (1 LB 5.2 OZ)**. Mirror the current format exactly.
2. Any other place the weight appears (side/back panel, nutrition panel header, "per pack" text).
3. Nutrition Facts — **servings per container** (net ÷ serving size, FDA "About N" rounding).
4. Any "per container" column / values in Nutrition Facts (if present).
5. Question: will the carton size/dieline change for 25% more product? (affects all layout)
6. Barcode/UPC: new size = new GTIN (email confirms → leave empty placeholder).

**From oil → sunflower oil only (C2):**
7. Ingredients list — oil wording (e.g. "canola and/or sunflower oil" → "sunflower oil").
8. Any claim/copy mentioning the old oil.

**From honey → date syrup (C3):**
9. Ingredients list — "honey" → "date syrup" (and ask: does ingredient order by weight change?).
10. Any marketing copy / claims mentioning honey ("sweetened with honey", "honey-kissed" …).
11. Honey imagery (drip, dipper, bee icons) — vision check.
12. Nutrition Facts values (calories, total sugars, added sugars) likely change → ask user for new values from R&D.
13. Confirm-inference question: product may now be vegan (no honey) — add a vegan claim? (only if user says yes; also check for other animal ingredients first).
14. Allergen statement — check it's still correct (usually unchanged → goes to do-not-change with note "verified").

**From tagline (C4):**
15. Remove old line at every occurrence; new copy in same location.
16. Text-fit warning (new line length vs old).
17. Question: exact punctuation/casing of new copy (email gives none; old line ends with "!").

**From barcode (C5):**
18. Barcode → blank placeholder box labelled "UPC — pending from GS1"; keep quiet zone/size.
19. Print-readiness blocker warning.

**Spec sheet (if uploaded):**
20. Spec values that conflict with the email (still 480 g, honey, old oil) → warning "spec sheet needs update".

---

## 4. Standard question templates (deterministic, in `ai/conflicts.py`)

| Trigger | Question | Options | Blocking |
|---|---|---|---|
| Recipe ingredient changed | "Please provide the updated Nutrition Facts values for the new recipe (honey → date syrup, sunflower oil)." | "Upload/enter values", "Keep current values — R&D confirmed no change", "Leave as TBD placeholder" | Yes |
| Ingredient replaced | "Does the ingredient order change after replacing honey with date syrup?" | "Same position", "Enter new order" | Yes |
| Net weight changed | "Will the carton size/dieline change for 600 g?" | "Same carton", "New carton (dieline to follow)", "Not sure yet" | Yes |
| New copy without punctuation | "Exact text for the new line?" | `Berry good mornings start with a splash of crunch` / `…crunch!` / `…crunch.` | Yes |
| Removed animal ingredient | "Product may now qualify as vegan. Add a vegan claim?" | "No", "Yes – add claim", "Ask regulatory" | No |
| Barcode empty | "Confirm: send artwork to designer with empty barcode placeholder (not print-ready)?" | "Yes", "Wait for GS1" | No |
| Old value not found on artwork | "Email mentions <X> but we can't find it on the artwork. What should we do?" | "Ignore", "Add as new element", "Show me where" | Yes |
| Spec ≠ email | "Spec sheet says <A>, email says <B>. Which is correct?" | A / B | Yes |

---

## 5. Out of scope (say this in the write-up)

- Actually editing the artwork file (designer's job).
- Regulatory sign-off (that's Problem 2's domain; we only give hints).
- Multi-language packs, multiple SKUs at once.
