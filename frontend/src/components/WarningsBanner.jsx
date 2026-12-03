// Banner for brief.warnings (DESIGN.md §3: yellow, e.g. "Not print-ready: barcode pending from GS1").
// A pipeline step that crashed adds "<step> failed: <Type>: <msg>" (ARCHITECTURE §8): those come
// first, in red, because the brief may be incomplete. The expanded list scrolls so the table stays usable.
import { useState } from 'react'
import { CircleAlert, TriangleAlert } from 'lucide-react'

const FAILED = /^\w+ failed: /

/** Pure: split warnings into failed pipeline steps and normal (yellow) warnings. */
export function splitWarnings(warnings = []) {
  return { failed: warnings.filter((w) => FAILED.test(w)), normal: warnings.filter((w) => !FAILED.test(w)) }
}

export default function WarningsBanner({ warnings = [], max = 2 }) {
  const [open, setOpen] = useState(false)
  const { failed, normal } = splitWarnings(warnings)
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
              {failed.map((w, i) => <li key={i}>{w}</li>)}
            </ul>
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
