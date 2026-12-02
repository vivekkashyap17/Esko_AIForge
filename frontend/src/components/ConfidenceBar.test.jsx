import { render, screen } from '@testing-library/react'
import ConfidenceBar, { confidenceLevel } from './ConfidenceBar'

describe('confidenceLevel', () => {
  it.each([
    [0, 'low'], [0.35, 'low'], [0.49, 'low'],
    [0.5, 'medium'], [0.7, 'medium'], [0.79, 'medium'],
    [0.8, 'high'], [0.85, 'high'], [1, 'high'],
  ])('%s → %s (red < 0.5, amber < 0.8, green ≥ 0.8)', (v, level) => {
    expect(confidenceLevel(v)).toBe(level)
  })

  it('bad input counts as 0 → low', () => {
    expect(confidenceLevel(undefined)).toBe('low')
    expect(confidenceLevel('abc')).toBe('low')
  })
})

describe('ConfidenceBar', () => {
  it.each([[0.35, '#C62828'], [0.7, '#E69500'], [0.97, '#2E7D32']])('%s uses colour %s', (v, color) => {
    render(<ConfidenceBar value={v} />)
    expect(screen.getByTestId('confidence-fill')).toHaveStyle({ backgroundColor: color, width: `${Math.round(v * 100)}%` })
  })

  it('shows the percentage and exposes it as a meter', () => {
    render(<ConfidenceBar value={0.855} />)
    expect(screen.getByText('86%')).toBeInTheDocument()
    expect(screen.getByRole('meter')).toHaveAttribute('aria-valuenow', '86')
  })

  it('clamps values outside 0–1', () => {
    const { rerender } = render(<ConfidenceBar value={1.7} />)
    expect(screen.getByRole('meter')).toHaveAttribute('aria-valuenow', '100')
    rerender(<ConfidenceBar value={-3} />)
    expect(screen.getByRole('meter')).toHaveAttribute('aria-valuenow', '0')
  })
})
