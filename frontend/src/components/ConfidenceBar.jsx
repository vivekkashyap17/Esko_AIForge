// 0–1 confidence: red < 0.5, amber < 0.8, green ≥ 0.8 (DESIGN.md §4).
import { CONFIDENCE_COLORS } from '../utils/theme'

export function confidenceLevel(value) {
  const v = Number(value) || 0
  if (v < 0.5) return 'low'
  if (v < 0.8) return 'medium'
  return 'high'
}

export default function ConfidenceBar({ value, showLabel = true }) {
  const v = Math.min(1, Math.max(0, Number(value) || 0))
  const level = confidenceLevel(v)
  const pct = Math.round(v * 100)
  return (
    <span className="inline-flex items-center gap-1.5" title={`Confidence ${pct}% (${level})`}>
      <span
        role="meter"
        aria-label="Confidence"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={pct}
        data-level={level}
        className="relative inline-block h-1.5 w-12 overflow-hidden rounded-full bg-slate-200"
      >
        <span
          data-testid="confidence-fill"
          className="absolute inset-y-0 left-0 rounded-full"
          style={{ width: `${pct}%`, backgroundColor: CONFIDENCE_COLORS[level] }}
        />
      </span>
      {showLabel && <span className="w-8 text-[11px] tabular-nums text-slate-500">{pct}%</span>}
    </span>
  )
}
