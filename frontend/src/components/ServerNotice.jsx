// Upload-page notice from GET /api/health: backend down, no AI key, or offline AI fixtures.
// (Rahul P5: "show a hint when llm_key is false and mock_ai is false".)
import { useCallback, useEffect, useState } from 'react'
import { CircleAlert, Info, RefreshCw, TriangleAlert } from 'lucide-react'
import { api } from '../api'
import { errorMessage } from '../utils/errors'

export const NO_KEY_HINT = 'No AI key on the server, so only rule-based rows will be found (the brief may be almost empty). '
  + 'Add ANTHROPIC_API_KEY (or LLM_PROVIDER=gemini + GEMINI_API_KEY + GEMINI_MODEL) to .env and restart the backend, '
  + 'or set MOCK_AI=1 in .env to run the sample demo offline.'
export const MOCK_AI_HINT = 'Offline AI mode (MOCK_AI=1): the AI steps use saved test answers, not a live model.'

/** Pure: which notice to show for a health result or error (null = none). */
export function serverNotice(health, error) {
  if (error) return error.status === 0 ? { tone: 'bad', text: errorMessage(error) } : null
  if (!health) return null
  if (health.mock_ai) return { tone: 'info', text: MOCK_AI_HINT }
  if (!health.llm_key) return { tone: 'warn', text: NO_KEY_HINT }
  return null
}

const TONES = {
  bad: ['border-bad-fg/30 bg-bad-bg text-bad-fg', CircleAlert],
  warn: ['border-amber-200 bg-amber-50 text-amber-900', TriangleAlert],
  info: ['border-slate-200 bg-slate-50 text-slate-600', Info],
}

export default function ServerNotice() {
  const [state, setState] = useState({ health: null, error: null })
  const check = useCallback(() => {
    let alive = true
    api.health()
      .then((health) => alive && setState({ health, error: null }))
      .catch((error) => alive && setState({ health: null, error }))
    return () => { alive = false }
  }, [])
  useEffect(() => (api.mode === 'mock' ? undefined : check()), [check])

  const notice = api.mode === 'mock' ? null : serverNotice(state.health, state.error)
  if (!notice) return null
  const [cls, Icon] = TONES[notice.tone]
  return (
    <div role={notice.tone === 'bad' ? 'alert' : 'status'} data-notice={notice.tone}
      className={`mt-4 flex items-start gap-2 rounded-card border px-3 py-2 text-[13px] ${cls}`}>
      <Icon size={16} className="mt-0.5 shrink-0" aria-hidden />
      <p className="flex-1">{notice.text}</p>
      {notice.tone === 'bad' && (
        <button type="button" onClick={check} className="inline-flex shrink-0 items-center gap-1 font-medium underline">
          <RefreshCw size={13} aria-hidden /> Check again
        </button>
      )}
    </div>
  )
}
