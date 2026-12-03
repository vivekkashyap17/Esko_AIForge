import { render, screen } from '@testing-library/react'
import ServerNotice, { MOCK_AI_HINT, NO_KEY_HINT, serverNotice } from './ServerNotice'
import { mockApi } from '../mockApi'
import { ApiError, SERVER_DOWN } from '../utils/errors'

describe('serverNotice (GET /api/health)', () => {
  it('no key and no MOCK_AI → amber hint to add a key, or to run offline with MOCK_AI=1', () => {
    expect(serverNotice({ ok: true, mock_ai: false, llm_key: false })).toEqual({ tone: 'warn', text: NO_KEY_HINT })
    expect(NO_KEY_HINT).toMatch(/LLM_PROVIDER=gemini \+ GEMINI_API_KEY \+ GEMINI_MODEL/)
    expect(NO_KEY_HINT).toMatch(/set MOCK_AI=1 in \.env to run the sample demo offline/)
  })
  it('MOCK_AI=1 → grey "offline AI" note; a real key → nothing', () => {
    expect(serverNotice({ ok: true, mock_ai: true, llm_key: false })).toEqual({ tone: 'info', text: MOCK_AI_HINT })
    expect(serverNotice({ ok: true, mock_ai: false, llm_key: true })).toBeNull()
  })
  it('backend down → red; other errors (old backend without /health) → nothing', () => {
    expect(serverNotice(null, new ApiError(0, SERVER_DOWN))).toEqual({ tone: 'bad', text: SERVER_DOWN })
    expect(serverNotice(null, new ApiError(404, 'Not Found'))).toBeNull()
  })
})

describe('<ServerNotice>', () => {
  afterEach(() => {
    mockApi.mode = 'mock'
    vi.restoreAllMocks()
  })

  it('mock UI mode shows nothing (the header already says "Mock data")', () => {
    const { container } = render(<ServerNotice />)
    expect(container).toBeEmptyDOMElement()
  })

  it('live mode with no key shows the hint', async () => {
    mockApi.mode = 'live'
    vi.spyOn(mockApi, 'health').mockResolvedValue({ ok: true, mock_ai: false, llm_key: false })
    render(<ServerNotice />)
    expect(await screen.findByRole('status')).toHaveTextContent('No AI key on the server')
  })

  it('live mode with the backend down shows the error and a retry', async () => {
    mockApi.mode = 'live'
    vi.spyOn(mockApi, 'health').mockRejectedValue(new ApiError(0, SERVER_DOWN))
    render(<ServerNotice />)
    expect(await screen.findByRole('alert')).toHaveTextContent("Can't reach the RevBrief server")
    expect(screen.getByRole('button', { name: /Check again/ })).toBeInTheDocument()
  })
})
