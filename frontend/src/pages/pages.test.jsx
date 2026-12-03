// P6a gate in jsdom: every page renders on mock data with no console errors.
// (The real-browser version of this check is `npm run smoke`.)
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { AppRoutes } from '../App'
import { BriefProvider } from '../context/BriefContext'
import { mockApi, resetMockDb, setMockLatency } from '../mockApi'

let errors
beforeEach(() => {
  setMockLatency(0)
  resetMockDb()
  errors = []
  vi.spyOn(console, 'error').mockImplementation((...a) => errors.push(a.map(String).join(' ')))
  vi.spyOn(console, 'warn').mockImplementation((...a) => errors.push(`warn: ${a.map(String).join(' ')}`))
})
afterEach(() => {
  vi.restoreAllMocks()
  expect(errors).toEqual([])
})

async function analyzedJob() {
  const { job_id: id } = await mockApi.startDemo()
  await mockApi.analyze(id)
  return id
}

const renderAt = (path) => render(
  <MemoryRouter initialEntries={[path]}>
    <BriefProvider><AppRoutes /></BriefProvider>
  </MemoryRouter>,
)

describe('every page renders with mocks, no console errors', () => {
  it('Upload', async () => {
    renderAt('/')
    expect(screen.getByRole('heading', { name: /Turn a change email/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Try with sample files/ })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Generate brief' }))
    expect(screen.getByText('Please add the current artwork PDF.')).toBeInTheDocument()
  })

  it('Analyzing', async () => {
    const { job_id: id } = await mockApi.startDemo()
    renderAt(`/jobs/${id}/analyzing`)
    expect(screen.getByRole('heading', { name: 'Analyzing…' })).toBeInTheDocument()
    expect(screen.getAllByRole('listitem')).toHaveLength(6)
    // analysis finishes → facts → auto-navigates to Review
    expect(await screen.findByRole('heading', { name: 'Brief ready' })).toBeInTheDocument()
    expect(screen.getByText('requested changes found')).toBeInTheDocument()
    expect(await screen.findByRole('table', { name: 'Revision brief' }, { timeout: 4000 })).toBeInTheDocument()
  })

  it('Review', async () => {
    const id = await analyzedJob()
    renderAt(`/jobs/${id}/review`)
    expect(await screen.findByRole('table', { name: 'Revision brief' })).toBeInTheDocument()
    expect(document.querySelectorAll('tbody[data-row-id]')).toHaveLength(12)
    expect(screen.getByText('4 questions need your answer')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Finalize brief' })).toBeDisabled()
    expect(screen.getByText('Do NOT change (6 items)')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Answer' }))
    expect(screen.getByRole('dialog', { name: 'Questions' })).toBeInTheDocument()
    expect(screen.getAllByText('Why we ask:')).toHaveLength(5)
  })

  it('Export', async () => {
    const id = await analyzedJob()
    renderAt(`/jobs/${id}/export`)
    expect(await screen.findByRole('heading', { name: 'Export the brief' })).toBeInTheDocument()
    for (const t of ['Brief PDF', 'Brief Excel', 'Annotated artwork PDF', 'JSON']) expect(screen.getByRole('button', { name: `Download ${t}` })).toBeInTheDocument()
    expect(await screen.findByDisplayValue(/Hi team/)).toBeInTheDocument()
  })

  it('Verify', async () => {
    const id = await analyzedJob()
    renderAt(`/jobs/${id}/verify`)
    expect(await screen.findByRole('heading', { name: 'Verify the revised artwork' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Check revision' }))
    expect(screen.getByText('Please add the revised artwork PDF.')).toBeInTheDocument()
  })

  it('unknown job shows an error, not a blank page', async () => {
    renderAt('/jobs/nope/review')
    expect(await screen.findByRole('alert')).toHaveTextContent('Job nope not found')
  })

  it('job not analyzed yet → "not ready" with a Run analysis link', async () => {
    const { job_id: id } = await mockApi.startDemo()
    renderAt(`/jobs/${id}/export`)
    expect(await screen.findByText('This brief is not ready yet')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Run analysis' })).toHaveAttribute('href', `/jobs/${id}/analyzing`)
  })

  it('unknown route', () => {
    renderAt('/nope')
    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
  })
})

describe('P6b: real-API behaviour', () => {
  it('Analyzing an already-analysed job loads the brief and never re-runs (decisions survive)', async () => {
    const id = await analyzedJob()
    await mockApi.patchRow(id, 'R2', { status: 'accepted' })
    const analyze = vi.spyOn(mockApi, 'analyze')
    renderAt(`/jobs/${id}/analyzing`)
    expect(await screen.findByRole('heading', { name: 'Brief ready' })).toBeInTheDocument()
    expect(await screen.findByRole('table', { name: 'Revision brief' }, { timeout: 4000 })).toBeInTheDocument()
    expect(analyze).not.toHaveBeenCalled()
    expect(document.querySelector('tbody[data-row-id="R2"]')).toHaveAttribute('data-status', 'accepted')
  })

  it('Analyzing a run that is already going (refresh / 2nd tab) follows it instead of starting another', async () => {
    const { job_id: id } = await mockApi.startDemo()
    setMockLatency(0.15)
    const running = mockApi.analyze(id) // started "elsewhere"
    await new Promise((r) => setTimeout(r, 120))
    const analyze = vi.spyOn(mockApi, 'analyze')
    renderAt(`/jobs/${id}/analyzing`)
    expect(await screen.findByText(/already running, so we are following it/)).toBeInTheDocument()
    await running
    expect(await screen.findByRole('table', { name: 'Revision brief' }, { timeout: 6000 })).toBeInTheDocument()
    expect(analyze).not.toHaveBeenCalled()
  }, 10_000)

  it('after a row edit the warnings banner is re-read from the server', async () => {
    const id = await analyzedJob()
    renderAt(`/jobs/${id}/review`)
    await screen.findByRole('table', { name: 'Revision brief' })
    const real = mockApi.getBrief.bind(mockApi)
    vi.spyOn(mockApi, 'getBrief').mockImplementation(async (j) => ({ ...(await real(j)), warnings: ['Fresh warning from the server'] }))
    const row = document.querySelector('tbody[data-row-id="R2"]')
    await userEvent.click(within(row).getByRole('button', { name: 'Accept' }))
    expect(await screen.findByText('Fresh warning from the server')).toBeInTheDocument()
  })

  it('a failed pipeline step is shown in red above the normal warnings', async () => {
    const id = await analyzedJob()
    const real = mockApi.getBrief.bind(mockApi)
    vi.spyOn(mockApi, 'getBrief').mockImplementation(async (j) => {
      const b = await real(j)
      return { ...b, warnings: ['Not print-ready: barcode pending', 'reading_email failed: LLMUnavailable: no API key'] }
    })
    renderAt(`/jobs/${id}/review`)
    const failed = await screen.findByRole('alert', { name: 'Failed analysis steps' })
    expect(failed).toHaveTextContent("Understanding the email didn't run: no AI key is set on the server")
    expect(within(failed).queryByRole('button')).toBeNull() // a setup problem: running again would not help
    expect(screen.getByRole('status', { name: 'Warnings' })).toHaveTextContent('Not print-ready: barcode pending')
    expect(screen.getByRole('status', { name: 'Warnings' })).not.toHaveTextContent('failed:')
  })
})

describe('BUG-19: AI step failed (e.g. Gemini busy) → plain message + run the analysis again', () => {
  const BUSY = "inferring failed: LLMUnavailable: gemini call failed: 503 UNAVAILABLE. {'error': {'code': 503}}"
  const withFailure = async (id) => {
    const real = mockApi.getBrief.bind(mockApi)
    vi.spyOn(mockApi, 'getBrief').mockImplementation(async (j) => {
      const b = await real(j)
      return j === id ? { ...b, warnings: [BUSY, ...b.warnings] } : b
    })
  }

  it('Review shows the plain message, keeps the raw error under "Technical details", and offers a re-run', async () => {
    const id = await analyzedJob()
    await withFailure(id)
    renderAt(`/jobs/${id}/review`)
    const failed = await screen.findByRole('alert', { name: 'Failed analysis steps' })
    expect(failed).toHaveTextContent("Finding hidden impacts didn't run: the AI service (gemini) was busy (HTTP 503).")
    const details = within(failed).getByText('Technical details').closest('details')
    expect(details).not.toHaveAttribute('open')
    expect(details).toHaveTextContent('503 UNAVAILABLE')
    expect(within(failed).getByRole('button', { name: /^Run the analysis again/ })).toBeEnabled()
  })

  it('"Run the analysis again" re-runs this job (it does not just reload the old brief) and returns to Review', async () => {
    const id = await analyzedJob()
    await withFailure(id)
    renderAt(`/jobs/${id}/review`)
    const failed = await screen.findByRole('alert', { name: 'Failed analysis steps' })
    const analyze = vi.spyOn(mockApi, 'analyze')
    await userEvent.click(within(failed).getByRole('button', { name: /^Run the analysis again/ }))
    expect(await screen.findByRole('heading', { name: 'Brief ready' })).toBeInTheDocument()
    expect(analyze).toHaveBeenCalledTimes(1)
    expect(analyze).toHaveBeenCalledWith(id)
    expect(await screen.findByRole('table', { name: 'Revision brief' }, { timeout: 4000 })).toBeInTheDocument()
  })

  it('the button says how many decisions a re-run clears (none → no warning)', async () => {
    const id = await analyzedJob()
    const { rows } = await mockApi.getBrief(id)
    for (const r of rows) await mockApi.patchRow(id, r.id, { status: 'pending' })
    await mockApi.patchRow(id, 'R2', { status: 'accepted' })
    await withFailure(id)
    renderAt(`/jobs/${id}/review`)
    const failed = await screen.findByRole('alert', { name: 'Failed analysis steps' })
    expect(within(failed).getByRole('button', { name: 'Run the analysis again (clears your 1 decision)' })).toBeEnabled()
    await userEvent.click(within(document.querySelector('tbody[data-row-id="R2"]')).getByRole('button', { name: 'Undo accept' }))
    expect(await within(failed).findByRole('button', { name: 'Run the analysis again' })).toBeEnabled()
  })

  it('a finalized brief offers no re-run', async () => {
    const id = await analyzedJob()
    await withFailure(id)
    const real = mockApi.getBrief.getMockImplementation()
    vi.spyOn(mockApi, 'getBrief').mockImplementation(async (j) => ({ ...(await real(j)), finalized: true }))
    renderAt(`/jobs/${id}/review`)
    const failed = await screen.findByRole('alert', { name: 'Failed analysis steps' })
    expect(within(failed).queryByRole('button')).toBeNull()
  })
})
