// QuestionPanel on the REAL P5 questions (src/test/fixtures/demo_brief.json, /api/demo with MOCK_AI=1).
// The backend's apply_answers() matches option text exactly, so what we send matters:
// option + details glued together ("Keep current values …: checked") became the row's new value.
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import QuestionPanel, { initialDraft, nextDraft, pendingAnswers } from './QuestionPanel'
import demo from '../test/fixtures/demo_brief.json'

const questions = () => JSON.parse(JSON.stringify(demo.questions))
const card = (id) => screen.getByRole('region', { name: `Question ${id}` })

function setup(qs = questions()) {
  const onSubmit = vi.fn().mockResolvedValue(undefined)
  render(<QuestionPanel questions={qs} onSubmit={onSubmit} onClose={vi.fn()} />)
  return { onSubmit, submit: () => userEvent.click(screen.getByRole('button', { name: 'Submit answers' })) }
}

describe('QuestionPanel (real P5 questions)', () => {
  it('one card per question with "Why we ask", kind and Blocking/Optional tags', () => {
    setup()
    expect(screen.getAllByRole('region', { name: /^Question Q/ })).toHaveLength(demo.questions.length)
    expect(screen.getAllByText('Why we ask:')).toHaveLength(demo.questions.length)
    expect(within(card('Q4')).getByText('Optional')).toBeInTheDocument()
    expect(within(card('Q5')).getByText('Conflict')).toBeInTheDocument()
    expect(within(card('Q4')).queryByText(/^Affects/)).not.toBeInTheDocument() // Q4 has no linked rows
  })

  it('a picked option is sent as its exact text', async () => {
    const { onSubmit, submit } = setup()
    await userEvent.click(within(card('Q1')).getByRole('radio', { name: 'Keep current values — R&D confirmed no change' }))
    await userEvent.click(within(card('Q8')).getByRole('radio', { name: 'Berry good mornings start with a splash of crunch!' }))
    await submit()
    expect(onSubmit).toHaveBeenCalledWith([
      { question_id: 'Q1', answer: 'Keep current values — R&D confirmed no change' },
      { question_id: 'Q8', answer: 'Berry good mornings start with a splash of crunch!' },
    ])
  })

  it('"Enter …" options need a typed value, and only the value is sent', async () => {
    const { onSubmit, submit } = setup()
    await userEvent.click(within(card('Q7')).getByRole('radio', { name: 'Enter value' }))
    const box = within(card('Q7')).getByLabelText('Answer for Q7')
    expect(box).toHaveFocus()
    expect(box).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByText('Type the value for Q7')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Submit answers' })).toBeDisabled()
    await userEvent.type(box, '9')
    await submit()
    expect(onSubmit).toHaveBeenCalledWith([{ question_id: 'Q7', answer: '9' }])
  })

  it('typing replaces a plain option; picking a plain option clears typed text', async () => {
    const { onSubmit, submit } = setup()
    const q5 = card('Q5')
    await userEvent.click(within(q5).getByRole('radio', { name: 'Keep the claim' }))
    await userEvent.type(within(q5).getByLabelText('Answer for Q5'), 'Legal says keep it')
    expect(within(q5).getByRole('radio', { name: 'Keep the claim' })).toHaveAttribute('aria-checked', 'false')
    await userEvent.click(within(card('Q6')).getByRole('radio', { name: 'Same carton' }))
    await userEvent.type(within(card('Q6')).getByLabelText('Answer for Q6'), 'x')
    await userEvent.click(within(card('Q6')).getByRole('radio', { name: 'Not sure yet' }))
    expect(within(card('Q6')).getByLabelText('Answer for Q6')).toHaveValue('')
    await submit()
    expect(onSubmit).toHaveBeenCalledWith([
      { question_id: 'Q5', answer: 'Legal says keep it' },
      { question_id: 'Q6', answer: 'Not sure yet' },
    ])
  })

  it('saved answers are shown and not re-sent', async () => {
    const qs = questions()
    qs.find((q) => q.id === 'Q9').answer = 'Yes'
    qs.find((q) => q.id === 'Q2').answer = 'oats, date syrup, sunflower oil'
    setup(qs)
    expect(within(card('Q9')).getByRole('radio', { name: 'Yes' })).toHaveAttribute('aria-checked', 'true')
    expect(within(card('Q2')).getByLabelText('Answer for Q2')).toHaveValue('oats, date syrup, sunflower oil')
    expect(screen.getByRole('button', { name: 'Submit answers' })).toBeDisabled()
  })

  it('a server error stays in the drawer', async () => {
    const onSubmit = vi.fn().mockRejectedValue(new Error('unknown question id: Q99'))
    render(<QuestionPanel questions={questions()} onSubmit={onSubmit} onClose={vi.fn()} />)
    await userEvent.click(within(card('Q9')).getByRole('radio', { name: 'Yes' }))
    await userEvent.click(screen.getByRole('button', { name: 'Submit answers' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('unknown question id: Q99')
  })
})

describe('draft helpers', () => {
  it('initialDraft: option answer → option; anything else → text', () => {
    const q = { options: ['Same position', 'Enter new order'] }
    expect(initialDraft({ ...q, answer: null })).toEqual({ option: '', text: '' })
    expect(initialDraft({ ...q, answer: 'Same position' })).toEqual({ option: 'Same position', text: '' })
    expect(initialDraft({ ...q, answer: 'oats, honey' })).toEqual({ option: '', text: 'oats, honey' })
  })

  it('nextDraft keeps one answer per card', () => {
    expect(nextDraft({ option: '', text: 'abc' }, { option: 'Yes' })).toEqual({ option: 'Yes', text: '' })
    expect(nextDraft({ option: '', text: '9' }, { option: 'Enter value' })).toEqual({ option: 'Enter value', text: '9' })
    expect(nextDraft({ option: 'Enter value', text: '9' }, { option: null })).toEqual({ option: '', text: '9' })
    expect(nextDraft({ option: 'Yes', text: '' }, { text: 'n' })).toEqual({ option: '', text: 'n' })
    expect(nextDraft({ option: 'Enter value', text: '' }, { text: '1' })).toEqual({ option: 'Enter value', text: '1' })
  })

  it('pendingAnswers skips incomplete "enter" picks', () => {
    const qs = [{ id: 'Q1', answer: null, options: ['Upload/enter values'] }]
    expect(pendingAnswers(qs, { Q1: { option: 'Upload/enter values', text: '' } })).toEqual([])
    expect(pendingAnswers(qs, { Q1: { option: 'Upload/enter values', text: 'Calories 240' } })).toEqual([{ question_id: 'Q1', answer: 'Calories 240' }])
  })
})
