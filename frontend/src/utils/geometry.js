// Artwork coordinate maths. Boxes are PDF points, origin top-left (ARCHITECTURE.md §4).
// The page PNG is image_width × image_height pixels, so:
//   scale (image px per PDF point) = image_width / page.width

export function computeScale(page) {
  if (!page || !page.width || !page.image_width) return 1
  return page.image_width / page.width
}

/** PDF-point bbox → rectangle in page-image pixels. */
export function bboxToPx(bbox, page) {
  const s = computeScale(page)
  return {
    x: bbox.x0 * s,
    y: bbox.y0 * s,
    w: Math.max(0, (bbox.x1 - bbox.x0) * s),
    h: Math.max(0, (bbox.y1 - bbox.y0) * s),
  }
}

/** Union of boxes (all assumed on the same page). Returns null for an empty list. */
export function unionBBox(boxes) {
  if (!boxes?.length) return null
  return {
    page: boxes[0].page,
    x0: Math.min(...boxes.map((b) => b.x0)),
    y0: Math.min(...boxes.map((b) => b.y0)),
    x1: Math.max(...boxes.map((b) => b.x1)),
    y1: Math.max(...boxes.map((b) => b.y1)),
  }
}

/** Factor (CSS px per image px) that fits the whole page image inside the viewport. */
export function fitFactor(page, viewport, pad = 0) {
  if (!page?.image_width || !viewport?.w || !viewport?.h) return 0
  const w = Math.max(1, viewport.w - pad * 2)
  const h = Math.max(1, viewport.h - pad * 2)
  return Math.min(w / page.image_width, h / page.image_height)
}

export const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v))

/**
 * Zoom (multiple of the fit factor) that makes a box fill about `fill` of the viewport.
 * boxPx is in image pixels. Clamped to [min, max].
 */
export function zoomForBox(boxPx, viewport, fit, { fill = 0.5, min = 1, max = 3.5 } = {}) {
  if (!fit || !boxPx) return min
  const w = Math.max(boxPx.w, 1)
  const h = Math.max(boxPx.h, 1)
  const target = Math.min((viewport.w * fill) / w, (viewport.h * fill) / h)
  return clamp(target / fit, min, max)
}

// Search order around a pin's anchor: left first (into the margin beside the box, not over its
// text), then right, up, down, then the diagonals. One ring = one pin diameter (+ gap) further out.
const SPREAD_DIRS = [[-1, 0], [1, 0], [0, -1], [0, 1], [-1, -1], [1, -1], [-1, 1], [1, 1]]

/**
 * Pin centres moved apart so no two are closer than `minDist` (BUG-09). Anchors are placed in
 * order; a pin that would touch an earlier one goes to the first free spot around its own
 * anchor, staying inside `bounds` ({w, h}) when given. Pins already far enough apart stay
 * exactly on their anchors, so zooming in puts every pin back on its box. Deterministic.
 */
export function spreadPins(anchors, minDist, bounds = null) {
  const placed = []
  const inside = (p) => !bounds || (p.x >= 0 && p.y >= 0 && p.x <= bounds.w && p.y <= bounds.h)
  const free = (p) => placed.every((q) => Math.hypot(p.x - q.x, p.y - q.y) >= minDist)
  for (const a of anchors) {
    let pos = { x: a.x, y: a.y }
    for (let ring = 1; ring <= 8 && !free(pos); ring += 1) {
      const step = ring * minDist
      pos = SPREAD_DIRS.map(([dx, dy]) => ({ x: a.x + dx * step, y: a.y + dy * step }))
        .find((p) => inside(p) && free(p)) ?? pos
    }
    placed.push(pos)
  }
  return placed
}
