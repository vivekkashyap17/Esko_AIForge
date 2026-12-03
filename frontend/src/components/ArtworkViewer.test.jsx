import { fireEvent, render, screen } from '@testing-library/react'
import ArtworkViewer, { bboxToPx, computeScale } from './ArtworkViewer'
import { fitFactor, spreadPins, unionBBox, zoomForBox } from '../utils/geometry'
import artwork from '../mocks/artwork.json'
import brief from '../mocks/brief.json'
import demo from '../test/fixtures/demo_brief.json'
import demoArt from '../test/fixtures/demo_artwork.json'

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

// The REAL sample dieline from the P5 backend: 1292.18 × 1081.39 pt rendered at 2693 × 2253 px.
describe('scale maths on the real sample page', () => {
  const real = demoArt.pages[0]
  it('scale = image_width / page.width ≈ 150 dpi / 72', () => {
    expect(computeScale(real)).toBeCloseTo(2693 / 1292.18115234375, 10)
    expect(computeScale(real)).toBeCloseTo(150 / 72, 2)
  })

  it('R1 net-weight bbox lands on the right image pixels', () => {
    const r1 = demo.rows.find((r) => r.id === 'R1').bboxes[0]
    const s = 2693 / 1292.18115234375
    const px = bboxToPx(r1, real)
    expect(px.x).toBeCloseTo(r1.x0 * s, 6)
    expect(px.y).toBeCloseTo(r1.y0 * s, 6)
    expect(px.x + px.w).toBeLessThanOrEqual(real.image_width)
    expect(px.y + px.h).toBeLessThanOrEqual(real.image_height)
  })

  it('every real row and do-not-change bbox stays inside the page image', () => {
    const boxes = [...demo.rows.flatMap((r) => r.bboxes), ...demo.do_not_change.map((d) => d.bbox).filter(Boolean)]
    expect(boxes.length).toBeGreaterThan(20)
    for (const b of boxes) {
      const px = bboxToPx(b, real)
      expect(px.x).toBeGreaterThanOrEqual(0)
      expect(px.y).toBeGreaterThanOrEqual(0)
      expect(px.x + px.w).toBeLessThanOrEqual(real.image_width + 0.5)
      expect(px.y + px.h).toBeLessThanOrEqual(real.image_height + 0.5)
    }
  })

  it('viewer draws one numbered pin per real row in image pixel space', () => {
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(600)
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(500)
    render(<ArtworkViewer pages={demoArt.pages} rows={demo.rows} doNotChange={demo.do_not_change} onSelectRow={vi.fn()} imageUrlFor={() => '/p.png'} />)
    expect(document.querySelector('svg[aria-label="Pins"]').getAttribute('viewBox')).toBe('0 0 2693 2253')
    expect(document.querySelectorAll('g[data-pin]')).toHaveLength(demo.rows.length)
    expect(document.querySelector('g[data-pin="R9"] text').textContent).toBe('9')
    vi.restoreAllMocks()
  })
})

// BUG-09: on the real demo, R6/R7 (Nutrition Facts top) and R2/R3 (ingredients) have box corners a few
// image px apart, so at the default "Fit page" zoom pin 6 was drawn under pin 7.
describe('pins never overlap (BUG-09)', () => {
  const circles = () => [...document.querySelectorAll('g[data-pin] circle:not(.pin-pulse)')].map((c) => ({
    id: c.closest('g').dataset.pin, x: Number(c.getAttribute('cx')), y: Number(c.getAttribute('cy')), r: Number(c.getAttribute('r')),
  }))
  const overlaps = (cs) => cs.flatMap((a, i) => cs.slice(i + 1)
    .filter((b) => Math.hypot(a.x - b.x, a.y - b.y) < a.r + b.r).map((b) => `${a.id}/${b.id}`))
  afterEach(() => vi.restoreAllMocks())

  // Review page at 1366×768: the artwork panel is about 614 × 650 CSS px.
  for (const [w, h] of [[614, 650], [600, 500], [1000, 800]]) {
    it(`real demo at fit zoom in a ${w}×${h} panel: every pin visible`, () => {
      vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(w)
      vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(h)
      render(<ArtworkViewer pages={demoArt.pages} rows={demo.rows} onSelectRow={vi.fn()} imageUrlFor={() => '/p.png'} />)
      const cs = circles()
      expect(cs).toHaveLength(demo.rows.length)
      expect(overlaps(cs)).toEqual([])
    })
  }

  it('selecting a row zooms in: pins stay apart and go back onto their own box corners', () => {
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(614)
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(650)
    const props = { pages: demoArt.pages, rows: demo.rows, onSelectRow: vi.fn(), imageUrlFor: () => '/p.png' }
    const { rerender } = render(<ArtworkViewer {...props} />)
    const corner = (id) => bboxToPx(demo.rows.find((r) => r.id === id).bboxes[0], demoArt.pages[0])
    const offCorner = (id) => { const c = circles().find((x) => x.id === id); const k = corner(id); return Math.hypot(c.x - k.x, c.y - k.y) }
    expect(offCorner('R6') + offCorner('R7')).toBeGreaterThan(1) // fit zoom: one of the pair had to move aside
    rerender(<ArtworkViewer {...props} selectedRowId="R6" />)
    expect(overlaps(circles())).toEqual([])
    expect(offCorner('R6')).toBeLessThan(1e-6) // zoomed in: enough room, both back on their corners
    expect(offCorner('R7')).toBeLessThan(1e-6)
    const drawn = [...document.querySelectorAll('g[data-pin]')].map((g) => g.dataset.pin)
    expect(drawn.at(-1)).toBe('R6') // selected pin drawn on top
  })

  it('two rows on the exact same spot get two separate pins (mock data)', () => {
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(600)
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(500)
    const bb = { page: 0, x0: 100, y0: 100, x1: 160, y1: 110 }
    const rows = ['R1', 'R2', 'R3'].map((id) => ({ ...brief.rows[0], id, bboxes: [bb] }))
    render(<ArtworkViewer pages={artwork.pages} rows={rows} onSelectRow={vi.fn()} imageUrlFor={() => '/p.png'} />)
    expect(overlaps(circles())).toEqual([])
  })
})

describe('spreadPins', () => {
  const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y)
  it('pins already far enough apart stay exactly on their anchors', () => {
    const anchors = [{ x: 0, y: 0 }, { x: 100, y: 0 }, { x: 0, y: 100 }]
    expect(spreadPins(anchors, 50)).toEqual(anchors)
  })
  it('close or identical anchors are pushed at least minDist apart, left of the anchor first', () => {
    const out = spreadPins([{ x: 200, y: 200 }, { x: 200, y: 210 }, { x: 200, y: 200 }], 40)
    expect(out[0]).toEqual({ x: 200, y: 200 })
    expect(out[1]).toEqual({ x: 160, y: 210 })
    for (let i = 0; i < out.length; i += 1) for (let j = i + 1; j < out.length; j += 1) expect(dist(out[i], out[j])).toBeGreaterThanOrEqual(40)
  })
  it('stays inside the bounds and is deterministic', () => {
    const anchors = [{ x: 0, y: 0 }, { x: 0, y: 0 }, { x: 5, y: 0 }]
    const a = spreadPins(anchors, 30, { w: 500, h: 500 })
    expect(a.every((p) => p.x >= 0 && p.y >= 0)).toBe(true)
    expect(spreadPins(anchors, 30, { w: 500, h: 500 })).toEqual(a)
  })
})
