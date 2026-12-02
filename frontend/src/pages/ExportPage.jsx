// Screen 4 — Export: summary, 4 download cards, copy-ready agency email, link to Verify.
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Braces, Check, CircleAlert, Copy, Download, FileSpreadsheet, FileText, LoaderCircle, MapPin, ScanSearch } from 'lucide-react'
import WarningsBanner from '../components/WarningsBanner'
import { JobGate } from '../components/StatusViews'
import { api } from '../api'
import { useJob } from '../context/BriefContext'
import { briefSummary } from '../utils/briefUtils'
import { copyText, saveBlob } from '../utils/download'
import { errorMessage } from '../utils/errors'

export const EXPORTS = [
  { fmt: 'pdf', title: 'Brief PDF', desc: 'The revision table with artwork thumbnail and pins.', Icon: FileText },
  { fmt: 'xlsx', title: 'Brief Excel', desc: '4 sheets: brief, questions, do-not-change, warnings.', Icon: FileSpreadsheet },
  { fmt: 'annotated', title: 'Annotated artwork PDF', desc: 'Your artwork with numbered pins + legend page.', Icon: MapPin },
  { fmt: 'json', title: 'JSON', desc: 'Machine-readable brief (all rows, evidence, answers).', Icon: Braces },
]

export default function ExportPage() {
  const { jobId } = useParams()
  const job = useJob(jobId)
  return (
    <JobGate job={job} jobId={jobId}>
      <Export brief={job.brief} jobId={jobId} />
    </JobGate>
  )
}

function Export({ brief, jobId }) {
  const s = briefSummary(brief)
  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto max-w-5xl space-y-5 px-6 py-6">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1>Export the brief</h1>
            <p className="text-slate-600">{brief.product_name}</p>
          </div>
          <Link to={`/jobs/${jobId}/review`} className="btn-secondary">← Back to review</Link>
        </div>

        {!brief.finalized && (
          <p role="status" className="flex items-center gap-2 rounded-card border border-need-fg/30 bg-need-bg px-3 py-2 text-[13px] text-need-fg">
            <CircleAlert size={16} aria-hidden /> This brief is not finalized yet; exports are a draft.
            <Link to={`/jobs/${jobId}/review`} className="font-semibold underline">Finish the review</Link>
          </p>
        )}

        <section aria-label="Summary" className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat n={s.changes} label="changes" sub={`${s.requested} requested · ${s.inferred} AI-inferred · ${s.fromAnswers} from answers${s.fromSpec ? ` · ${s.fromSpec} from spec` : ''}`} />
          <Stat n={s.rejected} label="rejected rows" sub={`${s.edited} edited by you`} />
          <Stat n={s.doNotChange} label="do-not-change items" sub="listed separately for the designer" />
          <Stat n={s.warnings} label="open warnings" sub={s.warnings ? 'see below' : 'none'} tone={s.warnings ? 'warn' : 'ok'} />
        </section>

        <WarningsBanner warnings={brief.warnings} max={5} />

        <section aria-label="Downloads" className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
          {EXPORTS.map((e) => <DownloadCard key={e.fmt} jobId={jobId} {...e} />)}
        </section>

        <AgencyEmail jobId={jobId} version={brief.rows.map((r) => r.status + r.new_value).join('|')} />

        <div className="card flex flex-wrap items-center gap-3 p-4">
          <ScanSearch size={20} className="text-brand" aria-hidden />
          <p className="flex-1 text-slate-700">Agency sent revised artwork? Check that every accepted change was applied.</p>
          <Link to={`/jobs/${jobId}/verify`} className="btn-primary">Verify →</Link>
        </div>
      </div>
    </div>
  )
}

function Stat({ n, label, sub, tone }) {
  const color = tone === 'warn' ? 'text-need-fg' : 'text-brand'
  return (
    <div className="card p-3">
      <p><span className={`text-h1 tabular-nums ${color}`}>{n}</span> <span className="text-slate-700">{label}</span></p>
      <p className="text-xs text-slate-500">{sub}</p>
    </div>
  )
}

function DownloadCard({ jobId, fmt, title, desc, Icon }) {
  const [state, setState] = useState({ busy: false, error: '', done: false })
  const download = async () => {
    setState({ busy: true, error: '', done: false })
    try {
      const { blob, filename } = await api.exportFile(jobId, fmt)
      saveBlob(blob, filename)
      setState({ busy: false, error: '', done: true })
    } catch (e) {
      setState({ busy: false, error: errorMessage(e), done: false })
    }
  }
  return (
    <div className="card flex flex-col p-4" data-export={fmt}>
      <Icon size={22} className="text-brand" aria-hidden />
      <h2 className="mt-2 text-[15px]">{title}</h2>
      <p className="flex-1 text-[13px] text-slate-500">{desc}</p>
      {state.error && <p role="alert" className="mt-1 text-xs text-bad-fg">{state.error}</p>}
      <button type="button" onClick={download} disabled={state.busy} className="btn-secondary mt-3 w-full" aria-label={`Download ${title}`}>
        {state.busy ? <LoaderCircle size={15} className="animate-spin" aria-hidden /> : state.done ? <Check size={15} className="text-brand" aria-hidden /> : <Download size={15} aria-hidden />}
        {state.done ? 'Downloaded' : 'Download'}
      </button>
    </div>
  )
}

function AgencyEmail({ jobId, version }) {
  const [text, setText] = useState('')
  const [state, setState] = useState({ loading: true, error: '' })
  const [copied, setCopied] = useState(null)

  useEffect(() => {
    let alive = true
    setState({ loading: true, error: '' })
    api.exportText(jobId)
      .then((t) => alive && (setText(t), setState({ loading: false, error: '' })))
      .catch((e) => alive && setState({ loading: false, error: errorMessage(e) }))
    return () => { alive = false }
  }, [jobId, version])

  const copy = async () => {
    const ok = await copyText(text)
    setCopied(ok ? 'ok' : 'fail')
    setTimeout(() => setCopied(null), 2000)
  }

  return (
    <section className="card p-4" aria-label="Email to agency">
      <div className="mb-2 flex items-center gap-2">
        <h2>Email to agency</h2>
        <span className="text-xs text-slate-500">copy-ready, edit before sending if you like</span>
        <button type="button" onClick={copy} disabled={!text} className="btn-primary ml-auto h-8">
          {copied === 'ok' ? <Check size={15} aria-hidden /> : <Copy size={15} aria-hidden />}
          {copied === 'ok' ? 'Copied' : copied === 'fail' ? 'Copy failed: select the text' : 'Copy'}
        </button>
      </div>
      {state.error ? (
        <p role="alert" className="text-[13px] text-bad-fg">{state.error}</p>
      ) : (
        <textarea
          value={state.loading ? 'Loading…' : text}
          onChange={(e) => setText(e.target.value)}
          aria-label="Email to agency"
          rows={12}
          className="w-full resize-y rounded-md border border-slate-300 bg-slate-50 p-3 font-mono text-[12px] leading-5 text-slate-800 focus:border-brand focus:outline-none focus:ring-1 focus:ring-brand"
        />
      )}
    </section>
  )
}
