// Colour tokens from DESIGN.md §2. Single source of truth: tailwind.config.js imports
// this file, and Badge / ConfidenceBar use the hex values directly (testable in jsdom).

export const ACCENT = '#2E7D32'

export const BADGE_COLORS = {
  email: { fg: '#1565C0', bg: '#E3F2FD' }, // Requested in email
  inferred: { fg: '#6A1B9A', bg: '#F3E5F5' }, // AI-inferred
  user_answer: { fg: '#00695C', bg: '#E0F2F1' }, // From your answer
  spec: { fg: '#455A64', bg: '#ECEFF1' }, // From spec sheet
  needs_input: { fg: '#B26A00', bg: '#FFF4E5' }, // Needs input
  not_found: { fg: '#C62828', bg: '#FDECEA' }, // Not found on artwork / conflict
  edited: { fg: '#2E7D32', bg: '#E8F5E9' }, // Edited by user
}

export const CONFIDENCE_COLORS = { low: '#C62828', medium: '#E69500', high: ACCENT }

// Pin colours on the artwork viewer, by row status.
export const PIN_COLORS = {
  pending: '#C62828',
  accepted: ACCENT,
  edited: ACCENT,
  rejected: '#94A3B8',
  dnc: ACCENT,
}
