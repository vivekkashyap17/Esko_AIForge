// The REAL API client (src/api.js → FastAPI, ARCHITECTURE.md §5) against a fake axios adapter:
// request shapes the backend expects, and how its error bodies become messages.
import { AxiosError } from 'axios'
import { http, realApi } from './api'
import { SERVER_DOWN } from './utils/errors'
import { readBlobText } from './utils/download'

let calls
let reply // (config) => { status, data, headers } | 'network'
beforeEach(() => {
  calls = []
  http.defaults.adapter = async (config) => {
    calls.push(config)
    const r = reply(config)
    if (r === 'network') throw new AxiosError('Network Error', 'ERR_NETWORK', config)
    const response = { data: r.data, status: r.status ?? 200, statusText: '', headers: r.headers ?? {}, config, request: {} }
    if (response.status >= 400) throw new AxiosError(`HTTP ${response.status}`, 'ERR_BAD_RESPONSE', config, {}, response)
    return response
  }
})

const last = () => calls.at(-1)
const err = (p) => p.then(() => { throw new Error('expected a rejection') }, (e) => e)

describe('realApi request shapes', () => {
  it('createJob posts multipart with artwork, email_text and optional spec', async () => {
    reply = () => ({ data: { job_id: 'abc' } })
    const artwork = new File(['%PDF-1.7'], 'a.pdf', { type: 'application/pdf' })
    const spec = new File(['PK'], 's.xlsx')
    expect(await realApi.createJob({ artwork, emailText: 'hello team', spec })).toEqual({ job_id: 'abc' })
    expect(last().url).toBe('/jobs')
    expect(last().method).toBe('post')
    const form = last().data
    expect(form.get('artwork').name).toBe('a.pdf')
    expect(form.get('email_text')).toBe('hello team')
    expect(form.get('spec').name).toBe('s.xlsx')
    await realApi.createJob({ artwork, emailText: 'x' })
    expect(last().data.has('spec')).toBe(false)
  })

  it('submitAnswers sends {answers:[{question_id, answer}]} exactly', async () => {
    reply = () => ({ data: { rows: [] } })
    await realApi.submitAnswers('j1', [{ question_id: 'Q1', answer: 'Keep current values — R&D confirmed no change' }])
    expect(last().url).toBe('/jobs/j1/answers')
    expect(JSON.parse(last().data)).toEqual({ answers: [{ question_id: 'Q1', answer: 'Keep current values — R&D confirmed no change' }] })
  })

  it('patchRow sends only the fields given (status or new_value + user_note)', async () => {
    reply = (c) => ({ data: { id: 'R3', ...JSON.parse(c.data) } })
    await realApi.patchRow('j1', 'R3', { status: 'accepted' })
    expect(last().method).toBe('patch')
    expect(last().url).toBe('/jobs/j1/rows/R3')
    expect(JSON.parse(last().data)).toEqual({ status: 'accepted' })
    await realApi.patchRow('j1', 'R3', { new_value: '600 g', user_note: 'ok' })
    expect(JSON.parse(last().data)).toEqual({ new_value: '600 g', user_note: 'ok' })
  })

  it('analyze allows a long synchronous run; status and health use short timeouts', async () => {
    reply = () => ({ data: {} })
    await realApi.analyze('j1')
    expect(last().timeout).toBeGreaterThanOrEqual(120_000)
    await realApi.getStatus('j1')
    expect(last().timeout).toBeLessThanOrEqual(10_000)
    reply = () => ({ data: { ok: true, mock_ai: false, llm_provider: 'anthropic', llm_key: false } })
    expect(await realApi.health()).toMatchObject({ llm_key: false })
    expect(last().url).toBe('/health')
  })

  it('exportFile reads the file name from Content-Disposition (FastAPI FileResponse)', async () => {
    reply = () => ({ data: new Blob(['%PDF']), headers: { 'content-disposition': 'attachment; filename="brief_abc123.pdf"' } })
    const { filename, blob } = await realApi.exportFile('abc123', 'pdf')
    expect(filename).toBe('brief_abc123.pdf')
    expect(last().responseType).toBe('blob')
    expect(await readBlobText(blob)).toBe('%PDF')
    reply = () => ({ data: new Blob(['x']), headers: { 'content-disposition': "attachment; filename*=utf-8''annotated_artwork_abc.pdf" } })
    expect((await realApi.exportFile('abc', 'annotated')).filename).toBe('annotated_artwork_abc.pdf')
    reply = () => ({ data: new Blob(['{}']), headers: {} })
    expect((await realApi.exportFile('abc', 'xlsx')).filename).toBe('brief.xlsx')
  })

  it('page image URL comes from PageInfo.image_url', () => {
    expect(realApi.pageImageUrl('j1', 0, { image_url: '/api/jobs/j1/pages/0.png' })).toBe('/api/jobs/j1/pages/0.png')
    expect(realApi.pageImageUrl('j1', 1, {})).toBe('/api/jobs/j1/pages/1.png')
  })
})

describe('realApi errors → clear messages', () => {
  it('400 detail string (bad upload) is shown as is', async () => {
    reply = () => ({ status: 400, data: { detail: 'Could not read the artwork PDF: no pages' } })
    const e = await err(realApi.createJob({ artwork: new File(['%PDF'], 'a.pdf'), emailText: 'x' }))
    expect(e).toMatchObject({ status: 400, message: 'Could not read the artwork PDF: no pages' })
  })

  it('409 finalize keeps the detail object (pending rows + open questions)', async () => {
    const detail = { message: 'Decide every row and answer blocking questions first.', pending_rows: ['R2'], unanswered_questions: ['Q1'] }
    reply = () => ({ status: 409, data: { detail } })
    const e = await err(realApi.finalize('j1'))
    expect(e.status).toBe(409)
    expect(e.message).toBe(detail.message)
    expect(e.detail).toEqual(detail)
  })

  it('409 after finalize (PATCH / answers) shows the backend message', async () => {
    reply = () => ({ status: 409, data: { detail: 'Brief is finalized; it can no longer change.' } })
    expect((await err(realApi.patchRow('j1', 'R1', { status: 'rejected' }))).message).toMatch(/finalized/)
  })

  it('422 validation list is joined into one line', async () => {
    reply = () => ({ status: 422, data: { detail: [{ msg: 'Field required' }, { msg: 'Input should be a valid string' }] } })
    expect((await err(realApi.submitAnswers('j1', [{}]))).message).toBe('Field required; Input should be a valid string')
  })

  it('no response / empty proxy 502 → "Can\'t reach the RevBrief server…"', async () => {
    reply = () => 'network'
    expect(await err(realApi.getBrief('j1'))).toMatchObject({ status: 0, message: SERVER_DOWN })
    reply = () => ({ status: 502, data: '' })
    expect(await err(realApi.health())).toMatchObject({ status: 0, message: SERVER_DOWN })
  })

  it('export error body (JSON inside a Blob) becomes the message', async () => {
    reply = () => ({ status: 500, data: new Blob([JSON.stringify({ detail: "Export 'pdf' failed: disk full" })]) })
    expect(await err(realApi.exportFile('j1', 'pdf'))).toMatchObject({ status: 500, message: "Export 'pdf' failed: disk full" })
    reply = () => ({ status: 404, data: new Blob([JSON.stringify({ detail: 'Job j1 not found' })]) })
    expect((await err(realApi.exportFile('j1', 'xlsx'))).message).toBe('Job j1 not found')
  })
})
