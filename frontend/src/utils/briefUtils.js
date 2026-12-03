// Pure helpers over the Brief JSON (ARCHITECTURE.md §4). No React here.
import { HIGH_CONFIDENCE } from './labels'

/** A row needs input when the backend says so or the new value is unknown. */
export const needsInput = (row) => Boolean(row.needs_input) || row.new_value == null

export const isDecided = (row) => row.status !== 'pending'

export const FILTERS = [
  { key: 'all', label: 'All', test: () => true },
  { key: 'requested', label: 'Requested', test: (r) => r.source_type === 'email' },
  { key: 'inferred', label: 'AI-inferred', test: (r) => r.source_type === 'inferred' },
  { key: 'needs_input', label: 'Needs input', test: (r) => needsInput(r) && r.status !== 'rejected' },
  { key: 'rejected', label: 'Rejected', test: (r) => r.status === 'rejected' },
]

export function filterRows(rows, key = 'all') {
  const f = FILTERS.find((x) => x.key === key) ?? FILTERS[0]
  return rows.filter(f.test)
}

export function filterCounts(rows) {
  return Object.fromEntries(FILTERS.map((f) => [f.key, rows.filter(f.test).length]))
}

export function decisionProgress(rows) {
  return { decided: rows.filter(isDecided).length, total: rows.length }
}

export const openBlockingQuestions = (questions = []) => questions.filter((q) => q.blocking && !q.answer)
export const openOptionalQuestions = (questions = []) => questions.filter((q) => !q.blocking && !q.answer)

/** Mirrors the backend 409 rule for POST /finalize. */
export function finalizeState(brief) {
  const pendingRows = (brief?.rows ?? []).filter((r) => r.status === 'pending').map((r) => r.id)
  const openQuestions = openBlockingQuestions(brief?.questions).map((q) => q.id)
  return { ok: pendingRows.length === 0 && openQuestions.length === 0, pendingRows, openQuestions }
}

/** Rows that "Accept all high-confidence" may accept: pending, ≥ threshold, value known. */
export function highConfidencePending(rows, threshold = HIGH_CONFIDENCE) {
  return rows.filter((r) => r.status === 'pending' && r.confidence >= threshold && !needsInput(r))
}

/** Row ids whose content changed between two briefs (used to flash rows after answers). */
export function changedRowIds(prevRows = [], nextRows = []) {
  const before = new Map(prevRows.map((r) => [r.id, JSON.stringify(r)]))
  return nextRows.filter((r) => before.get(r.id) !== JSON.stringify(r)).map((r) => r.id)
}

/** Pin label: "R7" → "7"; falls back to the row's position. */
export function rowNumber(row, index) {
  const m = /^R(\d+)$/.exec(row?.id ?? '')
  return m ? m[1] : String(index + 1)
}

/** First question linked to a row that still has no answer (else the first linked one). */
export function questionForRow(row, questions = []) {
  const linked = (row.question_ids ?? []).map((id) => questions.find((q) => q.id === id)).filter(Boolean)
  return linked.find((q) => !q.answer) ?? linked[0] ?? null
}

export function briefSummary(brief) {
  const rows = brief?.rows ?? []
  const live = rows.filter((r) => r.status !== 'rejected')
  const by = (t) => live.filter((r) => r.source_type === t).length
  return {
    changes: live.length,
    requested: by('email'),
    inferred: by('inferred'),
    fromAnswers: by('user_answer'),
    fromSpec: by('spec'),
    rejected: rows.length - live.length,
    edited: rows.filter((r) => r.status === 'edited').length,
    needsInput: live.filter(needsInput).length,
    doNotChange: brief?.do_not_change?.length ?? 0,
    warnings: brief?.warnings?.length ?? 0,
    requestedChanges: brief?.changes?.length ?? 0,
    questions: brief?.questions?.length ?? 0,
  }
}

/** Options such as "Upload/enter values", "Enter new order", "Enter value" need a typed value. */
export const optionNeedsText = (option) => /\benter\b/i.test(option ?? '')

/**
 * The answer string sent to POST /answers for one question card.
 * The backend matches option text EXACTLY (P3: "send the option text back"), so never glue
 * option and text together: typed text is the answer, otherwise the chosen option.
 * An "enter …" option with nothing typed is incomplete → ''.
 */
export function answerFromDraft(draft) {
  const option = (draft?.option ?? '').trim()
  const text = (draft?.text ?? '').trim()
  if (text) return text
  return optionNeedsText(option) ? '' : option
}

/** Question ids whose card picked an "enter …" option but has no typed value yet. */
export function incompleteDrafts(questions = [], drafts = {}) {
  return questions
    .filter((q) => optionNeedsText(drafts[q.id]?.option) && !(drafts[q.id]?.text ?? '').trim())
    .map((q) => q.id)
}

/** First linked question that is still open (a needs-input row points the user there). */
export function openQuestionForRow(row, questions = []) {
  const q = questionForRow(row, questions)
  return q && !q.answer ? q : null
}

/** "[EMPTY PLACEHOLDER] barcode pending" → { tag: 'EMPTY PLACEHOLDER', text: 'barcode pending' }. */
export function splitValueTag(value) {
  const m = /^\[([^\]]{2,40})\]\s*(.*)$/s.exec(value ?? '')
  return m ? { tag: m[1], text: m[2] } : { tag: null, text: value ?? '' }
}
