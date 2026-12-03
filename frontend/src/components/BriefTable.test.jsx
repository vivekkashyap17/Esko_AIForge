import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import BriefTable from './BriefTable'
import brief from '../mocks/brief.json'
import demo from '../test/fixtures/demo_brief.json'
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

// Same callbacks on the REAL P5 brief (/api/demo, MOCK_AI=1): 9 rows, 11 questions.
describe('BriefTable on the real P5 brief', () => {
  const realRows = () => JSON.parse(JSON.stringify(demo.rows))
  function setupReal(props = {}) {
    const handlers = { onAccept: vi.fn(), onReject: vi.fn(), onEdit: vi.fn(), onReset: vi.fn(), onSelect: vi.fn(), onOpenQuestion: vi.fn() }
    render(<BriefTable rows={realRows()} questions={demo.questions} {...handlers} {...props} />)
    return handlers
  }

  it('renders every real row; accept / reject / edit call back with the row id', async () => {
    const h = setupReal()
    expect(document.querySelectorAll('tbody[data-row-id]')).toHaveLength(demo.rows.length)
    await userEvent.click(within(rowEl('R1')).getByRole('button', { name: 'Accept' }))
    expect(h.onAccept).toHaveBeenCalledWith('R1')
    await userEvent.click(within(rowEl('R9')).getByRole('button', { name: 'Reject' }))
    expect(h.onReject).toHaveBeenCalledWith('R9')
    await userEvent.click(within(rowEl('R4')).getByRole('button', { name: 'Edit' }))
    await userEvent.type(within(rowEl('R4')).getByLabelText('New value'), '!')
    await userEvent.click(within(rowEl('R4')).getByRole('button', { name: 'Save' }))
    expect(h.onEdit).toHaveBeenCalledWith('R4', { new_value: 'Berry good mornings start with a splash of crunch!', user_note: undefined })
  })

  it('needs-input row points to its first OPEN question', async () => {
    const h = setupReal()
    expect(within(rowEl('R6')).getByRole('button', { name: 'Accept' })).toBeDisabled()
    await userEvent.click(within(rowEl('R6')).getByTestId('needs-input'))
    expect(h.onOpenQuestion).toHaveBeenCalledWith('Q7')
  })

  it('needs-input row whose questions are all answered opens the editor instead (no dead-end link)', async () => {
    const qs = JSON.parse(JSON.stringify(demo.questions))
    qs.find((q) => q.id === 'Q5').answer = 'Keep the claim'
    qs.find((q) => q.id === 'Q11').answer = 'Email (date syrup)'
    const h = setupReal({ questions: qs })
    const cell = within(rowEl('R9')).getByTestId('needs-input')
    expect(cell).toHaveTextContent('Question answered.')
    await userEvent.click(cell)
    expect(h.onOpenQuestion).not.toHaveBeenCalled()
    expect(within(rowEl('R9')).getByLabelText('New value')).toBeInTheDocument()
  })

  it('backend markers render as tags: [EMPTY PLACEHOLDER], [REMOVE]', () => {
    const data = realRows()
    data.find((r) => r.id === 'R9').new_value = '[REMOVE]'
    data.find((r) => r.id === 'R9').needs_input = false
    setupReal({ rows: data })
    const r5 = rowEl('R5').querySelector('[data-value-tag]')
    expect(r5).toHaveTextContent('EMPTY PLACEHOLDER')
    expect(within(rowEl('R5')).getByText(/barcode pending – keep size and quiet zone/)).toBeInTheDocument()
    expect(rowEl('R9').querySelector('[data-value-tag="REMOVE"]')).not.toBeNull()
    expect(within(rowEl('R9')).getByText('remove this text from the artwork')).toBeInTheDocument()
  })

  // P8 backend (BUG-02/04 fixes): "Keep current values" / "Keep the claim" → "[NO CHANGE] keep as is".
  // A decided "keep" is not something pending, so it must not use the amber needs-input tone.
  it('[NO CHANGE] renders as a neutral tag and the row can be accepted', async () => {
    const data = realRows()
    for (const id of ['R7', 'R9']) Object.assign(data.find((r) => r.id === id), { new_value: '[NO CHANGE] keep as is', needs_input: false })
    const h = setupReal({ rows: data })
    const tag = rowEl('R7').querySelector('[data-value-tag="NO CHANGE"]')
    expect(tag).not.toBeNull()
    expect(tag.className).not.toMatch(/need-/)
    expect(tag.className).toMatch(/slate/)
    expect(within(rowEl('R7')).getByText('keep as is')).toBeInTheDocument()
    await userEvent.click(within(rowEl('R9')).getByRole('button', { name: 'Accept', exact: true }))
    expect(h.onAccept).toHaveBeenCalledWith('R9')
  })

  it('evidence popover shows the email sentence and both net-weight rules for R1', async () => {
    setupReal()
    await userEvent.click(within(rowEl('R1')).getByTestId('source-button'))
    const pop = screen.getByRole('dialog', { name: 'Evidence for R1' })
    expect(pop.querySelector('mark')).not.toBeNull()
    expect(pop.querySelectorAll('[data-evidence="rule"]')).toHaveLength(2)
    expect(within(pop).getByText(/NET WT 21.2 OZ \(1 LB 5.2 OZ\) 600g/)).toBeInTheDocument()
  })
})
