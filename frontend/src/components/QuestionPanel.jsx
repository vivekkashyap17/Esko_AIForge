// Questions drawer: one card per question with "Why we ask", option buttons and free text.
// Not a chat (DESIGN.md §1.4). Submit sends only new/changed answers → POST /answers.
// One answer per card: the exact option text, or the typed text (the backend matches options
// exactly). "Enter …" options need a typed value, which is what gets sent.
import { useEffect, useRef, useState } from 'react'
import { CircleCheck, MessageCircleQuestion, X } from 'lucide-react'
import { answerFromDraft, incompleteDrafts, openBlockingQuestions, optionNeedsText } from '../utils/briefUtils'
import { QUESTION_KIND_LABELS } from '../utils/labels'

export function initialDraft(q) {
  if (!q.answer) return { option: '', text: '' }
  if (q.options.includes(q.answer)) return { option: q.answer, text: '' }
  return { option: '', text: q.answer }
}

/** Pure: which answers changed versus what the brief already holds. */
export function pendingAnswers(questions, drafts) {
  return questions
    .map((q) => ({ question_id: q.id, answer: answerFromDraft(drafts[q.id]) }))
    .filter((a) => a.answer && a.answer !== (questions.find((q) => q.id === a.question_id).answer ?? ''))
}

/** Pure: next draft after picking an option (null = unpick) or typing text. */
export function nextDraft(draft, { option, text }) {
  if (option === null) return { option: '', text: draft.text } // unpick: typed text stays the answer
  if (option !== undefined) {
    // a plain option replaces typed text; an "enter …" option keeps it (the text is the value)
    return optionNeedsText(option) ? { option, text: draft.text } : { option, text: '' }
  }
  // typing replaces a plain option (one answer per card)
  return { option: text.trim() && !optionNeedsText(draft.option) ? '' : draft.option, text }
}

export default function QuestionPanel({ questions, onSubmit, onClose, focusId, readOnly = false }) {
  const [drafts, setDrafts] = useState(() => Object.fromEntries(questions.map((q) => [q.id, initialDraft(q)])))
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const listRef = useRef(null)
  const changed = pendingAnswers(questions, drafts)
  const incomplete = incompleteDrafts(questions, drafts)
  const open = openBlockingQuestions(questions).length

  useEffect(() => {
    const el = focusId && listRef.current?.querySelector(`[data-question-id="${focusId}"]`)
    el?.scrollIntoView?.({ block: 'start' })
  }, [focusId])
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onClose])

  const setDraft = (id, change) => setDrafts((d) => ({ ...d, [id]: nextDraft(d[id], change) }))
  const submit = async () => {
    setSaving(true)
    setError('')
    try {
      await onSubmit(changed)
    } catch (e) {
      setError(e.message)
      setSaving(false)
    }
  }

  return (
    <div className="fixed inset-0 z-40 flex justify-end" role="presentation">
      <button type="button" aria-label="Close questions" className="absolute inset-0 cursor-default bg-slate-900/25" onClick={onClose} />
      <aside role="dialog" aria-modal="true" aria-label="Questions" className="relative flex h-full w-[480px] max-w-full animate-slidein flex-col bg-white shadow-xl">
        <header className="flex items-center gap-2 border-b border-slate-200 px-4 py-3">
          <MessageCircleQuestion size={18} className="text-need-fg" aria-hidden />
          <h2 className="text-h2">Questions</h2>
          <span className="text-[13px] text-slate-500">{open ? `${open} need your answer` : 'All required questions answered'}</span>
          <button type="button" onClick={onClose} aria-label="Close" className="ml-auto rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"><X size={18} /></button>
        </header>
        <div ref={listRef} className="flex-1 space-y-3 overflow-y-auto bg-slate-50 p-4">
          {questions.length === 0 && <p className="text-slate-500">No questions for this brief.</p>}
          {questions.map((q) => (
            <QuestionCard key={q.id} q={q} draft={drafts[q.id]} focused={q.id === focusId} readOnly={readOnly} onChange={(p) => setDraft(q.id, p)} />
          ))}
        </div>
        <footer className="flex items-center gap-2 border-t border-slate-200 px-4 py-3">
          {error && <p role="alert" className="mr-auto text-xs text-bad-fg">{error}</p>}
          {!error && (incomplete.length ? (
            <span className="mr-auto text-xs font-medium text-need-fg">Type the value for {incomplete.join(', ')}</span>
          ) : (
            <span className="mr-auto text-xs text-slate-500">{changed.length ? `${changed.length} answer${changed.length > 1 ? 's' : ''} to send` : 'Pick an option or type an answer'}</span>
          ))}
          <button type="button" onClick={onClose} className="btn-secondary">Cancel</button>
          <button type="button" onClick={submit} disabled={!changed.length || incomplete.length > 0 || saving || readOnly} className="btn-primary">
            {saving ? 'Saving…' : 'Submit answers'}
          </button>
        </footer>
      </aside>
    </div>
  )
}

function QuestionCard({ q, draft, focused, readOnly, onChange }) {
  const inputRef = useRef(null)
  const wantsText = optionNeedsText(draft.option)
  const missingText = wantsText && !draft.text.trim()
  const pick = (o) => {
    const on = draft.option === o
    onChange({ option: on ? null : o })
    if (!on && optionNeedsText(o)) setTimeout(() => inputRef.current?.focus(), 0)
  }
  return (
    <section
      data-question-id={q.id}
      aria-label={`Question ${q.id}`}
      className={`rounded-card border bg-white p-3 shadow-sm ${focused ? 'border-need-fg ring-2 ring-need-bg' : 'border-slate-200'}`}
    >
      <div className="mb-1 flex flex-wrap items-center gap-1.5 text-[11px]">
        <span className="font-mono font-semibold text-slate-500">{q.id}</span>
        <span className="rounded bg-slate-100 px-1.5 py-0.5 text-slate-600">{QUESTION_KIND_LABELS[q.kind] ?? q.kind}</span>
        {q.blocking ? (
          <span className="rounded bg-need-bg px-1.5 py-0.5 font-medium text-need-fg">Blocking</span>
        ) : (
          <span className="rounded bg-slate-100 px-1.5 py-0.5 text-slate-500">Optional</span>
        )}
        {q.answer && <span className="ml-auto inline-flex items-center gap-1 font-medium text-ans-fg"><CircleCheck size={13} aria-hidden /> Answered</span>}
      </div>
      <p className="font-medium text-slate-900">{q.text}</p>
      <p className="mt-0.5 text-[13px] text-slate-500"><span className="font-medium">Why we ask:</span> {q.why}</p>
      {q.options.length > 0 && (
        <div role="radiogroup" aria-label={`Options for ${q.id}`} className="mt-2 flex flex-wrap gap-1.5">
          {q.options.map((o) => {
            const on = draft.option === o
            return (
              <button key={o} type="button" role="radio" aria-checked={on} disabled={readOnly}
                onClick={() => pick(o)}
                className={`rounded-md border px-2.5 py-1 text-left text-[13px] transition-colors ${on ? 'border-brand bg-brand text-white' : 'border-slate-300 bg-white text-slate-700 hover:border-brand'}`}>
                {o}
              </button>
            )
          })}
        </div>
      )}
      {(q.allow_free_text || wantsText) && (
        <input
          ref={inputRef}
          value={draft.text}
          disabled={readOnly}
          onChange={(e) => onChange({ text: e.target.value })}
          placeholder={wantsText ? `Type the value (${draft.option})…` : q.options.length ? '…or type your own answer' : 'Type your answer…'}
          aria-label={`Answer for ${q.id}`}
          aria-invalid={missingText}
          className={`mt-2 w-full rounded-md border px-2 py-1 text-[13px] focus:outline-none focus:ring-1 ${missingText ? 'border-need-fg focus:ring-need-fg' : 'border-slate-300 focus:border-brand focus:ring-brand'}`}
        />
      )}
      {q.related_row_ids.length > 0 && <p className="mt-1.5 text-[11px] text-slate-400">Affects {q.related_row_ids.join(', ')}</p>}
      {q.answer && <p className="mt-1 text-[11px] text-ans-fg">Saved answer: {q.answer}</p>}
    </section>
  )
}
