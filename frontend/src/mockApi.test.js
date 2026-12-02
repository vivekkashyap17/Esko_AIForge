// The mock API must behave like the P0 backend routes (backend/app/main.py) so P6b is a drop-in switch.
import { api, USE_MOCKS } from './api'
import { agencyEmail, mockApi, resetMockDb, setMockLatency } from './mockApi'
import { readBlobText } from './utils/download'

async function analyzed() {
  const { job_id: id } = await mockApi.startDemo()
  return { id, brief: await mockApi.analyze(id) }
}

describe('mockApi (VITE_USE_MOCKS=1)', () => {
  beforeEach(() => {
    setMockLatency(0)
    resetMockDb()
  })
  afterEach(() => {
    vi.useRealTimers()
    setMockLatency(1)
  })

  it('tests run in mock mode', () => {
    expect(USE_MOCKS).toBe(true)
    expect(api).toBe(mockApi)
  })

  it('demo → analyze walks every status step to done and returns the brief', async () => {
    const { job_id: id } = await mockApi.startDemo()
    setMockLatency(1)
    vi.useFakeTimers()
    const seen = []
    const p = mockApi.analyze(id)
    for (let i = 0; i < 8; i++) {
      seen.push((await mockApi.getStatus(id)).step)
      await vi.advanceTimersByTimeAsync(600)
    }
    const brief = await p
    expect(seen).toEqual(expect.arrayContaining(['parsing', 'reading_email', 'locating', 'inferring', 'questions']))
    expect((await mockApi.getStatus(id)).step).toBe('done')
    expect(brief.job_id).toBe(id)
    expect(brief.rows).toHaveLength(12)
  })

  it('brief before analyze → 404 "not ready"; unknown job → 404', async () => {
    const { job_id: id } = await mockApi.startDemo()
    await expect(mockApi.getBrief(id).then(() => 0, (e) => e)).resolves.toMatchObject({ status: 404, message: expect.stringMatching(/not ready/) })
    const e = mockApi.getStatus('nope').catch((x) => x)
    await expect(e).resolves.toMatchObject({ status: 404 })
  })

  it('PATCH: accept / reject set status; new_value → edited + "edited by user"', async () => {
    const { id } = await analyzed()
    expect((await mockApi.patchRow(id, 'R2', { status: 'accepted' })).status).toBe('accepted')
    const p = mockApi.patchRow(id, 'R7', { new_value: 'Sweetened with date syrup', user_note: 'from marketing' })
    const row = await p
    expect(row).toMatchObject({ status: 'edited', needs_input: false, new_value: 'Sweetened with date syrup', user_note: 'from marketing' })
    expect(row.source_ref).toMatch(/edited by user$/)
    const bad = mockApi.patchRow(id, 'R99', { status: 'accepted' }).catch((e) => e)
    expect(await bad).toMatchObject({ status: 404 })
  })

  it('answers fill linked needs-input rows as "user_answer"', async () => {
    const { id } = await analyzed()
    const p = mockApi.submitAnswers(id, [{ question_id: 'Q1', answer: 'Leave as TBD placeholder' }])
    const b = await p
    const r4 = b.rows.find((r) => r.id === 'R4')
    expect(r4).toMatchObject({ new_value: 'Leave as TBD placeholder', needs_input: false, source_type: 'user_answer', source_ref: 'Q1 answer' })
    expect(r4.evidence.at(-1)).toMatchObject({ kind: 'user_answer', ref: 'Q1' })
    expect(b.questions.find((q) => q.id === 'Q1').answer).toBe('Leave as TBD placeholder')
    const bad = mockApi.submitAnswers(id, [{ question_id: 'Q99', answer: 'x' }]).catch((e) => e)
    expect(await bad).toMatchObject({ status: 400 })
  })

  it('finalize: 409 with pending rows + open questions, 200 after, then rows are locked', async () => {
    const { id, brief } = await analyzed()
    let p = mockApi.finalize(id).catch((e) => e)
    const err = await p
    expect(err.status).toBe(409)
    expect(err.detail.unanswered_questions).toEqual(['Q1', 'Q2', 'Q3', 'Q4'])
    for (const r of brief.rows) mockApi.patchRow(id, r.id, { status: 'rejected' })
    mockApi.submitAnswers(id, ['Q1', 'Q2', 'Q3', 'Q4'].map((q) => ({ question_id: q, answer: 'ok' })))
    p = mockApi.finalize(id)
    expect((await p).finalized).toBe(true)
    p = mockApi.patchRow(id, 'R1', { status: 'accepted' }).catch((e) => e)
    expect(await p).toMatchObject({ status: 409 })
  })

  it('agency email skips rejected rows and lists do-not-change + warnings', async () => {
    const { brief } = await analyzed()
    brief.rows[0].status = 'rejected'
    const text = agencyEmail(brief)
    expect(text).not.toMatch(/^R1\./m)
    expect(text).toMatch(/^R2\./m)
    expect(text).toMatch(/Do NOT change:/)
    expect(text).toMatch(/barcode pending from GS1/)
  })

  it('verify: needs-input rows → cannot_verify; others applied / not_applied', async () => {
    const { id } = await analyzed()
    const file = new File(['%PDF-1.4 test'], 'revised.pdf', { type: 'application/pdf' })
    const p = mockApi.verify(id, file)
    const rep = await p
    expect(rep.results).toHaveLength(12)
    expect(rep.results.find((r) => r.row_id === 'R4').status).toBe('cannot_verify')
    expect(new Set(rep.results.map((r) => r.status))).toEqual(new Set(['applied', 'not_applied', 'cannot_verify']))
  })

  it('createJob rejects a non-PDF with the backend wording', async () => {
    const p = mockApi.createJob({ artwork: new File(['hello'], 'a.pdf'), emailText: 'x'.repeat(30) }).catch((e) => e)
    expect(await p).toMatchObject({ status: 400, message: 'Artwork must be a PDF file.' })
  })

  it('JSON export is the current brief', async () => {
    const { id } = await analyzed()
    const { blob, filename } = await mockApi.exportFile(id, 'json')
    expect(filename).toBe(`brief_${id}.json`)
    expect(JSON.parse(await readBlobText(blob)).job_id).toBe(id)
  })
})
