import { render, screen } from '@testing-library/react'
import Badge, { BADGE_TYPES } from './Badge'

// DESIGN.md §2 colours and §5 wording.
const EXPECTED = {
  email: ['Requested in email', '#1565C0', '#E3F2FD'],
  inferred: ['AI-inferred', '#6A1B9A', '#F3E5F5'],
  user_answer: ['From your answer', '#00695C', '#E0F2F1'],
  spec: ['From spec sheet', '#455A64', '#ECEFF1'],
  needs_input: ['Needs your input', '#B26A00', '#FFF4E5'],
  not_found: ['Not found on artwork — please check', '#C62828', '#FDECEA'],
  edited: ['Edited by user', '#2E7D32', '#E8F5E9'],
}

describe('Badge', () => {
  it.each(Object.entries(EXPECTED))('%s → label and colours from DESIGN.md', (type, [label, fg, bg]) => {
    render(<Badge type={type} />)
    const el = screen.getByText(label)
    expect(el).toHaveAttribute('data-badge', type)
    expect(el).toHaveStyle({ color: fg, backgroundColor: bg })
  })

  it('covers every badge type the design lists', () => {
    expect(BADGE_TYPES.sort()).toEqual(Object.keys(EXPECTED).sort())
  })

  it('children override the label', () => {
    render(<Badge type="email">Email line 2</Badge>)
    expect(screen.getByText('Email line 2')).toHaveStyle({ color: '#1565C0' })
  })

  it('unknown type falls back to a neutral badge showing the type', () => {
    render(<Badge type="mystery" />)
    expect(screen.getByText('mystery')).toHaveStyle({ color: '#334155' })
  })
})
