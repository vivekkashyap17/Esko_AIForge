import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import BriefTable from './BriefTable'
import brief from '../mocks/brief.json'
import { COPY } from '../utils/labels'

const rows = () => JSON.parse(JSON.stringify(brief.rows))
const rowEl = (id) => document.querySelector(`tbody[data-row-id="${id}"]`)

function setup(props = {}) {
  const handlers = { onAccept: vi.fn(), onReject: vi.fn(), onEdit: vi.fn(), onReset: vi.fn(), onSelect: vi.fn(), onOpenQuestion: vi.fn() }
  render(<BriefTable rows={rows()} questions={brief.questions} {...handlers} {...props} />)
  return handlers
}

describe('BriefTable', () => {
  it('renders every row with the brief columns', () => {
    setup()
    expect(document.querySelectorAll('tbody[data-row-id]')).toHaveLength(brief.rows.length)
    for (const h of ['Element', 'Current value', 'New value', 'Location']) expect(screen.getByRole('columnheader', { name: h })).toBeInTheDocument()
    for (const h of ['Reason', 'Source', 'Confidence']) expect(screen.getByText(h)).toBeInTheDocument()
  })

  it('Accept calls onAccept with the row id', async () => {
    const h = setup()
    await userEvent.click(within(rowEl('R2')).getByRole('button', { name: 'Accept' }))
    expect(h.onAccept).toHaveBeenCalledWith('R2')
    expect(h.onSelect).not.toHaveBeenCalled()
  })

  it('Reject calls onReject with the row id', async () => {
    const h = setup()
    await userEvent.click(within(rowEl('R12')).getByRole('button', { name: 'Reject' }))
    expect(h.onReject).toHaveBeenCalledWith('R12')
  })

  it('Edit opens the inline editor and Save calls onEdit with new value + note', async () => {
    const h = setup()
    await userEvent.click(within(rowEl('R3')).getByRole('button', { name: 'Edit' }))
    const box = within(rowEl('R3')).getByLabelText('New value')
    await userEvent.clear(box)
    await userEvent.type(box, 'About 11')
    await userEvent.type(within(rowEl('R3')).getByLabelText('Note'), 'per R&D')
    await userEvent.click(within(rowEl('R3')).getByRole('button', { name: 'Save' }))
    expect(h.onEdit).toHaveBeenCalledWith('R3', { new_value: 'About 11', user_note: 'per R&D' })
    expect(within(rowEl('R3')).queryByLabelText('New value')).not.toBeInTheDocument()
  })

  it('Edit cannot save an empty value, Cancel closes the editor', async () => {
    const h = setup()
    await userEvent.click(within(rowEl('R4')).getByRole('button', { name: 'Edit' }))
    expect(within(rowEl('R4')).getByRole('button', { name: 'Save' })).toBeDisabled()
    await userEvent.click(within(rowEl('R4')).getByRole('button', { name: 'Cancel' }))
    expect(within(rowEl('R4')).queryByLabelText('New value')).not.toBeInTheDocument()
    expect(h.onEdit).not.toHaveBeenCalled()
  })

  it('an accepted row offers Undo, which calls onReset', async () => {
    const h = setup()
    const btn = within(rowEl('R1')).getByRole('button', { name: 'Undo accept' })
    expect(btn).toHaveAttribute('aria-pressed', 'true')
    await userEvent.click(btn)
    expect(h.onReset).toHaveBeenCalledWith('R1')
  })

  it('a needs-input row cannot be accepted and links to its question', async () => {
    const h = setup()
    expect(within(rowEl('R4')).getByRole('button', { name: 'Accept' })).toBeDisabled()
    await userEvent.click(within(rowEl('R4')).getByText(`${COPY.needsInput} → Q1`))
    expect(h.onOpenQuestion).toHaveBeenCalledWith('Q1')
  })

  it('accepted rows get the green left border; rejected rows are struck through', () => {
    const data = rows()
    data.find((r) => r.id === 'R2').status = 'rejected'
    setup({ rows: data })
    expect(rowEl('R1').querySelector('td')).toHaveClass('border-l-brand')
    expect(rowEl('R2').querySelectorAll('td')[1]).toHaveClass('line-through')
  })

  it('shows the not-found chip for rows not verified on the artwork', () => {
    setup()
    expect(within(rowEl('R12')).getByText(COPY.notFound)).toBeInTheDocument()
  })

  it('clicking a row selects it; the Source badge opens the evidence popover', async () => {
    const h = setup()
    await userEvent.click(within(rowEl('R5')).getByText('Ingredients – oil wording'))
    expect(h.onSelect).toHaveBeenCalledWith('R5')
    await userEvent.click(within(rowEl('R5')).getByTestId('source-button'))
    const pop = screen.getByRole('dialog', { name: 'Evidence for R5' })
    expect(within(pop).getByText('the oil is now sunflower oil only').tagName).toBe('MARK')
  })

  it('filter prop limits the rows', () => {
    setup({ filter: 'requested' })
    expect(document.querySelectorAll('tbody[data-row-id]')).toHaveLength(brief.rows.filter((r) => r.source_type === 'email').length)
  })

  it('readOnly disables every action', () => {
    setup({ readOnly: true })
    expect(within(rowEl('R2')).getByRole('button', { name: 'Accept' })).toBeDisabled()
    expect(within(rowEl('R2')).getByRole('button', { name: 'Edit' })).toBeDisabled()
    expect(within(rowEl('R2')).getByRole('button', { name: 'Reject' })).toBeDisabled()
  })

  it('no rows → the empty-state wording from DESIGN.md', () => {
    setup({ rows: [] })
    expect(screen.getByText(COPY.empty)).toBeInTheDocument()
  })
})
