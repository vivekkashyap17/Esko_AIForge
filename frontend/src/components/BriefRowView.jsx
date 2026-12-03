// One brief row, drawn as two table lines (DESIGN.md §3, screen 3):
//   # | Element | Current value | New value | Location
//     | Reason ……………………… | Source badge + ref | Confidence | ✓ ✎ ✗
import { Check, Pencil, X } from 'lucide-react'
import Badge from './Badge'
import ConfidenceBar from './ConfidenceBar'
import RowEditor from './RowEditor'
import { needsInput, openQuestionForRow, splitValueTag } from '../utils/briefUtils'
import { COPY } from '../utils/labels'

export default function BriefRowView({
  row, selected, flashing, editing, busy, readOnly, questions,
  onSelect, onAccept, onReject, onReset, onStartEdit, onSaveEdit, onCancelEdit, onOpenQuestion, onShowEvidence,
}) {
  const rejected = row.status === 'rejected'
  const decidedOk = row.status === 'accepted' || row.status === 'edited'
  const missing = needsInput(row)
  const strike = rejected ? 'text-slate-400 line-through' : ''
  const q = openQuestionForRow(row, questions)
  const stop = (fn) => (e) => { e.stopPropagation(); fn() }

  return (
    <tbody
      data-row-id={row.id}
      data-status={row.status}
      aria-selected={selected}
      onClick={() => onSelect(row.id)}
      className={`cursor-pointer border-b border-slate-200 ${selected ? 'bg-emerald-50' : 'hover:bg-slate-50'} ${flashing ? 'animate-flash' : ''}`}
    >
      <tr>
        <td rowSpan={editing ? 3 : 2} className={`border-l-4 pl-2 pt-1.5 align-top font-mono text-xs text-slate-500 ${decidedOk ? 'border-l-brand' : 'border-l-transparent'}`}>
          {row.id}
        </td>
        <td className={`px-2 pt-1.5 align-top font-medium text-slate-800 ${strike}`}>{row.element}</td>
        <td className="px-2 pt-1.5 align-top">
          <span className={`break-words ${strike} ${row.current_value == null ? 'italic text-slate-400' : ''}`}>
            {row.current_value ?? '— (new element)'}
          </span>
          {row.verified_on_artwork === false && <div className="mt-1"><Badge type="not_found" /></div>}
        </td>
        <td className="px-2 pt-1.5 align-top">
          <NewValue row={row} missing={missing} rejected={rejected} strike={strike} question={q} readOnly={readOnly}
            onOpenQuestion={onOpenQuestion} onStartEdit={() => onStartEdit(row.id)} />
        </td>
        <td className={`px-2 pt-1.5 align-top text-slate-600 ${strike}`}>{row.location_text}</td>
      </tr>
      <tr>
        <td colSpan={4} className="px-2 pb-1.5 pt-0.5">
          <div className="flex items-start gap-3">
            <p className={`min-w-0 flex-1 text-xs text-slate-500 ${rejected ? 'line-through' : ''}`}>{row.reason}</p>
            <div className="w-40 shrink-0">
              <span className="flex flex-wrap items-center gap-1">
                <button
                  type="button"
                  onClick={(e) => { e.stopPropagation(); onShowEvidence(row.id, e.currentTarget) }}
                  className="group flex flex-wrap gap-1 rounded-full"
                  aria-label={`Show evidence for ${row.id}`}
                  data-testid="source-button"
                >
                  <Badge type={row.source_type} className="group-hover:ring-1 group-hover:ring-current" />
                  {row.status === 'edited' && <Badge type="edited" />}
                </button>
                {(row.question_ids ?? []).map((qid) => {
                  const answered = questions.find((x) => x.id === qid)?.answer
                  return (
                    <button key={qid} type="button" onClick={stop(() => onOpenQuestion(qid))}
                      className={`rounded px-1 text-[10px] font-medium leading-4 ${answered ? 'bg-ans-bg text-ans-fg' : 'bg-need-bg text-need-fg'}`}
                      title={answered ? `Answered: ${answered}` : 'Open question'}>
                      {qid}{answered ? ' ✓' : ''}
                    </button>
                  )
                })}
              </span>
              <button type="button" tabIndex={-1} onClick={(e) => { e.stopPropagation(); onShowEvidence(row.id, e.currentTarget) }}
                className="block text-left text-[11px] leading-4 text-slate-500 hover:text-slate-700 hover:underline">
                {displayRef(row)}
              </button>
            </div>
            <div className="w-20 shrink-0 pt-1"><ConfidenceBar value={row.confidence} /></div>
            <div className="flex w-[86px] shrink-0 justify-end gap-1">
              <ActionButton
                label={row.status === 'accepted' ? 'Undo accept' : 'Accept'}
                active={row.status === 'accepted'}
                tone="accept"
                disabled={readOnly || busy || (missing && row.status !== 'accepted')}
                title={missing && row.status !== 'accepted' ? 'Needs your input first: answer the question or edit the value' : undefined}
                onClick={stop(() => (row.status === 'accepted' ? onReset(row.id) : onAccept(row.id)))}
              ><Check size={15} strokeWidth={2.5} /></ActionButton>
              <ActionButton label="Edit" active={editing || row.status === 'edited'} tone="edit" disabled={readOnly || busy}
                onClick={stop(() => (editing ? onCancelEdit() : onStartEdit(row.id)))}><Pencil size={14} /></ActionButton>
              <ActionButton label={rejected ? 'Undo reject' : 'Reject'} active={rejected} tone="reject" disabled={readOnly || busy}
                onClick={stop(() => (rejected ? onReset(row.id) : onReject(row.id)))}><X size={15} strokeWidth={2.5} /></ActionButton>
            </div>
          </div>
        </td>
      </tr>
      {editing && (
        <tr>
          <td colSpan={4} className="px-2 pb-3">
            <div className="rounded-md border border-slate-200 bg-white p-3 shadow-sm">
              <RowEditor row={row} saving={busy} onSave={(patch) => onSaveEdit(row.id, patch)} onCancel={onCancelEdit} />
            </div>
          </td>
        </tr>
      )}
    </tbody>
  )
}

/** The "edited" badge already says it, so drop the backend's " · edited by user" suffix. */
export function displayRef(row) {
  return row.status === 'edited' ? row.source_ref.replace(/\s*·\s*edited by user$/i, '') : row.source_ref
}

// Needs-input cell: points to the open question; once its questions are answered and the value
// is still unknown (e.g. "Keep the claim"), it opens the editor instead of a dead-end link.
function NewValue({ row, missing, rejected, strike, question, readOnly, onOpenQuestion, onStartEdit }) {
  if (missing && !rejected) {
    const cls = 'block w-full rounded-md bg-need-bg px-2 py-1 text-left text-xs font-medium text-need-fg hover:ring-1 hover:ring-need-fg disabled:hover:ring-0'
    return (
      <div className="space-y-1">
        {row.new_value != null && <TaggedValue value={row.new_value} />}
        {question ? (
          <button type="button" data-testid="needs-input" className={cls}
            onClick={(e) => { e.stopPropagation(); onOpenQuestion(question.id) }}>
            {`${COPY.needsInput} → ${question.id}`}
          </button>
        ) : (
          <button type="button" data-testid="needs-input" className={cls} disabled={readOnly}
            onClick={(e) => { e.stopPropagation(); onStartEdit() }}>
            {COPY.needsInput}<span className="block font-normal">{row.question_ids?.length ? 'Question answered. ' : ''}Click to type the value, or reject the row.</span>
          </button>
        )}
      </div>
    )
  }
  return (
    <div>
      <span className={`break-words font-medium text-slate-900 ${strike}`}>{row.new_value == null ? '—' : <TaggedValue value={row.new_value} />}</span>
      {row.user_note && <p className="mt-0.5 text-xs italic text-slate-500">Note: {row.user_note}</p>}
    </div>
  )
}

// Amber (need-*) stays for markers that still wait for something (EMPTY PLACEHOLDER, TBD); a decided
// "keep as is" (P8 backend: "[NO CHANGE] keep as is") is neutral.
const TAG_TONES = { REMOVE: 'bg-bad-bg text-bad-fg', ADD: 'bg-brand/10 text-brand', 'NO CHANGE': 'bg-slate-100 text-slate-600' }

/** "[REMOVE]", "[EMPTY PLACEHOLDER] …", "[TBD – value pending]", "[NO CHANGE] keep as is" → small tag + the rest. */
export function TaggedValue({ value }) {
  const { tag, text } = splitValueTag(value)
  if (!tag) return value
  return (
    <>
      <span data-value-tag={tag} className={`mr-1 inline-block rounded px-1 py-px align-[1px] text-[10px] font-semibold uppercase tracking-wide ${TAG_TONES[tag] ?? 'bg-need-bg text-need-fg'}`}>{tag}</span>
      {text || (tag === 'REMOVE' ? <span className="font-normal italic text-slate-500">remove this text from the artwork</span> : null)}
    </>
  )
}

const TONES = {
  accept: 'bg-brand text-white border-brand',
  edit: 'bg-slate-700 text-white border-slate-700',
  reject: 'bg-bad-fg text-white border-bad-fg',
}

function ActionButton({ label, active, tone, disabled, title, onClick, children }) {
  return (
    <button
      type="button"
      aria-label={label}
      aria-pressed={active}
      title={title ?? label}
      disabled={disabled}
      onClick={onClick}
      className={`flex h-[26px] w-[26px] items-center justify-center rounded-md border transition-colors disabled:cursor-not-allowed disabled:opacity-35 ${
        active ? TONES[tone] : 'border-slate-300 bg-white text-slate-600 hover:border-slate-500 hover:text-slate-900'
      }`}
    >
      {children}
    </button>
  )
}
