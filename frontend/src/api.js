// API client for the FastAPI backend (ARCHITECTURE.md §5).
// VITE_USE_MOCKS=1 (`npm run dev:mock`) swaps in src/mockApi.js — same functions, same shapes.
import axios from 'axios'
import { mockApi } from './mockApi'
import { ApiError, detailMessage, toApiError } from './utils/errors'
import { readBlobText } from './utils/download'

export const USE_MOCKS = import.meta.env.VITE_USE_MOCKS === '1'

export const http = axios.create({ baseURL: '/api', timeout: 60_000 }) // exported for tests (fake adapter)
http.interceptors.response.use((r) => r, (e) => Promise.reject(toApiError(e)))

function filenameFrom(disposition, fallback) {
  const m = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(disposition ?? '')
  return m ? decodeURIComponent(m[1]) : fallback
}

const EXPORT_NAMES = { pdf: 'brief.pdf', xlsx: 'brief.xlsx', annotated: 'annotated_artwork.pdf', json: 'brief.json', email: 'agency_email.txt' }

export const realApi = {
  mode: 'live',

  async createJob({ artwork, emailText, spec }) {
    const form = new FormData()
    form.append('artwork', artwork)
    form.append('email_text', emailText)
    if (spec) form.append('spec', spec)
    return (await http.post('/jobs', form)).data
  },

  startDemo: async () => (await http.post('/demo')).data,

  /** { ok, mock_ai, llm_provider, llm_key } — the Upload page warns when no AI key is set. */
  health: async () => (await http.get('/health', { timeout: 5_000 })).data,

  // Analysis is synchronous on the backend (≤ 90 s target), so allow a long timeout.
  analyze: async (jobId) => (await http.post(`/jobs/${jobId}/analyze`, null, { timeout: 180_000 })).data,

  getStatus: async (jobId) => (await http.get(`/jobs/${jobId}/status`, { timeout: 10_000 })).data,

  getArtwork: async (jobId) => (await http.get(`/jobs/${jobId}/artwork`)).data,

  getBrief: async (jobId) => (await http.get(`/jobs/${jobId}/brief`)).data,

  submitAnswers: async (jobId, answers) => (await http.post(`/jobs/${jobId}/answers`, { answers })).data,

  patchRow: async (jobId, rowId, patch) => (await http.patch(`/jobs/${jobId}/rows/${rowId}`, patch)).data,

  finalize: async (jobId) => (await http.post(`/jobs/${jobId}/finalize`)).data,

  async exportFile(jobId, fmt) {
    try {
      const res = await http.get(`/jobs/${jobId}/export/${fmt}`, { responseType: 'blob', timeout: 120_000 })
      return { blob: res.data, filename: filenameFrom(res.headers['content-disposition'], EXPORT_NAMES[fmt] ?? `export.${fmt}`) }
    } catch (e) {
      // Error bodies arrive as Blobs with responseType 'blob': read FastAPI's `detail`.
      const body = e?.detail == null ? await blobDetail(e) : null
      throw body ? new ApiError(e.status, body) : e
    }
  },

  exportText: async (jobId) => (await http.get(`/jobs/${jobId}/export/email`, { responseType: 'text' })).data,

  async verify(jobId, file) {
    const form = new FormData()
    form.append('artwork', file)
    return (await http.post(`/jobs/${jobId}/verify`, form, { timeout: 180_000 })).data
  },

  pageImageUrl: (jobId, page, info) => info?.image_url || `/api/jobs/${jobId}/pages/${page}.png`,
}

async function blobDetail(err) {
  try {
    const data = err?.response?.data
    if (!(data instanceof Blob)) return null
    return detailMessage(JSON.parse(await readBlobText(data)).detail) || null
  } catch {
    return null
  }
}

export const api = USE_MOCKS ? mockApi : realApi
export default api
