// Drag-and-drop (or click to browse) file picker used on Upload and Verify.
import { useId, useRef, useState } from 'react'
import { FileCheck2, Upload, X } from 'lucide-react'
import { formatBytes } from '../utils/download'

export default function FileDrop({ label, hint, accept, file, onFile, error, optional = false, testId }) {
  const inputId = useId()
  const inputRef = useRef(null)
  const [over, setOver] = useState(false)

  const pick = (f) => {
    onFile(f ?? null)
    if (inputRef.current) inputRef.current.value = ''
  }
  const onDrop = (e) => {
    e.preventDefault()
    setOver(false)
    pick(e.dataTransfer.files?.[0])
  }

  const border = error ? 'border-bad-fg bg-bad-bg/40' : over ? 'border-brand bg-brand-light' : file ? 'border-brand/50 bg-white' : 'border-slate-300 bg-slate-50 hover:border-brand/60'
  return (
    <div>
      <label
        htmlFor={inputId}
        data-testid={testId}
        onDragOver={(e) => { e.preventDefault(); setOver(true) }}
        onDragLeave={() => setOver(false)}
        onDrop={onDrop}
        className={`flex h-28 cursor-pointer flex-col items-center justify-center gap-1 rounded-card border-2 border-dashed px-4 text-center transition-colors ${border}`}
      >
        {file ? (
          <>
            <FileCheck2 size={22} className="text-brand" aria-hidden />
            <span className="max-w-full truncate font-medium text-slate-800">{file.name}</span>
            <span className="text-xs text-slate-500">{formatBytes(file.size)} · click to replace</span>
          </>
        ) : (
          <>
            <Upload size={22} className="text-slate-400" aria-hidden />
            <span className="font-medium text-slate-700">
              {label} {optional && <span className="font-normal text-slate-400">(optional)</span>}
            </span>
            <span className="text-xs text-slate-500">{hint}</span>
          </>
        )}
        <input ref={inputRef} id={inputId} type="file" accept={accept} className="sr-only" aria-label={label} onChange={(e) => pick(e.target.files?.[0])} />
      </label>
      <div className="mt-1 flex min-h-5 items-center justify-between text-xs">
        <span className="text-bad-fg" role={error ? 'alert' : undefined}>{error}</span>
        {file && (
          <button type="button" onClick={() => pick(null)} className="inline-flex items-center gap-0.5 text-slate-500 hover:text-slate-800">
            <X size={12} aria-hidden /> Remove
          </button>
        )}
      </div>
    </div>
  )
}
