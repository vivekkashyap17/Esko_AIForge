// Plain words for a failed pipeline step. The backend adds "<step> failed: <ExceptionType>: <message>" to
// brief.warnings (ARCHITECTURE §8); with a live model the message is often a raw provider error such as
// "gemini call failed: 503 UNAVAILABLE. {'error': …}" (BUG-19). The raw text stays available as `detail`.

// Step names from backend/app/pipeline.py (`run.step("<name>", …)`).
const STEPS = {
  parsing: 'Reading the artwork',
  reading_email: 'Understanding the email',
  locating: 'Locating the changes',
  ripple: 'Applying the rules',
  inferring: 'Finding hidden impacts',
  checking: 'Checking values against the artwork',
  questions: 'Checking for conflicts & missing info',
}

const FAILED = /^(\w+) failed: (?:(\w+): )?([\s\S]*)$/
const PROVIDER = /\b(gemini|anthropic)\b/i
const HTTP = /\b(4\d\d|5\d\d)\b/

// [test, cause (text after "didn't run: "), retry helps?]
const CAUSES = [
  [/\b(503|529)\b|UNAVAILABLE|overloaded|high demand/i, (m) => `the AI service${m.provider ? ` (${m.provider})` : ''} was busy${m.http ? ` (HTTP ${m.http})` : ''}.`, true],
  [/\b429\b|RESOURCE_EXHAUSTED|rate.?limit|quota/i, (m) => `the AI usage limit was reached${m.http ? ` (HTTP ${m.http})` : ''}. Wait a minute.`, true],
  [/no API key(?: for (LLM_PROVIDER=\w+))?/i, (m, x) => `no AI key is set on the server${x[1] ? ` (${x[1]})` : ''}. Add the key to .env, or set MOCK_AI=1, and restart the backend.`, false],
  [/GEMINI_MODEL is not set/i, () => 'GEMINI_MODEL is not set in .env. Add a model name and restart the backend.', false],
  [/\b404\b.*\bmodel|no longer available|model.*not found/i, () => 'the AI model in GEMINI_MODEL / ANTHROPIC_MODEL is not available to this key.', false],
  [/\b(401|403)\b|PERMISSION_DENIED|API key not valid|authentication/i, () => 'the AI key was refused. Check the key in .env.', false],
  [/ConnectError|ConnectionError|timed? ?out|Timeout|name resolution|Network/i, () => 'the AI service could not be reached.', true],
]

/** Pure: a failed-step warning → { text, detail, retry }. Non-matching strings are returned as they are. */
export function describeFailure(warning) {
  const m = FAILED.exec(warning || '')
  if (!m) return { text: warning, detail: warning, retry: false }
  const [, step, , message] = m
  const what = `${STEPS[step] || step} didn't run`
  const meta = { provider: PROVIDER.exec(message)?.[1]?.toLowerCase(), http: HTTP.exec(message)?.[1] }
  for (const [re, cause, retry] of CAUSES) {
    const hit = re.exec(message)
    if (hit) return { text: `${what}: ${cause(meta, hit)}`, detail: warning, retry }
  }
  return { text: `${what}: ${message}`, detail: warning, retry: true }
}
