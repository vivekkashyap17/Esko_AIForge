// Evidence for one row: email sentence (highlighted), artwork text, rule, spec cell, user answer.
// Positioned `fixed` next to its trigger so the table's scroll box never clips it.
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { Calculator, FileSearch, FileSpreadsheet, Image, Mail, UserRound, X } from 'lucide-react'
import { COPY, EVIDENCE_LABELS } from '../utils/labels'

const ICONS = { email: Mail, artwork: FileSearch, spec: FileSpreadsheet, user_answer: UserRound, rule: Calculator, vision: Image }
const WIDTH = 360

export function popoverPosition(rect, viewport, height, width = WIDTH, gap = 6) {
  const left = Math.min(Math.max(8, rect.left + rect.width / 2 - width / 2), viewport.w - width - 8)
  const below = rect.bottom + gap
  const top = below + height <= viewport.h - 8 ? below : Math.max(8, rect.top - gap - height)
  return { left, top }
}

export default function EvidencePopover({ evidence = [], row, anchorEl, onClose }) {
  const ref = useRef(null)
  const [pos, setPos] = useState({ left: -9999, top: -9999 })

  // Place next to the trigger; follow it when anything scrolls (close once it leaves the screen).
  useLayoutEffect(() => {
    if (!anchorEl) return undefined
    const place = () => {
      if (!ref.current) return
      const rect = anchorEl.getBoundingClientRect()
      if (rect.bottom < 0 || rect.top > window.innerHeight) return onClose()
      setPos(popoverPosition(rect, { w: window.innerWidth, h: window.innerHeight }, ref.current.offsetHeight))
    }
    place()
    window.addEventListener('scroll', place, true)
    return () => window.removeEventListener('scroll', place, true)
  }, [anchorEl, evidence.length, onClose])

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    const onDown = (e) => {
      if (ref.current?.contains(e.target) || anchorEl?.contains(e.target)) return
      onClose()
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onDown)
    window.addEventListener('resize', onClose)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onDown)
      window.removeEventListener('resize', onClose)
    }
  }, [onClose, anchorEl])

  return (
    <div
      ref={ref}
      role="dialog"
      aria-label={`Evidence for ${row?.id ?? 'row'}`}
      style={{ left: pos.left, top: pos.top, width: WIDTH }}
      className="fixed z-50 max-h-[60vh] animate-fadein overflow-auto rounded-card border border-slate-200 bg-white p-3 text-[13px] shadow-lg"
      onClick={(e) => e.stopPropagation()}
    >
      <div className="mb-2 flex items-start justify-between gap-2">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Evidence · {row?.id}</p>
          <p className="font-medium text-slate-800">{row?.element}</p>
        </div>
        <button type="button" onClick={onClose} aria-label="Close evidence" className="rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700">
          <X size={16} />
        </button>
      </div>
      {row && row.verified_on_artwork === false && (
        <p className="mb-2 rounded bg-bad-bg px-2 py-1 text-xs font-medium text-bad-fg">{COPY.notFound}</p>
      )}
      {evidence.length === 0 ? (
        <p className="text-slate-500">No evidence attached to this row.</p>
      ) : (
        <ul className="space-y-2">
          {evidence.map((ev, i) => <EvidenceItem key={i} ev={ev} />)}
        </ul>
      )}
      {row?.reason && <p className="mt-2 border-t border-slate-100 pt-2 text-xs text-slate-500">Reason: {row.reason}</p>}
    </div>
  )
}

function EvidenceItem({ ev }) {
  const Icon = ICONS[ev.kind] ?? FileSearch
  return (
    <li data-evidence={ev.kind} className="rounded-md border border-slate-100 bg-slate-50 p-2">
      <div className="mb-1 flex items-center gap-1.5 text-xs font-medium text-slate-600">
        <Icon size={13} aria-hidden /> {EVIDENCE_LABELS[ev.kind] ?? ev.kind}
        {ev.ref && <span className="ml-auto font-mono text-[11px] font-normal text-slate-400">{ev.ref}</span>}
      </div>
      {ev.kind === 'email' ? (
        <p className="text-slate-800">“<mark className="rounded bg-yellow-200 px-0.5">{ev.text}</mark>”</p>
      ) : (
        <p className={ev.kind === 'artwork' ? 'font-mono text-xs text-slate-800' : 'text-slate-800'}>{ev.text}</p>
      )}
    </li>
  )
}
