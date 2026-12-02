// Yellow banner for brief.warnings (e.g. "Not print-ready: barcode pending from GS1").
import { useState } from 'react'
import { TriangleAlert } from 'lucide-react'

export default function WarningsBanner({ warnings = [], max = 2 }) {
  const [open, setOpen] = useState(false)
  if (!warnings.length) return null
  const shown = open ? warnings : warnings.slice(0, max)
  const hidden = warnings.length - shown.length
  return (
    <div role="status" aria-label="Warnings" className="flex gap-2 rounded-card border border-amber-200 bg-amber-50 px-3 py-2 text-[13px] text-amber-900">
      <TriangleAlert size={16} className="mt-0.5 shrink-0 text-amber-600" aria-hidden />
      <div className="min-w-0 flex-1">
        <ul className="space-y-0.5">
          {shown.map((w, i) => <li key={i}>{w}</li>)}
        </ul>
        {(hidden > 0 || open) && warnings.length > max && (
          <button type="button" onClick={() => setOpen(!open)} className="mt-0.5 text-xs font-medium text-amber-800 underline">
            {open ? 'Show less' : `+${hidden} more`}
          </button>
        )}
      </div>
    </div>
  )
}
