// Loading / error states shared by the job pages, so nothing ever renders a blank screen.
import { Link } from 'react-router-dom'
import { CircleAlert, LoaderCircle, RefreshCw } from 'lucide-react'
import { errorMessage } from '../utils/errors'

export function Spinner({ label = 'Loading…' }) {
  return (
    <div className="flex h-full min-h-48 items-center justify-center gap-2 text-slate-500" role="status">
      <LoaderCircle size={18} className="animate-spin text-brand" aria-hidden /> {label}
    </div>
  )
}

export function ErrorState({ error, title = 'Something went wrong', onRetry, jobId }) {
  const notReady = error?.status === 404 && /not ready/i.test(error?.message ?? '')
  return (
    <div className="flex h-full min-h-64 items-center justify-center p-6">
      <div role="alert" className="max-w-md rounded-card border border-bad-fg/30 bg-white p-6 text-center shadow-sm">
        <CircleAlert size={28} className="mx-auto text-bad-fg" aria-hidden />
        <h2 className="mt-2 text-h2">{notReady ? 'This brief is not ready yet' : title}</h2>
        <p className="mt-1 text-slate-600">{notReady ? 'The analysis for this job has not run yet.' : errorMessage(error)}</p>
        <div className="mt-4 flex justify-center gap-2">
          {notReady && jobId && (
            <Link to={`/jobs/${jobId}/analyzing`} className="btn-primary">Run analysis</Link>
          )}
          {onRetry && !notReady && (
            <button type="button" onClick={onRetry} className="btn-secondary"><RefreshCw size={14} aria-hidden /> Try again</button>
          )}
          <Link to="/" className="btn-secondary">Back to upload</Link>
        </div>
      </div>
    </div>
  )
}

/** Renders children only when the job's brief + artwork are loaded. */
export function JobGate({ job, jobId, children }) {
  if (job.error && !job.ready) return <ErrorState error={job.error} jobId={jobId} onRetry={() => job.loadJob(jobId, { force: true })} />
  if (!job.ready) return <Spinner label="Loading brief…" />
  return children
}
