// Small bars around the brief table on the Review screen.
import { CircleCheck, ListChecks, MessageCircleQuestion, TriangleAlert } from 'lucide-react'
import { FILTERS, filterCounts, finalizeState, highConfidencePending, openBlockingQuestions, openOptionalQuestions } from '../utils/briefUtils'
import { COPY, HIGH_CONFIDENCE } from '../utils/labels'

export function QuestionsBanner({ questions, onOpen }) {
  const blocking = openBlockingQuestions(questions).length
  const optional = openOptionalQuestions(questions).length
  if (!questions.length) return null
  if (blocking) {
    return (
      <div className="flex items-center gap-2 rounded-card border border-need-fg/30 bg-need-bg px-3 py-2 text-[13px] text-need-fg" data-testid="questions-banner">
        <TriangleAlert size={16} aria-hidden />
        <span className="font-semibold">{blocking} question{blocking > 1 ? 's' : ''} need{blocking > 1 ? '' : 's'} your answer</span>
        {optional > 0 && <span className="text-need-fg/80">(+{optional} optional)</span>}
        <button type="button" onClick={() => onOpen()} className="ml-auto rounded-md bg-need-fg px-3 py-1 text-xs font-semibold text-white hover:brightness-110">Answer</button>
      </div>
    )
  }
  return (
    <div className="flex items-center gap-2 rounded-card border border-ans-fg/20 bg-ans-bg px-3 py-1.5 text-[13px] text-ans-fg" data-testid="questions-banner">
      <CircleCheck size={16} aria-hidden />
      <span className="font-medium">All required questions answered</span>
      {optional > 0 && <span>· {optional} optional open</span>}
      <button type="button" onClick={() => onOpen()} className="ml-auto inline-flex items-center gap-1 text-xs font-semibold underline">
        <MessageCircleQuestion size={13} aria-hidden /> Review answers
      </button>
    </div>
  )
}

export function FilterBar({ rows, filter, onFilter, onAcceptHigh, busy, readOnly }) {
  const counts = filterCounts(rows)
  const eligible = highConfidencePending(rows).length
  return (
    <div className="flex flex-wrap items-center gap-2">
      <div role="tablist" aria-label="Filter rows" className="flex flex-wrap gap-1">
        {FILTERS.map((f) => (
          <button key={f.key} role="tab" type="button" aria-selected={filter === f.key} onClick={() => onFilter(f.key)} data-filter={f.key}
            className={`rounded-full px-2.5 py-1 text-xs font-medium transition-colors ${filter === f.key ? 'bg-slate-800 text-white' : 'bg-white text-slate-600 ring-1 ring-slate-200 hover:ring-slate-400'}`}>
            {f.label} <span className={`tabular-nums ${filter === f.key ? 'text-slate-300' : 'text-slate-400'}`}>{counts[f.key]}</span>
          </button>
        ))}
      </div>
      <button type="button" onClick={onAcceptHigh} disabled={readOnly || busy || eligible === 0}
        title={eligible ? `Accept ${eligible} pending row(s) with confidence ≥ ${HIGH_CONFIDENCE}` : 'No pending high-confidence rows'}
        className="ml-auto inline-flex items-center gap-1.5 rounded-md border border-brand/40 bg-white px-2.5 py-1 text-xs font-medium text-brand hover:bg-brand-light disabled:cursor-not-allowed disabled:border-slate-200 disabled:text-slate-400 disabled:hover:bg-white">
        <ListChecks size={14} aria-hidden /> Accept all high-confidence (≥ {HIGH_CONFIDENCE}){eligible ? ` · ${eligible}` : ''}
      </button>
    </div>
  )
}

export function FinalizeBar({ brief, onFinalize, busy, onGoExport }) {
  const { decided, total } = { decided: brief.rows.filter((r) => r.status !== 'pending').length, total: brief.rows.length }
  const state = finalizeState(brief)
  const pct = total ? Math.round((decided / total) * 100) : 100
  return (
    <div className="flex items-center gap-3 border-t border-slate-200 bg-white px-4 py-2">
      <div className="min-w-0 flex-1">
        <p className="text-[13px] text-slate-700" data-testid="decision-progress">
          Progress: <span className="font-semibold tabular-nums">{decided}/{total}</span> decided
          {state.openQuestions.length > 0 && <span className="text-need-fg"> · {state.openQuestions.length} required question{state.openQuestions.length > 1 ? 's' : ''} open</span>}
        </p>
        <div className="mt-1 h-1 w-full max-w-xs overflow-hidden rounded-full bg-slate-100">
          <div className="h-full rounded-full bg-brand transition-all" style={{ width: `${pct}%` }} />
        </div>
      </div>
      {brief.finalized ? (
        <>
          <span className="inline-flex items-center gap-1 text-[13px] font-medium text-brand"><CircleCheck size={16} aria-hidden /> Brief finalized</span>
          <button type="button" className="btn-primary" onClick={onGoExport}>Go to export →</button>
        </>
      ) : (
        <span className="group relative" tabIndex={state.ok ? -1 : 0} aria-describedby={state.ok ? undefined : 'finalize-tip'}>
          <button type="button" className="btn-primary" disabled={!state.ok || busy} onClick={onFinalize}>
            {busy ? 'Finalizing…' : 'Finalize brief'}
          </button>
          {!state.ok && (
            <span id="finalize-tip" role="tooltip"
              className="pointer-events-none absolute bottom-full right-0 mb-2 hidden w-64 rounded-md bg-slate-900 px-2 py-1.5 text-xs text-white shadow-lg group-hover:block group-focus:block">
              {COPY.finalizeDisabled}
            </span>
          )}
        </span>
      )}
    </div>
  )
}
