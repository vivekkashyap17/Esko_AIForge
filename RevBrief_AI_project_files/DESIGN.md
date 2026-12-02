# DESIGN.md — UI / UX design (owner: Vivek)

Goal: a brand manager with **zero training** can go from email → finished brief in under 3 minutes, and **trust** what the AI produced because the evidence is always one click away.

---

## 1. Design principles

1. **Artwork is the centre.** Every row is tied to a spot on the artwork. Click a row → the artwork zooms to it.
2. **Show where the AI is unsure.** Badges, confidence bars, yellow "needs your input" states. Never hide uncertainty.
3. **The user is in control.** Nothing is final until the user accepts it.
4. **No chatbot UI.** Questions appear as clear cards with option buttons, not a chat thread.
5. **Calm, professional look.** White background, one accent colour, lots of spacing.

---

## 2. Visual style

| Token | Value |
|---|---|
| Font | `Inter`, system-ui fallback. Body 14px, table 13px, headings 20/16px semibold |
| Accent (primary) | `#2E7D32` (green — fits Esko + "go") |
| Requested (email) badge | blue `#1565C0` on `#E3F2FD` |
| AI-inferred badge | purple `#6A1B9A` on `#F3E5F5` |
| From your answer badge | teal `#00695C` on `#E0F2F1` |
| From spec badge | grey `#455A64` on `#ECEFF1` |
| Needs input | amber `#B26A00` on `#FFF4E5` |
| Not found on artwork / conflict | red `#C62828` on `#FDECEA` |
| Accepted row | left border 4px green |
| Rejected row | text grey + strikethrough |
| Radius / shadow | 8px, `shadow-sm` |

Tailwind only. Icons: inline SVG or `lucide-react` (Vivek decides; only npm owner).

---

## 3. Screens

### Screen 1 — Upload (`UploadPage.jsx`)
```
┌──────────────────────────────────────────────────────────────┐
│  RevBrief AI   — turn a change email into a designer brief    │
├──────────────────────────────────────────────────────────────┤
│  [ Drop current artwork PDF ]   [ Drop spec sheet XLSX (opt) ]│
│                                                              │
│  Change request email                                        │
│  ┌──────────────────────────────────────────────────────┐    │
│  │ paste email here…                                    │    │
│  └──────────────────────────────────────────────────────┘    │
│                                                              │
│  [ Generate brief ]          or   [ ▶ Try with sample files ] │
└──────────────────────────────────────────────────────────────┘
```
- "Try with sample files" calls `POST /api/demo` then goes to Screen 2.
- Validate: PDF required, email ≥ 20 chars.

### Screen 2 — Analyzing (`AnalyzingPage.jsx`)
- Vertical step list driven by `GET /status` (poll 1 s):
  1. Reading artwork (text, positions, panels)
  2. Understanding the email
  3. Locating changes on artwork
  4. Finding hidden impacts (rules + AI + image check)
  5. Checking for conflicts & missing info
  6. Building brief
- Each step: spinner → green tick. Show small live facts when available ("Found 5 requested changes").

### Screen 3 — Review (`ReviewPage.jsx`) ← main screen
```
┌───────────────────────────────┬──────────────────────────────────────────┐
│  ARTWORK VIEWER (left 45%)    │  ⚠ 4 questions need your answer  [Answer]│
│  page tabs, zoom +/-          │  ────────────────────────────────────────│
│  numbered pins R1..Rn on      │  Filter: All | Requested | AI-inferred | │
│  the artwork image;           │          Needs input | Rejected          │
│  hover pin → tooltip;         │  ┌────────────────────────────────────┐  │
│  click pin → select row       │  │ # │Element│Current│New│Location│    │  │
│                               │  │   │Reason │Source badge │conf│ ✓ ✎ ✗│  │
│  toggle: [show do-not-change] │  └────────────────────────────────────┘  │
│                               │  ▸ Do NOT change (8 items)  (collapsible)│
│                               │  ────────────────────────────────────────│
│                               │  Progress: 9/14 decided  [Finalize brief]│
└───────────────────────────────┴──────────────────────────────────────────┘
```
Row details:
- Columns: `#` · `Element` · `Current value` · `New value` · `Location` · `Reason` · `Source` (badge + ref) · `Confidence` (small bar) · actions **✓ Accept / ✎ Edit / ✗ Reject**.
- `new_value == null` → amber cell "Needs your input → Q2" (click opens that question).
- `verified_on_artwork == false` → red chip "Not found on artwork — check".
- Click row → artwork scrolls/zooms to bbox, pin pulses.
- Click "Source" → **Evidence popover**: email sentence (highlighted), artwork text, rule name, user answer.
- Edit → inline text box for `New value` + optional note → status `edited`, badge adds "edited".
- Bulk: "Accept all high-confidence (≥ 0.85)" button.

Questions panel (drawer from the right or modal):
- One card per question: title, **"Why we ask"** in grey, option buttons, free-text field, "blocking" tag.
- Submit → `POST /answers` → table refreshes; changed rows flash briefly.

Warnings banner (yellow) at top for `brief.warnings` (e.g. "Not print-ready: barcode pending from GS1").

Finalize button disabled with tooltip until: no pending rows, no unanswered blocking questions.

### Screen 4 — Export (`ExportPage.jsx`)
- Summary: N changes (x requested, y inferred, z from answers), N do-not-change, open warnings.
- Download cards: **Brief PDF**, **Brief Excel**, **Annotated artwork PDF**, **JSON**.
- "Email to agency" text box (from `/export/email`) with **Copy** button.
- Button: "Agency sent revised artwork? → Verify" (stretch).

### Screen 5 — Verify (`VerifyPage.jsx`, stretch)
- Upload revised PDF → table: Row · Expected new value · Status (Applied ✓ / Not applied ✗ / Partial ◐ / Can't verify ?) · Found text.
- Section "Unexpected changes" (do-not-change items that changed) in red.

---

## 4. Components

| Component | Props | Notes |
|---|---|---|
| `ArtworkViewer` | `pages, rows, doNotChange, selectedRowId, onSelectRow, showDnc` | `<img>` + absolutely positioned SVG overlay. Scale = `image_width / page.width`. Pins = circle with row number |
| `BriefTable` | `rows, onAccept, onEdit, onReject, onSelect, filter` | |
| `RowEditor` | `row, onSave, onCancel` | inline |
| `QuestionPanel` | `questions, onSubmit` | |
| `DoNotChangeList` | `items, onSelect` | collapsible |
| `Badge` | `type` (email/inferred/user_answer/spec/needs_input/not_found/edited) | colours from §2 |
| `ConfidenceBar` | `value` | 0–1, red < 0.5, amber < 0.8, green ≥ 0.8 |
| `EvidencePopover` | `evidence[]` | |
| `StepProgress` | `status` | |

State: React `useState` + one `BriefContext`. No Redux.

---

## 5. Copy / wording (use exactly)

- Source badges: "Requested in email", "AI-inferred", "From your answer", "From spec sheet".
- Needs input cell: "Needs your input".
- Not found chip: "Not found on artwork — please check".
- Empty state: "No changes found. Check the email text."
- Finalize disabled tooltip: "Answer all required questions and accept or reject every row first."

---

## 6. Demo-friendly details

- Default zoom so whole front panel is visible.
- Pins numbered in reading order of the brief.
- After answering questions, briefly highlight updated rows (1 s yellow flash).
- Everything fits on a 1366×768 laptop screen (judges' projector).
