import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import RowEditor from './RowEditor'

const row = { id: 'R2', current_value: 'Vegetable Oil', new_value: 'Sunflower Oil', user_note: null }

function setup(over = {}) {
  const onSave = vi.fn()
  render(<RowEditor row={{ ...row, ...over }} onSave={onSave} onCancel={vi.fn()} />)
  return onSave
}

describe('RowEditor', () => {
  it('saves the trimmed value and note', async () => {
    const onSave = setup()
    await userEvent.clear(screen.getByLabelText('New value'))
    await userEvent.type(screen.getByLabelText('New value'), '  High oleic sunflower oil ')
    await userEvent.type(screen.getByLabelText('Note'), ' check with R&D ')
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))
    expect(onSave).toHaveBeenCalledWith({ new_value: 'High oleic sunflower oil', user_note: 'check with R&D' })
  })

  it('no note before and none typed → user_note is not sent', async () => {
    const onSave = setup()
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))
    expect(onSave).toHaveBeenCalledWith({ new_value: 'Sunflower Oil' })
  })

  // P8: the old code sent `user_note: undefined`, which JSON drops, so a cleared note stayed on the row
  // (and in the PDF / agency email "Note:" line).
  it('clearing an existing note sends an empty note so the backend removes it', async () => {
    const onSave = setup({ user_note: 'QA edit' })
    await userEvent.clear(screen.getByLabelText('Note'))
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))
    expect(onSave).toHaveBeenCalledWith({ new_value: 'Sunflower Oil', user_note: '' })
  })

  it('a blank value cannot be saved (the exports would read it as "remove this text")', async () => {
    const onSave = setup()
    await userEvent.clear(screen.getByLabelText('New value'))
    await userEvent.type(screen.getByLabelText('New value'), '   ')
    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled()
    await userEvent.keyboard('{Control>}{Enter}{/Control}')
    expect(onSave).not.toHaveBeenCalled()
  })
})
