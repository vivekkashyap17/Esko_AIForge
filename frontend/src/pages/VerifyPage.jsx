// Screen 5 — Verify (stretch): upload the agency's revised PDF, check every row was applied.
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { CircleAlert, LoaderCircle, ShieldCheck } from 'lucide-react'
import FileDrop from '../components/FileDrop'
import { TaggedValue } from '../components/BriefRowView'
import { JobGate } from '../components/StatusViews'
import { api } from '../api'
import { useJob } from '../context/BriefContext'
import { errorMessage } from '../utils/errors'
import { VERIFY_LABELS } from '../utils/labels'

const STATUS_STYLE = {
  applied: 'bg-brand-light text-brand',
  not_applied: 'bg-bad-bg text-bad-fg',
  partially_applied: 'bg-need-bg text-need-fg',
  cannot_verify: 'bg-slate-100 text-slate-600',
}

export default function VerifyPage() {
  const { jobId } = useParams()
  const job = useJob(jobId)
  return (
    <JobGate job={job} jobId={jobId}>
      <Verify brief={job.brief} jobId={jobId} />
    </JobGate>
  )
}

function Verify({ brief, jobId }) {
  const [file, setFile] = useState(null)
  const [fileError, setFileError] = useState('')
  const [report, setReport] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const rowsById = Object.fromEntries(brief.rows.map((r) => [r.id, r]))

  const run = async () => {
    if (!file) return setFileError('Please add the revised artwork PDF.')
    if (!/\.pdf$/i.test(file.name)) return setFileError('Revised artwork must be a PDF file.')
    setBusy(true)
    setError('')
    try {
      setReport(await api.verify(jobId, file))
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  const counts = report?.results.reduce((acc, r) => ({ ...acc, [r.status]: (acc[r.status] ?? 0) + 1 }), {}) ?? {}

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto max-w-5xl space-y-5 px-6 py-6">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1>Verify the revised artwork</h1>
            <p className="text-slate-600">Upload the PDF the agency sent back. We check each accepted change and every do-not-change item.</p>
          </div>
          <Link to={`/jobs/${jobId}/export`} className="btn-secondary">← Back to export</Link>
        </div>

        <div className="card grid gap-4 p-4 md:grid-cols-[1fr_auto] md:items-start">
          <FileDrop label="Drop revised artwork PDF" hint="the agency's new version · .pdf" accept=".pdf,application/pdf"
            file={file} onFile={(f) => { setFile(f); setFileError('') }} error={fileError} testId="drop-revised" />
          <button type="button" className="btn-primary md:mt-9" onClick={run} disabled={busy}>
            {busy && <LoaderCircle size={15} className="animate-spin" aria-hidden />} Check revision
          </button>
        </div>
        {error && <p role="alert" className="flex items-center gap-2 text-[13px] text-bad-fg"><CircleAlert size={15} aria-hidden /> {error}</p>}

        {report && (
          <>
            <p className="text-[13px] text-slate-600" data-testid="verify-summary">
              {Object.entries(VERIFY_LABELS).map(([k, label]) => `${counts[k] ?? 0} ${label.replace(/ [^ ]+$/, '').toLowerCase()}`).join(' · ')}
            </p>
            <div className="card overflow-hidden">
              <table className="w-full text-table" aria-label="Verification results">
                <thead className="bg-slate-50 text-left text-xs font-semibold text-slate-600">
                  <tr><th className="px-3 py-2">Row</th><th className="px-3 py-2">Expected new value</th><th className="px-3 py-2">Status</th><th className="px-3 py-2">Found text</th></tr>
                </thead>
                <tbody>
                  {report.results.map((r) => (
                    <tr key={r.row_id} className="border-t border-slate-100 align-top" data-verify-row={r.row_id}>
                      <td className="px-3 py-2"><span className="font-mono text-xs text-slate-500">{r.row_id}</span> {rowsById[r.row_id]?.element}</td>
                      <td className="px-3 py-2">{rowsById[r.row_id]?.new_value != null ? <TaggedValue value={rowsById[r.row_id].new_value} /> : <span className="text-slate-400">—</span>}</td>
                      <td className="px-3 py-2"><span className={`whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold ${STATUS_STYLE[r.status]}`}>{VERIFY_LABELS[r.status]}</span></td>
                      <td className="px-3 py-2 text-slate-600">{r.found_text ?? <span className="text-slate-400">—</span>}{r.note && <span className="block text-xs text-slate-400">{r.note}</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <section aria-label="Unexpected changes" className={`rounded-card border p-4 ${report.unexpected_changes.length ? 'border-bad-fg/40 bg-bad-bg' : 'border-slate-200 bg-white'}`}>
              <h2 className={report.unexpected_changes.length ? 'text-bad-fg' : ''}>Unexpected changes</h2>
              {report.unexpected_changes.length ? (
                <ul className="mt-1 list-disc pl-5 text-[13px] text-bad-fg">{report.unexpected_changes.map((u, i) => <li key={i}>{u}</li>)}</ul>
              ) : (
                <p className="mt-1 flex items-center gap-2 text-[13px] text-slate-600"><ShieldCheck size={15} className="text-brand" aria-hidden /> None. Every do-not-change item is untouched.</p>
              )}
            </section>
          </>
        )}
      </div>
    </div>
  )
}
