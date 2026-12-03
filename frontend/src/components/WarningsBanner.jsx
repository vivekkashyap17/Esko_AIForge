// Banner for brief.warnings (DESIGN.md §3: yellow, e.g. "Not print-ready: barcode pending from GS1").
// A pipeline step that crashed adds "<step> failed: <Type>: <msg>" (ARCHITECTURE §8): those come
// first, in red, because the brief may be incomplete. They are shown in plain words (BUG-19; the raw
// error is under "Technical details"), with a button to run the analysis again when `onRerun` is given.
// The expanded list scrolls so the table stays usable.
import { useState } from 'react'
import { CircleAlert, RefreshCw, TriangleAlert } from 'lucide-react'
import { describeFailure } from '../utils/failures'

const FAILED = /^\w+ failed: /

/** Pure: split warnings into failed pipeline steps and normal (yellow) warnings. */
export function splitWarnings(warnings = []) {
  return { failed: warnings.filter((w) => FAILED.test(w)), normal: warnings.filter((w) => !FAILED.test(w)) }
}

export default function WarningsBanner({ warnings = [], max = 2, onRerun = null, decided = 0 }) {
  const [open, setOpen] = useState(false)
  const { failed, normal } = splitWarnings(warnings)
  const canRetry = failed.some((w) => describeFailure(w).retry) // no key / bad model name: a re-run can't help
  const shown = open ? normal : normal.slice(0, max)
  const hidden = normal.length - shown.length
  return (
    <>
      {failed.length > 0 && (
        <div role="alert" aria-label="Failed analysis steps" className="flex gap-2 rounded-card border border-bad-fg/30 bg-bad-bg px-3 py-2 text-[13px] text-bad-fg">
          <CircleAlert size={16} className="mt-0.5 shrink-0" aria-hidden />
          <div className="min-w-0 flex-1">
            <p className="font-medium">Part of the analysis failed, so this brief may be incomplete. Check the rows by hand.</p>
            <ul className="mt-0.5 max-h-16 space-y-0.5 overflow-y-auto break-words text-xs">
              {failed.map((w, i) => <li key={i}>{describeFailure(w).text}</li>)}
            </ul>
            <div className="mt-1 flex flex-wrap items-start gap-x-3 gap-y-1 text-xs">
              {onRerun && canRetry && (
                <button type="button" onClick={onRerun} className="inline-flex items-center gap-1 font-medium underline">
                  <RefreshCw size={12} aria-hidden />
                  {decided ? `Run the analysis again (clears your ${decided} decision${decided === 1 ? '' : 's'})` : 'Run the analysis again'}
                </button>
              )}
              <details className="min-w-0 flex-1">
                <summary className="cursor-pointer select-none text-bad-fg/80">Technical details</summary>
                <ul className="mt-0.5 max-h-16 space-y-0.5 overflow-y-auto break-all font-mono text-[11px]">
                  {failed.map((w, i) => <li key={i}>{w}</li>)}
                </ul>
              </details>
            </div>
          </div>
        </div>
      )}
      {normal.length > 0 && (
        <div role="status" aria-label="Warnings" className="flex gap-2 rounded-card border border-amber-200 bg-amber-50 px-3 py-2 text-[13px] text-amber-900">
          <TriangleAlert size={16} className="mt-0.5 shrink-0 text-amber-600" aria-hidden />
          <div className="min-w-0 flex-1">
            <ul className={`space-y-0.5 ${open ? 'max-h-[26vh] overflow-y-auto pr-1' : ''}`}>
              {shown.map((w, i) => <li key={i}>{w}</li>)}
            </ul>
            {normal.length > max && (
              <button type="button" onClick={() => setOpen(!open)} className="mt-0.5 text-xs font-medium text-amber-800 underline">
                {open ? 'Show less' : `+${hidden} more`}
              </button>
            )}
          </div>
        </div>
      )}
    </>
  )
}
