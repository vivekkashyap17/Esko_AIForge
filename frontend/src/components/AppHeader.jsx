// Top bar: product name, the Upload → Analyze → Review → Export trail, and a mock-mode pill.
import { Link, matchPath, useLocation } from 'react-router-dom'
import { ChevronRight } from 'lucide-react'
import { USE_MOCKS } from '../api'
import { useBrief } from '../context/BriefContext'

const TRAIL = [
  { key: 'upload', label: 'Upload' },
  { key: 'analyzing', label: 'Analyze' },
  { key: 'review', label: 'Review' },
  { key: 'export', label: 'Export' },
  { key: 'verify', label: 'Verify' },
]

export default function AppHeader() {
  const { pathname } = useLocation()
  const { brief } = useBrief()
  const m = matchPath('/jobs/:jobId/:page', pathname)
  const current = m?.params.page ?? (pathname === '/' ? 'upload' : null)
  const jobId = m?.params.jobId
  const currentIdx = TRAIL.findIndex((t) => t.key === current)
  const product = brief && brief.job_id === jobId ? brief.product_name : ''

  return (
    <header className="flex h-12 shrink-0 items-center gap-4 border-b border-slate-200 bg-white px-4">
      <Link to="/" className="flex items-center gap-2" aria-label="RevBrief AI home">
        <span className="flex h-7 w-7 items-center justify-center rounded-md bg-brand text-sm font-bold text-white">R</span>
        <span className="text-[15px] font-semibold text-slate-900">RevBrief AI</span>
      </Link>
      <span className="hidden text-[13px] text-slate-500 lg:inline">— turn a change email into a designer brief</span>

      <nav aria-label="Progress" className="ml-auto flex items-center gap-1 text-[13px]">
        {TRAIL.filter((t) => t.key !== 'verify' || current === 'verify').map((t, i) => {
          const idx = TRAIL.findIndex((x) => x.key === t.key)
          const reachable = jobId && ['review', 'export', 'verify'].includes(t.key) && idx <= Math.max(currentIdx, 3)
          const cls = t.key === current ? 'font-semibold text-brand' : idx < currentIdx ? 'text-slate-700' : 'text-slate-400'
          return (
            <span key={t.key} className="flex items-center gap-1">
              {i > 0 && <ChevronRight size={14} className="text-slate-300" aria-hidden />}
              {reachable && t.key !== current ? (
                <Link to={`/jobs/${jobId}/${t.key}`} className={`${cls} hover:underline`}>{t.label}</Link>
              ) : (
                <span className={cls} aria-current={t.key === current ? 'step' : undefined}>{t.label}</span>
              )}
            </span>
          )
        })}
      </nav>

      {product && <span className="hidden max-w-56 truncate border-l border-slate-200 pl-4 text-[13px] text-slate-600 xl:inline">{product}</span>}
      {USE_MOCKS && (
        <span title="VITE_USE_MOCKS=1: data comes from src/mocks/, no backend needed" className="rounded-full bg-need-bg px-2 py-0.5 text-[11px] font-semibold text-need-fg">
          Mock data
        </span>
      )}
    </header>
  )
}
