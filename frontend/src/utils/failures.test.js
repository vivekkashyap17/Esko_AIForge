// BUG-19: with a real AI model, a busy provider (Gemini 503) made a pipeline step fail and the Review page
// showed the raw error ("inferring failed: LLMUnavailable: gemini call failed: 503 UNAVAILABLE. {'error': …}").
import { describeFailure } from './failures'

const GEMINI_503 = "inferring failed: LLMUnavailable: gemini call failed: 503 UNAVAILABLE. {'error': {'code': 503, "
  + "'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. "
  + "Please try again later.', 'status': 'UNAVAILABLE'}}"

describe('describeFailure (BUG-19)', () => {
  it('names the step in plain words and says the AI service was busy, without the raw JSON', () => {
    const f = describeFailure(GEMINI_503)
    expect(f.text).toBe("Finding hidden impacts didn't run: the AI service (gemini) was busy (HTTP 503).")
    expect(f.text).not.toMatch(/\{|UNAVAILABLE|LLMUnavailable/)
    expect(f.retry).toBe(true)
    expect(f.detail).toBe(GEMINI_503)
  })

  it('quota / rate limit (429, RESOURCE_EXHAUSTED) → usage limit, worth retrying later', () => {
    const f = describeFailure('reading_email failed: LLMUnavailable: gemini call failed: 429 RESOURCE_EXHAUSTED. quota')
    expect(f.text).toBe("Understanding the email didn't run: the AI usage limit was reached (HTTP 429). Wait a minute.")
    expect(f.retry).toBe(true)
  })

  it('no key / no model name → a setup problem, retrying does not help', () => {
    const k = describeFailure('reading_email failed: LLMUnavailable: no API key for LLM_PROVIDER=anthropic')
    expect(k.text).toBe("Understanding the email didn't run: no AI key is set on the server (LLM_PROVIDER=anthropic). "
      + 'Add the key to .env, or set MOCK_AI=1, and restart the backend.')
    expect(k.retry).toBe(false)
    const m = describeFailure('reading_email failed: LLMUnavailable: GEMINI_MODEL is not set')
    expect(m.text).toMatch(/GEMINI_MODEL is not set in \.env/)
    expect(m.retry).toBe(false)
  })

  it('a model name the key cannot use (404) → setup problem', () => {
    const f = describeFailure("locating failed: LLMUnavailable: gemini call failed: 404 NOT_FOUND. {'error': {'message': "
      + "'This model models/gemini-2.5-flash is no longer available to new users.'}}")
    expect(f.text).toBe("Locating the changes didn't run: the AI model in GEMINI_MODEL / ANTHROPIC_MODEL is not available to this key.")
    expect(f.retry).toBe(false)
  })

  it('network trouble → unreachable, retry; anything else → the original message, minus the Python type', () => {
    expect(describeFailure('inferring failed: LLMUnavailable: gemini call failed: ConnectError: [Errno -3] name resolution').text)
      .toBe("Finding hidden impacts didn't run: the AI service could not be reached.")
    const other = describeFailure('ripple failed: ValueError: bad weight "4800 kg"')
    expect(other.text).toBe("Applying the rules didn't run: bad weight \"4800 kg\"")
    expect(other.retry).toBe(true)
  })

  it('an unknown step name is shown as is', () => {
    expect(describeFailure('new_step failed: KeyError: x').text).toBe("new_step didn't run: x")
  })
})
