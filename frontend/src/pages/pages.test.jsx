// P6a gate in jsdom: every page renders on mock data with no console errors.
// (The real-browser version of this check is `npm run smoke`.)
import { render, screen } from '@testing-library/react'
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
