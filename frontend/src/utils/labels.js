// UI wording. DESIGN.md §5 strings are used exactly; keep them here so every
// component (and the tests) share one copy.

export const COPY = {
  needsInput: 'Needs your input',
  notFound: 'Not found on artwork — please check',
  empty: 'No changes found. Check the email text.',
  emptyAfterFailure: 'No rows, because part of the analysis failed (see the red banner above). Fix the problem, then upload the files again.',
  finalizeDisabled: 'Answer all required questions and accept or reject every row first.',
  edited: 'Edited by user',
}

export const BADGE_LABELS = {
  email: 'Requested in email',
  inferred: 'AI-inferred',
  user_answer: 'From your answer',
  spec: 'From spec sheet',
  needs_input: COPY.needsInput,
  not_found: COPY.notFound,
  edited: COPY.edited,
}

export const EVIDENCE_LABELS = {
  email: 'Email',
  artwork: 'Artwork text',
  spec: 'Spec sheet',
  user_answer: 'Your answer',
  rule: 'Rule (calculated in code)',
  vision: 'Image check (AI vision)',
}

export const QUESTION_KIND_LABELS = {
  missing_info: 'Missing info',
  conflict: 'Conflict',
  confirm_inference: 'Please confirm',
}

export const VERIFY_LABELS = {
  applied: 'Applied ✓',
  not_applied: 'Not applied ✗',
  partially_applied: 'Partial ◐',
  cannot_verify: "Can't verify ?",
}

export const HIGH_CONFIDENCE = 0.85
