// Collapsible "Do NOT change" list (F7). Clicking an item shows it on the artwork.
import { useState } from 'react'
import { ChevronDown, ChevronRight, Lock } from 'lucide-react'

export default function DoNotChangeList({ items = [], onSelect = () => {}, selectedId, defaultOpen = false }) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <section className="rounded-card border border-slate-200 bg-white" aria-label="Do not change">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="flex w-full items-center gap-2 px-3 py-2 text-left text-[13px] font-semibold text-slate-700 hover:bg-slate-50"
      >
        {open ? <ChevronDown size={16} aria-hidden /> : <ChevronRight size={16} aria-hidden />}
        <Lock size={14} className="text-brand" aria-hidden />
        Do NOT change ({items.length} item{items.length === 1 ? '' : 's'})
      </button>
      {open && (
        <ul className="max-h-44 divide-y divide-slate-100 overflow-y-auto border-t border-slate-100">
          {items.length === 0 && <li className="px-3 py-2 text-[13px] text-slate-500">Nothing listed.</li>}
          {items.map((d) => (
            <li key={d.id}>
              <button
                type="button"
                onClick={() => onSelect(d.id)}
                data-dnc-id={d.id}
                aria-pressed={d.id === selectedId}
                className={`grid w-full grid-cols-[32px_1fr] gap-x-2 px-3 py-1.5 text-left text-[13px] ${d.id === selectedId ? 'bg-emerald-50' : 'hover:bg-slate-50'}`}
              >
                <span className="font-mono text-xs text-slate-400">{d.id}</span>
                <span className="min-w-0">
                  <span className="font-medium text-slate-800">{d.element}</span>
                  <span className="text-slate-400"> · {d.location_text}</span>
                  <span className="block truncate text-slate-600" title={d.current_value}>“{d.current_value}”</span>
                  <span className="block text-xs text-slate-400">{d.reason}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
