// Vertical step list for the Analyzing screen, driven by GET /status (DESIGN.md §3, screen 2).
import { Check, Circle, LoaderCircle, X } from 'lucide-react'

// Backend JobStatus.step values (ARCHITECTURE.md §4) grouped into the six UI steps.
export const UI_STEPS = [
  { label: 'Reading artwork', detail: 'text, positions, panels', steps: ['parsing'] },
  { label: 'Understanding the email', steps: ['reading_email'] },
  { label: 'Locating changes on artwork', steps: ['locating'] },
  { label: 'Finding hidden impacts', detail: 'rules + AI + image check', steps: ['ripple', 'inferring'] },
  { label: 'Checking for conflicts & missing info', steps: ['checking', 'questions'] },
  { label: 'Building brief', steps: [] },
]

/** Index of the UI step that is running now; UI_STEPS.length when done. */
export function activeStepIndex(step) {
  if (step === 'done') return UI_STEPS.length
  const i = UI_STEPS.findIndex((s) => s.steps.includes(step))
  return i === -1 ? 0 : i
}

export default function StepProgress({ status, failed = false, lastStep = null }) {
  const step = failed ? lastStep ?? status?.step : status?.step
  const active = activeStepIndex(step)
  return (
    <ol className="space-y-1" aria-label="Analysis steps">
      {UI_STEPS.map((s, i) => {
        const state = i < active ? 'done' : i === active ? (failed ? 'error' : 'active') : 'todo'
        return (
          <li key={s.label} data-state={state} className="flex items-start gap-3 rounded-md px-2 py-2">
            <StepIcon state={state} />
            <div className="min-w-0">
              <p className={state === 'todo' ? 'text-slate-400' : 'font-medium text-slate-800'}>
                {s.label}
                {s.detail && <span className="font-normal text-slate-400"> ({s.detail})</span>}
              </p>
              {state === 'active' && status?.message && status.message.toLowerCase() !== s.label.toLowerCase() && (
                <p className="text-xs text-slate-500">{status.message}…</p>
              )}
            </div>
          </li>
        )
      })}
    </ol>
  )
}

function StepIcon({ state }) {
  const base = 'mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full'
  if (state === 'done') return <span className={`${base} bg-brand text-white`}><Check size={13} strokeWidth={3} aria-label="done" /></span>
  if (state === 'active') return <span className={`${base} text-brand`}><LoaderCircle size={18} className="animate-spin" aria-label="running" /></span>
  if (state === 'error') return <span className={`${base} bg-bad-fg text-white`}><X size={13} strokeWidth={3} aria-label="failed" /></span>
  return <span className={`${base} text-slate-300`}><Circle size={16} aria-label="waiting" /></span>
}
