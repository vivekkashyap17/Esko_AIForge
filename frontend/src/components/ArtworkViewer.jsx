// Artwork image + SVG overlay with numbered pins (W1). Boxes are PDF points; the overlay's
// viewBox is the page image in pixels, so a box maps with scale = image_width / page.width.
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { ImageOff, Maximize2, ZoomIn, ZoomOut } from 'lucide-react'
import { bboxToPx, clamp, computeScale, fitFactor, spreadPins, unionBBox, zoomForBox } from '../utils/geometry'
import { rowNumber } from '../utils/briefUtils'
import { PIN_COLORS } from '../utils/theme'

export { computeScale, bboxToPx }

const PAD = 16
const PIN_R = 11 // pin radius in screen px, whatever the zoom
const PIN_GAP = 1.15 // centre distance between two pins, in pin diameters
const ZOOM = { min: 0.5, max: 6, step: 1.25 }

export default function ArtworkViewer({
  pages = [], rows = [], doNotChange = [], selectedRowId, onSelectRow = () => {}, showDnc = false,
  onToggleDnc, selectedDncId, onSelectDnc = () => {}, imageUrlFor = (p) => p.image_url,
}) {
  const [pageNo, setPageNo] = useState(pages[0]?.page ?? 0)
  const [zoom, setZoom] = useState(1)
  const [viewport, setViewport] = useState({ w: 0, h: 0 })
  const [hover, setHover] = useState(null)
  const [imgState, setImgState] = useState({ src: null, state: 'loading' })
  const [focusTick, setFocusTick] = useState(0)
  const scrollRef = useRef(null)
  const canvasRef = useRef(null)
  const pendingCenter = useRef(null)

  const page = pages.find((p) => p.page === pageNo) ?? pages[0]
  const fit = fitFactor(page, viewport, PAD)
  const f = fit * zoom // CSS px per image px
  const src = page ? imageUrlFor(page) : null

  useLayoutEffect(() => {
    const el = scrollRef.current
    if (!el) return undefined
    const measure = () => setViewport({ w: el.clientWidth, h: el.clientHeight })
    measure()
    if (typeof ResizeObserver === 'undefined') return undefined
    const ro = new ResizeObserver(measure)
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const r = f ? PIN_R / f : 0 // pin radius in image px at the current zoom

  // Pins sit on the top-left corner of their box; pins that would touch are spread apart (BUG-09).
  // The layout uses row order only, so selecting a row never moves a pin.
  const pins = useMemo(() => {
    if (!page) return []
    const out = []
    rows.forEach((row, i) => {
      ;(row.bboxes ?? []).forEach((bb, j) => {
        if (bb.page !== page.page) return
        out.push({ key: `${row.id}-${j}`, row, label: rowNumber(row, i), px: bboxToPx(bb, page) })
      })
    })
    const bounds = { w: page.image_width, h: page.image_height }
    const centres = spreadPins(out.map((p) => p.px), 2 * r * PIN_GAP || 1, bounds)
    return out.map((p, k) => ({ ...p, cx: centres[k].x, cy: centres[k].y }))
  }, [rows, page, r])

  const sel = (p) => (p.row.id === selectedRowId ? 1 : 0)
  const drawOrder = [...pins].sort((a, b) => sel(a) - sel(b)) // selected pins drawn last (on top)

  const dncBoxes = useMemo(() => (showDnc && page
    ? doNotChange.filter((d) => d.bbox && d.bbox.page === page.page).map((d) => ({ d, px: bboxToPx(d.bbox, page) }))
    : []), [showDnc, page, doNotChange])

  const unlocated = rows.filter((r) => !r.bboxes?.length).map((r) => r.id)

  const focusOn = useCallback((bboxes) => {
    if (!bboxes?.length) return
    const box = unionBBox(bboxes.filter((b) => b.page === bboxes[0].page))
    const pg = pages.find((p) => p.page === box.page)
    if (!pg) return
    setPageNo(pg.page)
    const px = bboxToPx(box, pg)
    pendingCenter.current = { x: px.x + px.w / 2, y: px.y + px.h / 2 }
    setZoom(zoomForBox(px, viewport, fitFactor(pg, viewport, PAD)))
    setFocusTick((t) => t + 1)
  }, [pages, viewport])

  // Click a row (or pin) → the artwork zooms to its box. Only on selection change.
  useEffect(() => {
    const row = rows.find((r) => r.id === selectedRowId)
    if (row?.bboxes?.length) focusOn(row.bboxes)
  }, [selectedRowId]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const d = doNotChange.find((x) => x.id === selectedDncId)
    if (d?.bbox) focusOn([d.bbox])
  }, [selectedDncId]) // eslint-disable-line react-hooks/exhaustive-deps

  useLayoutEffect(() => {
    const c = pendingCenter.current
    const el = scrollRef.current
    if (!c || !el || !f || !canvasRef.current) return
    pendingCenter.current = null
    const left = canvasRef.current.offsetLeft + c.x * f - el.clientWidth / 2
    const top = canvasRef.current.offsetTop + c.y * f - el.clientHeight / 2
    if (typeof el.scrollTo === 'function') el.scrollTo({ left, top, behavior: 'smooth' })
  }, [focusTick, f])

  const zoomBy = (factor) => {
    const el = scrollRef.current
    const cv = canvasRef.current
    if (el && cv && f) {
      pendingCenter.current = {
        x: (el.scrollLeft + el.clientWidth / 2 - cv.offsetLeft) / f,
        y: (el.scrollTop + el.clientHeight / 2 - cv.offsetTop) / f,
      }
    }
    setZoom((z) => clamp(z * factor, ZOOM.min, ZOOM.max))
    setFocusTick((t) => t + 1)
  }

  if (!page) return <div className="flex h-full items-center justify-center text-slate-500">No artwork pages.</div>

  const imgStatus = imgState.src === src ? imgState.state : 'loading'
  return (
    <div className="flex h-full flex-col bg-slate-100" data-testid="artwork-viewer" data-scale={computeScale(page)}>
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 bg-white px-3 py-1.5 text-[13px]">
        {pages.length > 1 && (
          <div role="tablist" aria-label="Pages" className="flex gap-1">
            {pages.map((p) => (
              <button key={p.page} role="tab" aria-selected={p.page === page.page} type="button" onClick={() => { setPageNo(p.page); setZoom(1) }}
                className={`rounded px-2 py-0.5 ${p.page === page.page ? 'bg-brand text-white' : 'text-slate-600 hover:bg-slate-100'}`}>
                Page {p.page + 1}
              </button>
            ))}
          </div>
        )}
        <div className="flex items-center rounded-md border border-slate-300">
          <button type="button" aria-label="Zoom out" onClick={() => zoomBy(1 / ZOOM.step)} className="p-1 text-slate-600 hover:bg-slate-100"><ZoomOut size={15} /></button>
          <span className="w-12 text-center text-xs tabular-nums text-slate-600" title="Zoom (100% = whole page)">{Math.round(zoom * 100)}%</span>
          <button type="button" aria-label="Zoom in" onClick={() => zoomBy(ZOOM.step)} className="p-1 text-slate-600 hover:bg-slate-100"><ZoomIn size={15} /></button>
        </div>
        <button type="button" onClick={() => { pendingCenter.current = { x: page.image_width / 2, y: page.image_height / 2 }; setZoom(1); setFocusTick((t) => t + 1) }}
          className="flex items-center gap-1 rounded-md border border-slate-300 px-2 py-0.5 text-xs text-slate-600 hover:bg-slate-100">
          <Maximize2 size={13} aria-hidden /> Fit page
        </button>
        <label className="ml-auto flex cursor-pointer items-center gap-1.5 text-xs text-slate-600">
          <input type="checkbox" checked={showDnc} onChange={(e) => onToggleDnc?.(e.target.checked)} className="h-3.5 w-3.5 accent-brand" />
          Show do-not-change
        </label>
      </div>

      <div ref={scrollRef} className="relative min-h-0 flex-1 overflow-auto [scrollbar-gutter:stable]">
        <div className="box-border flex min-h-full min-w-full w-max" style={{ padding: PAD }}>
          <div ref={canvasRef} className="relative m-auto bg-white shadow-sm" style={{ width: page.image_width * f, height: page.image_height * f }}>
            {src && (
              <img key={src} src={src} alt={`Artwork page ${page.page + 1}`} draggable={false}
                onLoad={() => setImgState({ src, state: 'ok' })} onError={() => setImgState({ src, state: 'error' })}
                className="block h-full w-full select-none" />
            )}
            {imgStatus === 'error' && (
              <div className="absolute inset-0 flex flex-col items-center justify-center gap-1 text-slate-500">
                <ImageOff size={24} aria-hidden /> Artwork image could not be loaded.
              </div>
            )}
            {f > 0 && (
              <svg className="absolute inset-0 h-full w-full" viewBox={`0 0 ${page.image_width} ${page.image_height}`} style={{ pointerEvents: 'none' }} aria-label="Pins">
                {dncBoxes.map(({ d, px }) => {
                  const sel = d.id === selectedDncId
                  return (
                    <g key={d.id} data-dnc-pin={d.id} style={{ pointerEvents: 'auto', cursor: 'pointer' }} onClick={() => onSelectDnc(d.id)}
                      onMouseEnter={() => setHover({ x: px.x + px.w / 2, y: px.y, title: `${d.id} · Do NOT change: ${d.element}`, body: d.current_value })}
                      onMouseLeave={() => setHover(null)}>
                      <rect x={px.x} y={px.y} width={px.w} height={px.h} fill={PIN_COLORS.dnc} fillOpacity={sel ? 0.14 : 0.05}
                        stroke={PIN_COLORS.dnc} strokeWidth={sel ? 2.5 : 1.5} strokeDasharray="6 4" vectorEffect="non-scaling-stroke" />
                      <text x={px.x + px.w} y={px.y - r * 0.4} textAnchor="end" fontSize={r * 1.1} fontWeight="600" fill={PIN_COLORS.dnc}>{d.id}</text>
                    </g>
                  )
                })}
                {drawOrder.map(({ key, row, label, px, cx, cy }) => {
                  const sel = row.id === selectedRowId
                  const color = PIN_COLORS[row.status] ?? PIN_COLORS.pending
                  return (
                    <g key={key} data-pin={row.id} data-selected={sel} role="button" tabIndex={0} aria-label={`${row.id}: ${row.element}`}
                      style={{ pointerEvents: 'auto', cursor: 'pointer' }} opacity={row.status === 'rejected' ? 0.6 : 1}
                      onClick={() => onSelectRow(row.id)}
                      onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && onSelectRow(row.id)}
                      onMouseEnter={() => setHover({ x: cx, y: cy, title: `${row.id} · ${row.element}`, body: `${row.current_value ?? '—'} → ${row.new_value ?? 'Needs your input'}` })}
                      onMouseLeave={() => setHover(null)}>
                      <rect x={px.x} y={px.y} width={px.w} height={px.h} fill={color} fillOpacity={sel ? 0.14 : 0.04}
                        stroke={color} strokeWidth={sel ? 2.5 : 1.25} vectorEffect="non-scaling-stroke" />
                      {sel && <circle cx={cx} cy={cy} r={r} fill={color} className="pin-pulse" />}
                      <circle cx={cx} cy={cy} r={r} fill={color} stroke="#fff" strokeWidth={r * 0.18} />
                      <text x={cx} y={cy} textAnchor="middle" dominantBaseline="central" fontSize={r * (label.length > 1 ? 0.95 : 1.1)} fontWeight="700" fill="#fff">{label}</text>
                    </g>
                  )
                })}
              </svg>
            )}
            {hover && f > 0 && (
              <div role="tooltip" className="pointer-events-none absolute z-20 w-max max-w-[280px] rounded-md bg-slate-900 px-2 py-1 text-xs text-white shadow-lg"
                style={{ left: hover.x * f, top: hover.y * f, transform: hover.y * f < 70 ? 'translate(-50%, 18px)' : 'translate(-50%, calc(-100% - 16px))' }}>
                <p className="font-semibold">{hover.title}</p>
                <p className="text-slate-300">{hover.body}</p>
              </div>
            )}
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-slate-200 bg-white px-3 py-1.5 text-[11px] text-slate-500">
        <Legend color={PIN_COLORS.pending} label="To decide" />
        <Legend color={PIN_COLORS.accepted} label="Accepted / edited" />
        <Legend color={PIN_COLORS.rejected} label="Rejected" />
        <span className="flex items-center gap-1"><span className="inline-block h-2.5 w-3.5 border border-dashed border-brand" /> Do not change</span>
        {unlocated.length > 0 && <span className="ml-auto text-bad-fg">No location on artwork: {unlocated.join(', ')}</span>}
      </div>
    </div>
  )
}

function Legend({ color, label }) {
  return <span className="flex items-center gap-1"><span className="inline-block h-2.5 w-2.5 rounded-full" style={{ backgroundColor: color }} /> {label}</span>
}
