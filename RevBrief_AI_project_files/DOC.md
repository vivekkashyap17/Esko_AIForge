# DOC.md — Documents we must produce, team plan & timeline

---

## 1. Submission checklist (from the Esko AIForge page)

| # | Item required by Esko | Our file | Owner | Done |
|---|---|---|---|---|
| 1 | Short explanation of the problem and our approach | `submission/writeup.md` (+ pasted into HackerEarth form) | Ayush (Rahul + Suchismita review) | ☐ |
| 2 | Simple architecture / flow diagram | `submission/architecture.png` (from Mermaid in §4) | Ayush | ☐ |
| 3 | AI models & technologies used | section in `writeup.md` | Suchismita writes, Ayush formats | ☐ |
| 4 | Demo video **under 2 minutes** using the sample files | `submission/demo.mp4` (upload to Drive/YouTube unlisted) | Ayush records, Vivek drives UI (only after P7 QA passes) | ☐ |
| 5 | GitHub repository | this repo, public or shared with judges | Rahul | ☐ |
| + | README with setup steps | `README.md` | Ayush | ☐ |
| + | Eval result (answer-key recall) | `submission/eval_result.md` | Ayush | ☐ |

Campus round (if shortlisted): 15 min = **10 min demo + 5 min questions**. Prepare `submission/pitch_notes.md` (Ayush) and practise once.

---

## 2. Scoring rubric → what we show

| Criterion (points) | How we earn it | Show it in demo at |
|---|---|---|
| Problem understanding (15) | We catch changes the email didn't mention; we know designers need "where" + "what not to touch" | 0:20–0:50 |
| Innovation (15) | Annotated artwork pins, vision imagery check, closed-loop verify | 0:50–1:20 |
| Technical execution (20) | Works end-to-end on sample files, exports open correctly | whole video |
| Meaningful AI usage (15) | LLM for email understanding + impact inference + questions; vision for imagery; deterministic code for maths — AI where it helps, code where it must be exact | write-up + 0:30 |
| Trust / evidence / reliability (15) | Source badges, evidence popover, confidence, "not found on artwork" guard, never guessing numbers | 1:00–1:30 |
| User experience (10) | 3 screens, one-click demo, accept/edit/reject | whole video |
| Demo quality (10) | Tight script below | — |

---

## 3. `submission/writeup.md` template (Ayush fills)

```
# RevBrief AI — from change email to designer-ready revision brief

## Problem
Brand managers receive casual change emails. Updating packaging needs a precise brief:
what changes, where on the pack, why, and what must NOT change. Emails never mention
everything (e.g. a weight change also changes servings per container and the oz value).
Mistakes here cause reprints and recalls.

## Our approach
1. Parse artwork PDF into text blocks with exact positions (PyMuPDF) + page images.
2. LLM turns the email into atomic change requests, each tied to a verbatim email quote.
3. Each change is located on the artwork (fuzzy search first, LLM fallback).
4. Hidden impacts: deterministic rules (units, servings, text fit) + LLM impact reasoning
   + vision check for related imagery.
5. Anti-hallucination guard: every "current value" must exist on the artwork.
6. Conflicts & missing data become questions with options — the AI never invents numbers.
7. User accepts/edits/rejects each row; exports brief PDF/XLSX + annotated artwork.

## Handling uncertainty
- source badges, confidence, evidence for every row
- unknown values = "Needs your input", never guessed
- print-readiness warnings (barcode pending, nutrition TBD)

## AI models & tech
- LLM: <model actually used> (JSON mode, temperature 0, Pydantic validation + retry)
- Vision: <model> for imagery detection
- PyMuPDF, rapidfuzz, FastAPI, React + Tailwind, reportlab, openpyxl

## Results on sample
- Requested changes found: x/5 · Hidden changes found: y/z (eval/answer_key.json)
- Questions asked: n · False rows: k

## Limitations & next steps
- Verify loop for revised artwork, multi-SKU, regulatory rule packs (Problem 2 integration)
```

---

## 4. Architecture diagram (Mermaid → export PNG at mermaid.live)

```mermaid
flowchart LR
  A[Artwork PDF] --> P[PDF parser<br/>text + bbox + images]
  E[Change email] --> X[LLM: extract changes]
  S[Spec sheet XLSX] --> R[Spec reader]
  P --> L[AI element labeler]
  L --> LOC[Locate changes]
  X --> LOC
  LOC --> RR[Deterministic ripple rules<br/>units, servings, text-fit]
  LOC --> AI[LLM impact inference]
  P --> V[Vision: related imagery]
  RR & AI & V --> M[Merge rows]
  M --> G[Anti-hallucination guard]
  G --> Q[Conflicts & questions]
  R --> Q
  Q --> UI[Review UI<br/>accept / edit / reject]
  UI -->|answers| Q
  UI --> EX[Exports: brief PDF, XLSX,<br/>annotated artwork, agency email]
  EX --> VF[Verify revised artwork]
```

---

## 5. Demo script — **under 2 minutes** (`submission/demo_script.md`)

| Time | Screen | Say / do |
|---|---|---|
| 0:00–0:12 | Upload | "A brand manager got this email. The agency needs an exact brief. Let's try." Click **Try with sample files**. |
| 0:12–0:25 | Analyzing | Steps tick through. "We parse the artwork, read the email, find hidden impacts." |
| 0:25–0:55 | Review | "5 changes were requested — we found N." Hover pins. Point to **AI-inferred** rows: oz value, servings per container, honey imagery. |
| 0:55–1:15 | Evidence | Click a row → evidence popover: email sentence + artwork text. Show a red "not found" or low-confidence example. |
| 1:15–1:35 | Questions | Answer nutrition (TBD), carton size, tagline punctuation. Rows update. |
| 1:35–1:50 | Decide | Accept all high-confidence, edit one row, reject one. Finalize. |
| 1:50–1:58 | Export | Open annotated artwork PDF + brief PDF. "Ready to send to the agency." |

Rules: record at 1080p, browser zoom 90%, pre-warm the LLM cache (run demo once before recording), no typing delays, voice-over or captions.

---

## 6. Team roles & phases (full detail in `Team_Work_Plan.pdf`, rules in CLAUDE.md §3)

| Person | Role | Load | Phases |
|---|---|---|---|
| **Rahul** | Backend core lead: skeleton, PDF parsing, rules engine, pipeline, API, integration tests, submits | Heavy | P0, P2, P5, (P8 fixes) |
| **Suchismita** | AI lead: every LLM / vision feature, guard, questions, answers, do-not-change | Heavy | P3, (P8 fixes) |
| **Vivek** | Frontend + **final QA owner** | Medium | P6a, P6b, P7, P8 re-tests, drives demo |
| **Narayan** | Spec sheet reader + all exports | Light–medium | P4, (P8 fixes) |
| **Ayush** | Sample data, answer key, eval, test fixtures, docs, demo video | Light–medium | P1, P9 |

---

## 7. Phase timeline (deadline Dec 3, 11:59 PM IST — **submit by 10:00 PM**)

| Phase | Owner | Start gate | Time (IST) | Ends with |
|---|---|---|---|---|
| P0 Setup | Rahul | – | Dec 2 15:30–16:15 | skeleton + mock API, P0 gate green |
| P1 Data & eval | Ayush | P0 | Dec 2 16:15–18:30 | samples, answer key, eval, conftest |
| P6a UI on mocks (lane C) | Vivek | P0 (early start) | Dec 2 17:00–23:30 | all pages on mock data |
| P2 Parsing + rules | Rahul | P1 | Dec 2 18:30–22:30 | sample_artwork.json, rules tested |
| P3 AI | Suchismita | P2 | Dec 2 22:30 – Dec 3 04:30 | all ai/ functions tested |
| P4 Spec + exports (lane B) | Narayan | P2 | Dec 2 22:30 – Dec 3 02:00 | 4 exports tested |
| P5 Pipeline + integration | Rahul | P3, P4 | Dec 3 08:00–11:30 | full flow, eval ≥ 80% |
| P6b UI on real API | Vivek | P5 | Dec 3 11:30–14:00 | vitest + build green |
| P7 Full QA | Vivek | P6b | Dec 3 14:00–15:30 | QA_REPORT + BUGS |
| P8 Bug fixes | owners | P7 | Dec 3 15:30–18:00 | all P0/P1 bugs CLOSED, **feature freeze 18:00** |
| P9 Demo + submission | Ayush (+Vivek, Rahul) | P8 | Dec 3 18:00–21:30 | video, write-up, diagram, README |
| **Submit** | Rahul | P9 | **Dec 3 by 22:00** | HackerEarth submission done |

Handoff: at the end of each phase the owner pushes `progress/P<n>_<name>.md` and messages the next owner in the group chat ("P2 DONE, gate passed — Suchismita and Narayan can start").
Sync calls (15 min): **Dec 2 23:00**, **Dec 3 11:30**, **Dec 3 15:30** (bug triage).

---

## 8. Risks & fallbacks

| Risk | Fallback |
|---|---|
| LLM API key / quota issues | `MOCK_AI=1` + disk cache; at least one key with credit kept for demo |
| Panel detection unreliable | `panel=None`, location text uses page + position ("page 1, lower-left"); fine |
| Vision call slow/wrong | feature flag off; inferred text rows still cover honey claims |
| Integration late | UI demo with recorded real JSON from the pipeline (`/export/json`) |
| A phase runs late | Next owner starts on mocks (CLAUDE.md early-start rule); cut P2 stretch features first (vision, verify) |
| Bug found late | Only P0-blocker fixes after 18:00; everything else goes in "Known limitations" in the write-up |
| Someone blocked by another's code | always code against the mock / contract in ARCHITECTURE.md |
