// Inline editor for a row's New value + optional note. Save → PATCH { new_value, user_note }.
import { useEffect, useRef, useState } from 'react'

export default function RowEditor({ row, onSave, onCancel, saving = false }) {
  const [value, setValue] = useState(row.new_value ?? '')
  const [note, setNote] = useState(row.user_note ?? '')
  const ref = useRef(null)
  useEffect(() => ref.current?.focus(), [])

  const canSave = value.trim().length > 0 && !saving
  const save = () => canSave && onSave({ new_value: value.trim(), user_note: note.trim() || undefined })
  const onKey = (e) => {
    if (e.key === 'Escape') onCancel()
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) save()
  }

  return (
    <div className="space-y-2" onKeyDown={onKey} onClick={(e) => e.stopPropagation()}>
      <div className="text-xs text-slate-500">
        Current: <span className="text-slate-700">{row.current_value ?? '— (new element)'}</span>
      </div>
      <label className="block">
        <span className="text-xs font-medium text-slate-600">New value</span>
        <textarea
          ref={ref}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          rows={2}
          aria-label="New value"
          className="mt-0.5 w-full resize-y rounded-md border border-slate-300 px-2 py-1 text-[13px] focus:border-brand focus:outline-none focus:ring-1 focus:ring-brand"
        />
      </label>
      <label className="block">
        <span className="text-xs font-medium text-slate-600">Note for the designer (optional)</span>
        <input
          value={note}
          onChange={(e) => setNote(e.target.value)}
          aria-label="Note"
          className="mt-0.5 w-full rounded-md border border-slate-300 px-2 py-1 text-[13px] focus:border-brand focus:outline-none focus:ring-1 focus:ring-brand"
        />
      </label>
      <div className="flex items-center gap-2">
        <button type="button" onClick={save} disabled={!canSave} className="btn-primary h-7 px-3 text-xs">
          {saving ? 'Saving…' : 'Save'}
        </button>
        <button type="button" onClick={onCancel} className="btn-secondary h-7 px-3 text-xs">Cancel</button>
        <span className="ml-auto text-[11px] text-slate-400">Ctrl+Enter to save · Esc to cancel</span>
      </div>
    </div>
  )
}
