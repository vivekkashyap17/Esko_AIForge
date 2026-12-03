import brief from '../mocks/brief.json'
import {
  answerFromDraft, changedRowIds, filterCounts, filterRows, finalizeState, highConfidencePending, incompleteDrafts,
  needsInput, openQuestionForRow, optionNeedsText, questionForRow, rowNumber, briefSummary, splitValueTag,
} from './briefUtils'
import { validateUpload } from '../pages/UploadPage'
import { pendingAnswers } from '../components/QuestionPanel'
import { activeStepIndex, UI_STEPS } from '../components/StepProgress'
import { popoverPosition } from '../components/EvidencePopover'
import { detailMessage, toApiError, SERVER_DOWN } from './errors'

const clone = () => JSON.parse(JSON.stringify(brief))

describe('filters', () => {
  it('counts match the mock brief', () => {
    const c = filterCounts(brief.rows)
    expect(c.all).toBe(12)
    expect(c.requested).toBe(brief.rows.filter((r) => r.source_type === 'email').length)
    expect(c.inferred).toBe(brief.rows.filter((r) => r.source_type === 'inferred').length)
    expect(c.needs_input).toBe(brief.rows.filter((r) => r.needs_input || r.new_value == null).length)
    expect(c.rejected).toBe(0)
  })

  it('rejected rows leave "needs input" and enter "rejected"', () => {
    const rows = clone().rows
    rows.find((r) => r.id === 'R12').status = 'rejected'
    expect(filterRows(rows, 'needs_input').map((r) => r.id)).not.toContain('R12')
    expect(filterRows(rows, 'rejected').map((r) => r.id)).toEqual(['R12'])
  })

  it('unknown filter key → all rows', () => {
    expect(filterRows(brief.rows, 'nope')).toHaveLength(12)
  })

  it('needsInput: flag or null value', () => {
    expect(needsInput({ needs_input: false, new_value: null })).toBe(true)
    expect(needsInput({ needs_input: true, new_value: 'x' })).toBe(true)
    expect(needsInput({ needs_input: false, new_value: '' })).toBe(false)
  })
})

describe('finalize + bulk accept', () => {
  it('blocked while rows are pending or blocking questions open', () => {
    const s = finalizeState(brief)
    expect(s.ok).toBe(false)
    expect(s.pendingRows).toContain('R2')
    expect(s.openQuestions).toEqual(['Q1', 'Q2', 'Q3', 'Q4']) // Q5 is non-blocking
  })

  it('ok once every row is decided and blocking questions answered', () => {
    const b = clone()
    b.rows.forEach((r) => (r.status = 'accepted'))
    b.questions.forEach((q) => q.blocking && (q.answer = 'x'))
    expect(finalizeState(b).ok).toBe(true)
  })

  it('high-confidence: pending, ≥ 0.85, value known', () => {
    const ids = highConfidencePending(brief.rows).map((r) => r.id)
    expect(ids).toEqual(['R2', 'R3', 'R5', 'R6', 'R10']) // R1/R11 already accepted, R4/R7 need input, R8/R9/R12 < 0.85
    expect(highConfidencePending(brief.rows).every((r) => r.confidence >= 0.85)).toBe(true)
  })
})

describe('small helpers', () => {
  it('changedRowIds finds rows that differ', () => {
    const next = clone().rows
    next[3].new_value = 'TBD'
    expect(changedRowIds(brief.rows, next)).toEqual(['R4'])
    expect(changedRowIds([], next)).toHaveLength(12)
  })

  it('rowNumber uses the id digits, else position', () => {
    expect(rowNumber({ id: 'R12' }, 0)).toBe('12')
    expect(rowNumber({ id: 'X' }, 4)).toBe('5')
  })

  it('questionForRow prefers an unanswered question', () => {
    const qs = [{ id: 'Q1', answer: 'yes' }, { id: 'Q2', answer: null }]
    expect(questionForRow({ question_ids: ['Q1', 'Q2'] }, qs).id).toBe('Q2')
    expect(questionForRow({ question_ids: ['Q1'] }, qs).id).toBe('Q1')
    expect(questionForRow({ question_ids: [] }, qs)).toBeNull()
  })

  it('answerFromDraft never glues option + text (the backend matches option text exactly)', () => {
    expect(answerFromDraft({ option: 'Keep current values — R&D confirmed no change', text: '' })).toBe('Keep current values — R&D confirmed no change')
    expect(answerFromDraft({ option: 'Enter new order', text: ' oats, date syrup ' })).toBe('oats, date syrup')
    expect(answerFromDraft({ option: 'Enter value', text: '' })).toBe('') // incomplete, not sent
    expect(answerFromDraft({ option: '', text: 'free' })).toBe('free')
    expect(answerFromDraft(undefined)).toBe('')
  })

  it('optionNeedsText spots the "enter a value" options of the real pipeline', () => {
    for (const o of ['Upload/enter values', 'Enter new order', 'Enter value']) expect(optionNeedsText(o)).toBe(true)
    for (const o of ['Same position', 'Keep the claim', 'About 7', '600 g', 'Leave as TBD placeholder']) expect(optionNeedsText(o)).toBe(false)
  })

  it('incompleteDrafts lists "enter …" picks with no typed value', () => {
    const qs = [{ id: 'Q1' }, { id: 'Q2' }, { id: 'Q3' }]
    const drafts = { Q1: { option: 'Upload/enter values', text: '' }, Q2: { option: 'Enter new order', text: 'oats' }, Q3: { option: 'Yes', text: '' } }
    expect(incompleteDrafts(qs, drafts)).toEqual(['Q1'])
  })

  it('openQuestionForRow is null once every linked question is answered', () => {
    const qs = [{ id: 'Q1', answer: 'Keep the claim' }, { id: 'Q2', answer: null }]
    expect(openQuestionForRow({ question_ids: ['Q1', 'Q2'] }, qs).id).toBe('Q2')
    expect(openQuestionForRow({ question_ids: ['Q1'] }, qs)).toBeNull()
  })

  it('splitValueTag splits the backend markers off the value', () => {
    expect(splitValueTag('[REMOVE]')).toEqual({ tag: 'REMOVE', text: '' })
    expect(splitValueTag('[EMPTY PLACEHOLDER] barcode pending – keep size and quiet zone'))
      .toEqual({ tag: 'EMPTY PLACEHOLDER', text: 'barcode pending – keep size and quiet zone' })
    expect(splitValueTag('[TBD – value pending]')).toEqual({ tag: 'TBD – value pending', text: '' })
    expect(splitValueTag('600g')).toEqual({ tag: null, text: '600g' })
    expect(splitValueTag(null)).toEqual({ tag: null, text: '' })
  })

  it('pendingAnswers sends only new or changed answers', () => {
    const qs = [{ id: 'Q1', answer: 'A', options: [] }, { id: 'Q2', answer: null, options: [] }, { id: 'Q3', answer: null, options: [] }]
    const drafts = { Q1: { option: 'A', text: '' }, Q2: { option: 'B', text: '' }, Q3: { option: '', text: '' } }
    expect(pendingAnswers(qs, drafts)).toEqual([{ question_id: 'Q2', answer: 'B' }])
  })

  it('briefSummary counts live rows by source', () => {
    const s = briefSummary(brief)
    expect(s.changes).toBe(12)
    expect(s.requested + s.inferred + s.fromAnswers + s.fromSpec).toBe(12)
    expect(s.requestedChanges).toBe(5)
    expect(briefSummary(null).changes).toBe(0)
  })

  it('step index maps backend steps to the 6 UI steps', () => {
    expect(activeStepIndex('parsing')).toBe(0)
    expect(activeStepIndex('inferring')).toBe(3)
    expect(activeStepIndex('questions')).toBe(4)
    expect(activeStepIndex('done')).toBe(UI_STEPS.length)
    expect(activeStepIndex('weird')).toBe(0)
  })

  it('popover flips above the trigger near the bottom edge', () => {
    const vp = { w: 1366, h: 768 }
    expect(popoverPosition({ left: 100, width: 50, top: 100, bottom: 120 }, vp, 200).top).toBe(126)
    expect(popoverPosition({ left: 100, width: 50, top: 700, bottom: 720 }, vp, 200).top).toBe(494)
    expect(popoverPosition({ left: 1350, width: 10, top: 0, bottom: 10 }, vp, 10).left).toBe(1366 - 360 - 8)
  })
})

describe('upload validation', () => {
  const pdf = { name: 'art.pdf', type: 'application/pdf' }
  const email = 'Please move the pack from 480 g to 600 g.'
  it('valid input → no errors', () => expect(validateUpload({ artwork: pdf, email })).toEqual({}))
  it('PDF required', () => expect(validateUpload({ email }).artwork).toMatch(/artwork PDF/))
  it('non-PDF rejected', () => expect(validateUpload({ artwork: { name: 'a.png', type: 'image/png' }, email }).artwork).toMatch(/must be a PDF/))
  it('email ≥ 20 chars', () => {
    expect(validateUpload({ artwork: pdf, email: '' }).email).toMatch(/paste/)
    expect(validateUpload({ artwork: pdf, email: 'short text here' }).email).toMatch(/too short/)
  })
  it('spec must be .xlsx', () => expect(validateUpload({ artwork: pdf, email, spec: { name: 'spec.csv' } }).spec).toMatch(/xlsx/))
})

describe('API errors', () => {
  it('reads FastAPI detail shapes', () => {
    expect(detailMessage('Job x not found')).toBe('Job x not found')
    expect(detailMessage({ message: 'Decide every row', pending_rows: ['R1'] })).toBe('Decide every row')
    expect(detailMessage([{ msg: 'field required' }])).toBe('field required')
    expect(detailMessage(null)).toBe('')
  })

  it('no response → clear "server down" message; HTTP error keeps status + detail', () => {
    expect(toApiError({ message: 'Network Error' })).toMatchObject({ status: 0, message: SERVER_DOWN })
    expect(toApiError({ response: { status: 502, data: '' } })).toMatchObject({ status: 0, message: SERVER_DOWN })
    const e = toApiError({ response: { status: 409, data: { detail: { message: 'Finalize blocked' } } } })
    expect(e).toMatchObject({ status: 409, message: 'Finalize blocked' })
  })
})
