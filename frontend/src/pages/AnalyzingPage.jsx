// Screen 2 — Analyzing: POST /analyze (sync on the backend) while polling GET /status every 1 s.
// Opening the page never re-runs a finished analysis (that would wipe the user's decisions):
//   status "done"            → load the saved brief and go to Review
//   status mid-run           → analysis already running (page refresh / 2nd tab): just poll
//   status "parsing", 0 %    → fresh job: start POST /analyze
// `?again=1` (Review's "Run the analysis again", BUG-19) always starts a new run; the flag is then removed
// from the URL so a page refresh does not start yet another run.
import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { CircleAlert, RefreshCw } from 'lucide-react'
import StepProgress from '../components/StepProgress'
import { api } from '../api'
import { useBrief } from '../context/BriefContext'
import { briefSummary } from '../utils/briefUtils'
import { errorMessage } from '../utils/errors'

const POLL_MS = 1000
const inflight = new Map() // jobId → analyze promise (React StrictMode mounts effects twice)

/** Pure: what to do for a job, given its current /status (attempt > 0 = user asked to run again). */
export function analysisMode(status, attempt = 0) {
  if (attempt > 0) return 'run'
  if (status?.step === 'done') return 'load'
  if (status && !(status.step === 'parsing' && !status.progress) && status.step !== 'error') return 'resume'
  return 'run'
}

async function waitForDone(jobId, isAlive) {
  for (;;) {
    await new Promise((r) => setTimeout(r, POLL_MS))
    if (!isAlive()) return null
    const s = await api.getStatus(jobId)
    if (s.step === 'done') return api.getBrief(jobId)
    if (s.step === 'error') throw new Error(s.message || 'Analysis failed on the server.')
  }
}

function runAnalysis(jobId, attempt) {
  const key = `${jobId}#${attempt}`
  if (!inflight.has(key)) {
    const p = api.analyze(jobId)
    p.finally(() => setTimeout(() => inflight.delete(key), 0)).catch(() => {})
    inflight.set(key, p)
  }
  return inflight.get(key)
}

export default function AnalyzingPage() {
  const { jobId } = useParams()
  const navigate = useNavigate()
  const [search, setSearch] = useSearchParams()
  const { setAnalyzed } = useBrief()
  const [status, setStatus] = useState({ step: 'parsing', progress: 0, message: 'Starting' })
  const [facts, setFacts] = useState(null)
  const [error, setError] = useState(null)
  const [attempt, setAttempt] = useState(() => (search.get('again') ? 1 : 0))
  const [elapsed, setElapsed] = useState(0)
  const [resumed, setResumed] = useState(false)
  const lastStep = useRef('parsing')

  useEffect(() => {
    if (search.has('again')) setSearch({}, { replace: true })
  }, [search, setSearch])

  useEffect(() => {
    let alive = true
    const t0 = Date.now()
    setError(null)
    setFacts(null)
    const poll = setInterval(async () => {
      setElapsed(Math.round((Date.now() - t0) / 1000))
      try {
        const s = await api.getStatus(jobId)
        if (alive && s.step !== 'done') {
          setStatus(s)
          if (s.step !== 'error') lastStep.current = s.step
        }
      } catch {
        // a missed poll is fine; the analyze call reports real failures
      }
    }, POLL_MS)

    let timer
    const job = async () => {
      const mode = analysisMode(attempt > 0 ? null : await api.getStatus(jobId), attempt)
      if (!alive) return null
      setResumed(mode === 'resume')
      if (mode === 'load') return api.getBrief(jobId)
      if (mode === 'resume') return waitForDone(jobId, () => alive)
      return runAnalysis(jobId, attempt)
    }
    job()
      .then(async (brief) => {
        if (!alive || !brief) return
        clearInterval(poll)
        setStatus({ step: 'done', progress: 100, message: 'Done' })
        setFacts(briefSummary(brief))
        await setAnalyzed(jobId, brief)
        if (alive) timer = setTimeout(() => navigate(`/jobs/${jobId}/review`), 1200)
      })
      .catch((e) => {
        if (!alive) return
        clearInterval(poll)
        setError(e)
      })

    return () => {
      alive = false
      clearInterval(poll)
      clearTimeout(timer)
    }
  }, [jobId, attempt, navigate, setAnalyzed])

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto max-w-xl px-6 py-10">
        <h1>{error ? 'Analysis stopped' : status.step === 'done' ? 'Brief ready' : 'Analyzing…'}</h1>
        <p className="mt-1 text-slate-600">
          {error ? 'Something went wrong while building the brief.' : 'Reading the artwork and the email, then looking for every change that follows from it.'}
        </p>
        {resumed && !error && status.step !== 'done' && (
          <p className="mt-2 flex flex-wrap items-center gap-2 text-[13px] text-slate-500">
            This analysis was already running, so we are following it.
            <button type="button" className="font-medium text-brand underline" onClick={() => setAttempt((a) => a + 1)}>Start again</button>
          </p>
        )}

        <div className="card mt-6 p-4">
          <StepProgress status={status} failed={Boolean(error)} lastStep={lastStep.current} />
          <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-slate-100" aria-hidden>
            <div className={`h-full rounded-full transition-all duration-500 ${error ? 'bg-bad-fg' : 'bg-brand'}`} style={{ width: `${status.progress}%` }} />
          </div>
          <p className="mt-1 text-right text-[11px] tabular-nums text-slate-400">{status.progress}% · {elapsed}s</p>
        </div>

        {facts && (
          <ul className="mt-4 grid grid-cols-2 gap-2 text-[13px]" aria-label="Results">
            <Fact n={facts.requestedChanges} label="requested changes found" />
            <Fact n={facts.inferred} label="AI-inferred changes" />
            <Fact n={facts.questions} label="questions for you" />
            <Fact n={facts.doNotChange} label="items not to change" />
          </ul>
        )}

        {error && (
          <div role="alert" className="mt-4 rounded-card border border-bad-fg/30 bg-bad-bg p-4 text-[13px] text-bad-fg">
            <p className="flex items-start gap-2 font-medium"><CircleAlert size={16} className="mt-0.5 shrink-0" aria-hidden /> {errorMessage(error)}</p>
            <div className="mt-3 flex gap-2">
              <button type="button" className="btn-primary" onClick={() => setAttempt((a) => a + 1)}><RefreshCw size={14} aria-hidden /> Try again</button>
              <Link to="/" className="btn-secondary">Back to upload</Link>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

function Fact({ n, label }) {
  return (
    <li className="card px-3 py-2">
      <span className="text-h2 tabular-nums text-brand">{n}</span> <span className="text-slate-600">{label}</span>
    </li>
  )
}
