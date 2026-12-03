// In-browser stand-in for the FastAPI backend (VITE_USE_MOCKS=1).
// Data: src/mocks/*.json, dumped from backend/app/dev_mocks.py. Behaviour mirrors the
// P0 mock routes in backend/app/main.py (answers, row patch, finalize 409, verify).
// Jobs live in sessionStorage so a page refresh keeps your decisions.
import briefJson from './mocks/brief.json'
import artworkJson from './mocks/artwork.json'
import pageImage from './mocks/page-0.png'
import { ApiError } from './utils/errors'
import { readBlobText } from './utils/download'

const KEY = 'revbrief-mock-db-v1'
const STEP_MS = 550
const STEPS = [
  ['parsing', 10, 'Reading artwork'],
  ['reading_email', 25, 'Understanding the email'],
  ['locating', 40, 'Locating changes on artwork'],
  ['ripple', 55, 'Applying rules'],
  ['inferring', 70, 'Finding hidden impacts'],
  ['checking', 85, 'Checking evidence'],
  ['questions', 95, 'Checking for conflicts & missing info'],
]
const EXPORT_FILES = {
  pdf: ['brief.pdf', 'application/pdf'],
  xlsx: ['brief.xlsx', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'],
  annotated: ['annotated_artwork.pdf', 'application/pdf'],
}
const SOURCE_LABEL = { email: 'Requested in email', inferred: 'AI-inferred', user_answer: 'From your answer', spec: 'From spec sheet' }

const clone = (o) => JSON.parse(JSON.stringify(o))
let latency = 1 // multiplier for the fake network/analysis delays; tests use 0
export const setMockLatency = (scale) => { latency = scale }
const delay = (ms) => (latency ? new Promise((r) => setTimeout(r, ms * latency)) : Promise.resolve())
const newId = () => Math.random().toString(16).slice(2, 14).padEnd(12, '0')

let db = load()

function load() {
  try {
    return JSON.parse(sessionStorage.getItem(KEY)) ?? { jobs: {} }
  } catch {
    return { jobs: {} }
  }
}
function save() {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(db))
  } catch {
    // storage full or blocked: keep working in memory
  }
}

function getJob(jobId) {
  const job = db.jobs[jobId]
  if (!job) throw new ApiError(404, `Job ${jobId} not found`)
  return job
}
function getBriefOf(jobId) {
  const job = getJob(jobId)
  if (!job.brief) throw new ApiError(404, 'Brief not ready. Call POST /api/jobs/{id}/analyze first.')
  return job.brief
}
function createJob(emailText) {
  const jobId = newId()
  db.jobs[jobId] = { email: emailText, brief: null, status: { job_id: jobId, step: 'parsing', progress: 0, message: 'Waiting to start' } }
  save()
  return { job_id: jobId }
}

export function agencyEmail(brief) {
  const lines = [`Subject: Artwork revision brief – ${brief.product_name}`, '', 'Hi team,', '',
    'Please update the artwork as follows (MOCK export):', '']
  for (const row of brief.rows) {
    if (row.status === 'rejected') continue
    lines.push(`${row.id}. ${row.element} (${row.location_text})`)
    lines.push(`    Change: ${row.current_value || '—'}  →  ${row.new_value || 'TBD – input pending'}`)
  }
  if (brief.do_not_change.length) lines.push('', 'Do NOT change:', ...brief.do_not_change.map((d) => `  - ${d.element}: ${d.current_value}`))
  if (brief.warnings.length) lines.push('', 'Notes:', ...brief.warnings.map((w) => `  - ${w}`))
  lines.push('', 'Thanks!')
  return lines.join('\n')
}

export const mockApi = {
  mode: 'mock',

  async createJob({ artwork, emailText, spec }) {
    await delay(250)
    if (!artwork || (await readBlobText(artwork.slice(0, 4))) !== '%PDF') throw new ApiError(400, 'Artwork must be a PDF file.')
    if (!emailText?.trim()) throw new ApiError(400, 'Please paste the change-request email.')
    if (spec && !spec.name.toLowerCase().endsWith('.xlsx')) throw new ApiError(400, 'Spec sheet must be an .xlsx file.')
    return createJob(emailText)
  },

  async health() {
    return { ok: true, mock_ai: true, llm_provider: 'mock', llm_key: false }
  },

  async startDemo() {
    await delay(200)
    return createJob('(sample email)')
  },

  async analyze(jobId) {
    getJob(jobId)
    for (const [step, progress, message] of STEPS) {
      db.jobs[jobId].status = { job_id: jobId, step, progress, message }
      save()
      await delay(STEP_MS)
    }
    const brief = { ...clone(briefJson), job_id: jobId, created_at: new Date().toISOString() }
    const job = getJob(jobId)
    job.brief = brief
    job.status = { job_id: jobId, step: 'done', progress: 100, message: `Found ${brief.rows.length} rows, ${brief.questions.length} questions` }
    save()
    return clone(brief)
  },

  async getStatus(jobId) {
    return clone(getJob(jobId).status)
  },

  async getArtwork(jobId) {
    getJob(jobId)
    await delay(80)
    const art = clone(artworkJson)
    art.job_id = jobId
    art.pages.forEach((p) => (p.image_url = `/api/jobs/${jobId}/pages/${p.page}.png`))
    return art
  },

  async getBrief(jobId) {
    await delay(80)
    return clone(getBriefOf(jobId))
  },

  async submitAnswers(jobId, answers) {
    await delay(300)
    const brief = getBriefOf(jobId)
    const unknown = answers.filter((a) => !brief.questions.some((q) => q.id === a.question_id))
    if (unknown.length) throw new ApiError(400, `Unknown question id(s): ${unknown.map((a) => a.question_id).join(', ')}`)
    for (const item of answers) {
      const q = brief.questions.find((x) => x.id === item.question_id)
      q.answer = item.answer
      for (const rid of q.related_row_ids) {
        const row = brief.rows.find((r) => r.id === rid)
        if (!row) continue
        row.evidence.push({ kind: 'user_answer', text: item.answer, ref: q.id, bbox: null })
        if (row.needs_input) {
          Object.assign(row, { new_value: item.answer, needs_input: false, source_type: 'user_answer', source_ref: `${q.id} answer` })
        }
      }
    }
    save()
    return clone(brief)
  },

  async patchRow(jobId, rowId, patch) {
    await delay(120)
    const brief = getBriefOf(jobId)
    if (brief.finalized) throw new ApiError(409, 'Brief is finalized; rows can no longer change.')
    const row = brief.rows.find((r) => r.id === rowId)
    if (!row) throw new ApiError(404, `Row ${rowId} not found`)
    if (patch.new_value != null) {
      Object.assign(row, { new_value: patch.new_value, needs_input: false, status: 'edited' })
      if (!row.source_ref.includes('edited by user')) row.source_ref = `${row.source_ref} · edited by user`
    } else if (patch.status != null) {
      row.status = patch.status
    }
    if (patch.user_note != null) row.user_note = patch.user_note
    save()
    return clone(row)
  },

  async finalize(jobId) {
    await delay(200)
    const brief = getBriefOf(jobId)
    const pending = brief.rows.filter((r) => r.status === 'pending').map((r) => r.id)
    const openQ = brief.questions.filter((q) => q.blocking && !q.answer).map((q) => q.id)
    if (pending.length || openQ.length) {
      const detail = { message: 'Decide every row and answer blocking questions first.', pending_rows: pending, unanswered_questions: openQ }
      throw new ApiError(409, detail.message, detail)
    }
    brief.finalized = true
    save()
    return clone(brief)
  },

  async exportFile(jobId, fmt) {
    const brief = getBriefOf(jobId)
    if (fmt === 'json') {
      return { blob: new Blob([JSON.stringify(brief, null, 2)], { type: 'application/json' }), filename: `brief_${jobId}.json` }
    }
    const spec = EXPORT_FILES[fmt]
    if (!spec) throw new ApiError(400, `Unknown format '${fmt}'.`)
    const res = await fetch(`${import.meta.env.BASE_URL}mock-exports/${spec[0]}`)
    if (!res.ok) throw new ApiError(res.status, `Mock export file missing: ${spec[0]}`)
    const blob = new Blob([await res.arrayBuffer()], { type: spec[1] })
    return { blob, filename: spec[0].replace('.', `_${jobId}.`) }
  },

  async exportText(jobId) {
    await delay(150)
    return agencyEmail(getBriefOf(jobId))
  },

  async verify(jobId, file) {
    await delay(600)
    const brief = getBriefOf(jobId)
    if (!file || (await readBlobText(file.slice(0, 4))) !== '%PDF') throw new ApiError(400, 'Revised artwork must be a PDF file.')
    const results = brief.rows.filter((r) => r.status !== 'rejected').map((row, i) => {
      if (row.new_value == null || row.needs_input) return { row_id: row.id, status: 'cannot_verify', found_text: null, bbox: null, note: 'No final value to check' }
      const ok = i % 3 !== 2
      return { row_id: row.id, status: ok ? 'applied' : 'not_applied', found_text: ok ? row.new_value : row.current_value, bbox: row.bboxes[0] ?? null, note: 'mock result' }
    })
    return { job_id: jobId, results, unexpected_changes: [] }
  },

  pageImageUrl() {
    return pageImage
  },

  sourceLabel: (row) => SOURCE_LABEL[row.source_type],
}

/** Test helper: forget every mock job. */
export function resetMockDb() {
  db = { jobs: {} }
  save()
}
