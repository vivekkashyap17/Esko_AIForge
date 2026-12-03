// The revision brief table with accept / edit / reject per row (DESIGN.md §3–4).
import { useCallback, useEffect, useRef, useState } from 'react'
import { Inbox } from 'lucide-react'
import BriefRowView from './BriefRowView'
import EvidencePopover from './EvidencePopover'
import { filterRows } from '../utils/briefUtils'
import { COPY } from '../utils/labels'

/**
 * Callbacks may return promises; the table disables the row's buttons while one runs.
 * onAccept(rowId) · onReject(rowId) · onEdit(rowId, {new_value, user_note}) · onReset(rowId) → status "pending"
 */
export default function BriefTable({
  rows, filter = 'all', selectedRowId, onSelect = () => {}, onAccept, onEdit, onReject, onReset = () => {},
  questions = [], onOpenQuestion = () => {}, flashIds = [], readOnly = false, emptyText = COPY.empty,
}) {
  const [editingId, setEditingId] = useState(null)
  const [busyId, setBusyId] = useState(null)
  const [evidence, setEvidence] = useState(null) // { rowId, anchor }
  const ref = useRef(null)
  const visible = filterRows(rows, filter)
  const closeEvidence = useCallback(() => setEvidence(null), [])

  useEffect(() => {
    if (!selectedRowId) return
    const el = ref.current?.querySelector(`[data-row-id="${selectedRowId}"]`)
    el?.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' })
  }, [selectedRowId])

  const run = async (rowId, fn) => {
    setBusyId(rowId)
    try {
      await fn()
      return true
    } catch {
      return false // the page shows the error message
    } finally {
      setBusyId(null)
    }
  }

  if (!rows.length) {
    return (
      <div className="flex flex-col items-center justify-center gap-2 py-12 text-slate-500" data-testid="brief-empty">
        <Inbox size={28} className="text-slate-300" aria-hidden />
        <p className="max-w-md text-center">{emptyText}</p>
      </div>
    )
  }

  const evidenceRow = evidence && rows.find((r) => r.id === evidence.rowId)
  return (
    <div ref={ref}>
      <table className="w-full table-fixed text-table" aria-label="Revision brief">
        <colgroup>
          <col style={{ width: 48 }} />
          <col style={{ width: '22%' }} />
          <col style={{ width: '27%' }} />
          <col style={{ width: '27%' }} />
          <col />
        </colgroup>
        <thead className="sticky top-0 z-10 bg-slate-50 text-left text-xs font-semibold text-slate-600 shadow-[0_1px_0_#e2e8f0]">
          <tr>
            <th scope="col" className="pl-3 pt-2">#</th>
            <th scope="col" className="px-2 pt-2">Element</th>
            <th scope="col" className="px-2 pt-2">Current value</th>
            <th scope="col" className="px-2 pt-2">New value</th>
            <th scope="col" className="px-2 pt-2">Location</th>
          </tr>
          <tr className="text-[11px] font-medium text-slate-400">
            <th />
            <th colSpan={4} className="px-2 pb-1.5 font-medium">
              <div className="flex gap-3">
                <span className="flex-1">Reason</span>
                <span className="w-40">Source</span>
                <span className="w-20">Confidence</span>
                <span className="w-[86px] text-right">Actions</span>
              </div>
            </th>
          </tr>
        </thead>
        {visible.map((row) => (
          <BriefRowView
            key={row.id}
            row={row}
            questions={questions}
            selected={row.id === selectedRowId}
            flashing={flashIds.includes(row.id)}
            editing={editingId === row.id}
            busy={busyId === row.id}
            readOnly={readOnly}
            onSelect={onSelect}
            onAccept={(id) => run(id, () => onAccept(id))}
            onReject={(id) => run(id, () => onReject(id))}
            onReset={(id) => run(id, () => onReset(id))}
            onStartEdit={(id) => { setEditingId(id); onSelect(id) }}
            onCancelEdit={() => setEditingId(null)}
            onSaveEdit={async (id, patch) => { if (await run(id, () => onEdit(id, patch))) setEditingId(null) }}
            onOpenQuestion={onOpenQuestion}
            onShowEvidence={(id, anchor) => setEvidence((cur) => (cur?.rowId === id ? null : { rowId: id, anchor }))}
          />
        ))}
      </table>
      {visible.length === 0 && <p className="py-8 text-center text-slate-500">No rows match this filter.</p>}
      {evidenceRow && (
        <EvidencePopover row={evidenceRow} evidence={evidenceRow.evidence} anchorEl={evidence.anchor} onClose={closeEvidence} />
      )}
    </div>
  )
}
