// Source / state badge. Colours and wording from DESIGN.md §2 and §5.
import { BADGE_COLORS } from '../utils/theme'
import { BADGE_LABELS } from '../utils/labels'

export const BADGE_TYPES = Object.keys(BADGE_COLORS)

/** type: email | inferred | user_answer | spec | needs_input | not_found | edited */
export default function Badge({ type, children, title, className = '' }) {
  const colors = BADGE_COLORS[type] ?? { fg: '#334155', bg: '#F1F5F9' }
  return (
    <span
      data-badge={type}
      title={title}
      style={{ color: colors.fg, backgroundColor: colors.bg }}
      className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-medium leading-4 ${className}`}
    >
      {children ?? BADGE_LABELS[type] ?? type}
    </span>
  )
}
