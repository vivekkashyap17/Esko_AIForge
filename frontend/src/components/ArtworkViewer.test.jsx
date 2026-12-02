import { fireEvent, render, screen } from '@testing-library/react'
import ArtworkViewer, { bboxToPx, computeScale } from './ArtworkViewer'
import { fitFactor, unionBBox, zoomForBox } from '../utils/geometry'
import artwork from '../mocks/artwork.json'
import brief from '../mocks/brief.json'

const page = artwork.pages[0] // 1224 × 792 pt rendered at 2550 × 1650 px (150 dpi)

describe('scale maths', () => {
  it('scale = image_width / page.width', () => {
    expect(computeScale(page)).toBeCloseTo(2550 / 1224, 10)
    expect(computeScale({ width: 612, image_width: 1275 })).toBeCloseTo(150 / 72, 10)
  })

  it('maps a PDF-point bbox to image pixels', () => {
    const s = 2550 / 1224
    const px = bboxToPx({ page: 0, x0: 220, y0: 740, x1: 440, y1: 756 }, page)
    expect(px.x).toBeCloseTo(220 * s)
    expect(px.y).toBeCloseTo(740 * s)
    expect(px.w).toBeCloseTo(220 * s)
    expect(px.h).toBeCloseTo(16 * s)
  })

  it('page corners map to image corners', () => {
    const px = bboxToPx({ page: 0, x0: 0, y0: 0, x1: page.width, y1: page.height }, page)
    expect(px.x).toBe(0)
    expect(px.y).toBe(0)
    expect(px.w).toBeCloseTo(page.image_width, 6)
    expect(px.h).toBeCloseTo(page.image_height, 6)
  })

  it('missing / zero-width page → scale 1 (no division by zero)', () => {
    expect(computeScale(null)).toBe(1)
    expect(computeScale({ width: 0, image_width: 100 })).toBe(1)
  })

  it('inverted bbox never gives a negative size', () => {
    const px = bboxToPx({ page: 0, x0: 50, y0: 50, x1: 10, y1: 10 }, page)
    expect(px.w).toBe(0)
    expect(px.h).toBe(0)
  })

  it('fitFactor fits the whole image; zoomForBox clamps to [1, 3.5]', () => {
    const vp = { w: 600, h: 500 }
    const fit = fitFactor(page, vp)
    expect(fit).toBeCloseTo(Math.min(600 / 2550, 500 / 1650))
    expect(zoomForBox({ w: 5, h: 5 }, vp, fit)).toBe(3.5)
    expect(zoomForBox({ w: 2550, h: 1650 }, vp, fit)).toBe(1)
    expect(fitFactor(page, { w: 0, h: 0 })).toBe(0)
  })

  it('unionBBox spans all boxes', () => {
    expect(unionBBox([{ page: 0, x0: 1, y0: 5, x1: 3, y1: 6 }, { page: 0, x0: 2, y0: 1, x1: 9, y1: 4 }]))
      .toEqual({ page: 0, x0: 1, y0: 1, x1: 9, y1: 6 })
    expect(unionBBox([])).toBeNull()
  })
})

describe('ArtworkViewer', () => {
  function renderViewer(props = {}) {
    // jsdom has no layout: give the scroll box a size so the overlay renders.
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(600)
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(500)
    const onSelectRow = vi.fn()
    render(<ArtworkViewer pages={artwork.pages} rows={brief.rows} doNotChange={brief.do_not_change} onSelectRow={onSelectRow}
      imageUrlFor={() => '/page.png'} {...props} />)
    return { onSelectRow }
  }
  afterEach(() => vi.restoreAllMocks())

  it('draws one pin per row bbox, numbered from the row id', () => {
    renderViewer()
    const expected = brief.rows.reduce((n, r) => n + r.bboxes.length, 0)
    expect(document.querySelectorAll('g[data-pin]')).toHaveLength(expected)
    expect(document.querySelector('g[data-pin="R10"] text').textContent).toBe('10')
    expect(screen.getByTestId('artwork-viewer')).toHaveAttribute('data-scale', String(2550 / 1224))
  })

  it('overlay uses the page image pixel space as viewBox', () => {
    renderViewer()
    expect(document.querySelector('svg[aria-label="Pins"]').getAttribute('viewBox')).toBe('0 0 2550 1650')
    const rect = document.querySelector('g[data-pin="R1"] rect')
    expect(Number(rect.getAttribute('x'))).toBeCloseTo(220 * (2550 / 1224))
  })

  it('click a pin → onSelectRow(row id); selected pin is marked and pulses', () => {
    const { onSelectRow } = renderViewer({ selectedRowId: 'R10' })
    fireEvent.click(document.querySelector('g[data-pin="R6"]'))
    expect(onSelectRow).toHaveBeenCalledWith('R6')
    expect(document.querySelector('g[data-pin="R10"]')).toHaveAttribute('data-selected', 'true')
    expect(document.querySelector('g[data-pin="R10"] .pin-pulse')).not.toBeNull()
  })

  it('do-not-change boxes only when showDnc; rows without bbox are listed', () => {
    renderViewer()
    expect(document.querySelectorAll('g[data-dnc-pin]')).toHaveLength(0)
    expect(screen.getByText('No location on artwork: R12')).toBeInTheDocument()
  })

  it('showDnc draws a dashed box per do-not-change item', () => {
    renderViewer({ showDnc: true })
    expect(document.querySelectorAll('g[data-dnc-pin]')).toHaveLength(brief.do_not_change.length)
  })
})
