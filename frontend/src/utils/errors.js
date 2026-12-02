// One error type for the real API (axios) and the mock API.

export const SERVER_DOWN =
  "Can't reach the RevBrief server. Make sure the backend is running on port 8000, then try again."

export class ApiError extends Error {
  constructor(status, message, detail = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status // 0 = no response (network / server down)
    this.detail = detail
  }
}

/** FastAPI `detail` can be a string, an object with `message`, or a validation list. */
export function detailMessage(detail) {
  if (!detail) return ''
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map((d) => d?.msg ?? String(d)).join('; ')
  if (typeof detail === 'object' && detail.message) return String(detail.message)
  return ''
}

export function toApiError(err) {
  if (err instanceof ApiError) return err
  const res = err?.response
  if (!res) {
    if (err?.code === 'ECONNABORTED') return new ApiError(0, 'The server took too long to answer. Please try again.')
    return new ApiError(0, SERVER_DOWN)
  }
  const data = res.data
  const detail = data && typeof data === 'object' && !(data instanceof Blob) ? data.detail : null
  const msg = detailMessage(detail)
  // Vite's dev proxy answers 500/502/504 with an empty body when the backend is not running.
  const empty = !data || (data instanceof Blob && data.size === 0)
  if (!msg && [500, 502, 503, 504].includes(res.status) && empty) return new ApiError(0, SERVER_DOWN)
  const out = new ApiError(res.status, msg || `Request failed (HTTP ${res.status}).`, detail)
  out.response = res // raw response, e.g. to read a Blob error body
  return out
}

export const errorMessage = (e) => (e instanceof Error ? e.message : String(e ?? 'Unknown error'))
