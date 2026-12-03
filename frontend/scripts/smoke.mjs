#!/usr/bin/env node
// Browser smoke test (headless Chrome via playwright-core): walks every page, clicks every main
// control, takes 1366×768 screenshots and FAILS on any browser console error.
//
//   npm run smoke                      mock mode: starts its own Vite server, no backend needed
//   npm run smoke -- --live            real API: start the backend on :8000 first
//   options: --out <dir> (screenshots), --headed
//   Chrome: set CHROME_PATH if it is not found automatically.
import { chromium } from 'playwright-core'
import { createServer } from 'vite'
import { mkdirSync, readFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createRunner, findChrome, pageHelpers } from './smoke-lib.mjs'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const SAMPLES = resolve(ROOT, '..', 'samples')
const args = process.argv.slice(2)
const LIVE = args.includes('--live')
const outIdx = args.indexOf('--out')
const OUT = resolve(outIdx >= 0 && args[outIdx + 1] ? args[outIdx + 1] : join(tmpdir(), 'revbrief-smoke'))
const PORT = 5199
const FINALIZE_TIP = 'Answer all required questions and accept or reject every row first.'
const run = createRunner()
const { check } = run

async function main() {
  mkdirSync(OUT, { recursive: true })
  const server = await createServer({ root: ROOT, mode: LIVE ? 'development' : 'mock', logLevel: 'warn', server: { port: PORT, strictPort: true } })
  await server.listen()
  const BASE = `http://localhost:${PORT}`
  const executablePath = findChrome()
  const browser = await chromium.launch({ headless: !args.includes('--headed'), ...(executablePath ? { executablePath } : { channel: 'chrome' }) })
  const context = await browser.newContext({ viewport: { width: 1366, height: 768 }, acceptDownloads: true })
  await context.grantPermissions(['clipboard-read', 'clipboard-write'], { origin: BASE })
  const page = await context.newPage()
  run.watch(page)
  const { row, status, shot, waitStatus, rowsInfo } = pageHelpers(page, OUT)

  try {
    console.log(`Mode: ${LIVE ? 'LIVE (backend :8000)' : 'MOCK (src/mocks)'} · Chrome: ${executablePath ?? 'channel chrome'} · screenshots: ${OUT}`)

    console.log('\n[1] Upload page')
    await page.goto(`${BASE}/`)
    await page.getByRole('heading', { name: /Turn a change email/ }).waitFor()
    check(await page.getByText('Mock data', { exact: true }).count() === (LIVE ? 0 : 1), `mode pill correct (${LIVE ? 'none' : '"Mock data"'})`)
    if (LIVE) {
      const notice = page.locator('[data-notice]')
      await notice.waitFor({ timeout: 5000 }).catch(() => {})
      const tone = await notice.getAttribute('data-notice').catch(() => null)
      check(tone !== 'bad', `server health notice: ${tone ?? 'none (real AI key set)'}`)
    }
    await shot('01-upload')
    await page.getByRole('button', { name: 'Generate brief' }).click()
    check(await page.getByText('Please add the current artwork PDF.').isVisible(), 'missing PDF → error')
    check(await page.getByText('Please paste the change-request email.').isVisible(), 'empty email → error')
    await page.setInputFiles('input[aria-label="Drop current artwork PDF"]', { name: 'notes.txt', mimeType: 'text/plain', buffer: Buffer.from('hello') })
    await page.locator('textarea').fill('too short')
    await page.getByRole('button', { name: 'Generate brief' }).click()
    check(await page.getByText('Artwork must be a PDF file.').isVisible(), 'non-PDF → friendly error')
    check(await page.getByText(/looks too short/).isVisible(), 'email < 20 chars → error')
    await shot('02-upload-errors')

    console.log('\n[2] Generate brief with uploaded sample files (+ spec sheet)')
    await page.setInputFiles('input[aria-label="Drop current artwork PDF"]', join(SAMPLES, 'artwork_480g.pdf'))
    await page.setInputFiles('input[aria-label="Drop spec sheet XLSX"]', join(SAMPLES, 'spec_sheet.xlsx'))
    await page.locator('textarea').fill(readFileSync(join(SAMPLES, 'email.txt'), 'utf8'))
    await page.getByRole('button', { name: 'Generate brief' }).click()
    await page.waitForURL(/\/analyzing$/)
    check(true, 'Generate → Analyzing page')
    await page.waitForURL(/\/review$/, { timeout: 120_000 })
    await page.locator('tbody[data-row-id]').first().waitFor({ timeout: 10_000 })
    check(await page.locator('tbody[data-row-id]').count() > 0, 'upload flow reaches Review with rows')
    if (LIVE) {
      const more = page.getByRole('button', { name: /^\+\d+ more$/ })
      if (await more.count()) await more.click()
      check(/Spec sheet/.test(await page.getByRole('status', { name: 'Warnings' }).innerText()), 'with spec sheet → spec warnings shown (D5)')
    }

    console.log('\n[3] One-click demo + Analyzing page')
    await page.goto(`${BASE}/`)
    await page.getByRole('button', { name: 'Try with sample files' }).click()
    await page.waitForURL(/\/analyzing$/)
    await page.locator('ol[aria-label="Analysis steps"] li').first().waitFor()
    check(await page.locator('ol[aria-label="Analysis steps"] li').count() === 6, '6 analysis steps shown')
    await page.waitForTimeout(LIVE ? 200 : 1600)
    await shot('03-analyzing')
    await page.waitForURL(/\/review$/, { timeout: 120_000 })
    const jobId = page.url().split('/jobs/')[1].split('/')[0]

    console.log('\n[4] Review page')
    await page.locator('tbody[data-row-id]').first().waitFor()
    const info = await rowsInfo()
    check(info.length >= 5, `brief table shows ${info.length} rows`)
    for (const h of ['Element', 'Current value', 'New value', 'Location']) check(await page.getByRole('columnheader', { name: h }).count() === 1, `column "${h}"`)
    for (const b of ['Requested in email', 'AI-inferred']) check(await page.getByText(b, { exact: true }).first().isVisible(), `badge "${b}"`)
    const notFound = await page.locator('[data-badge="not_found"]').count()
    check(LIVE || notFound > 0, `not-found chips: ${notFound}`)
    check(info.some((r) => r.needs), '"Needs your input" cells present')
    const fits = await page.evaluate(() => ({ w: document.documentElement.scrollWidth <= innerWidth, h: document.documentElement.scrollHeight <= innerHeight }))
    check(fits.w && fits.h, 'Review fits 1366×768 with no page scroll')
    const fin = await page.getByRole('button', { name: 'Finalize brief' }).boundingBox()
    check(fin && fin.y + fin.height <= 768, 'Finalize button visible without scrolling')
    await shot('04-review')

    const pinned = info.filter((r) => r.pin)
    const first = pinned[0].id
    await row(first).locator('td').nth(1).click()
    await page.waitForTimeout(700)
    check(await page.locator(`g[data-pin="${first}"][data-selected="true"]`).count() >= 1, `click row ${first} → pin ${first} selected (zoomed)`)
    check(await page.locator('.pin-pulse').count() >= 1, 'selected pin pulses')
    await shot('05-row-selected')
    await page.getByRole('button', { name: 'Fit page' }).click()
    await page.waitForTimeout(400)
    const lastPin = pinned.at(-1).id
    await page.locator(`g[data-pin="${lastPin}"] circle`).last().click({ force: true })
    check(await row(lastPin).getAttribute('aria-selected') === 'true', `click pin ${lastPin} → row ${lastPin} selected`)
    await page.locator(`g[data-pin="${lastPin}"] circle`).last().hover({ force: true })
    check(await page.getByRole('tooltip').first().isVisible(), 'hover pin → tooltip')
    await page.getByRole('button', { name: 'Zoom in' }).click()
    await page.getByRole('button', { name: 'Zoom out' }).click()
    await page.getByLabel('Show do-not-change').check()
    check(await page.locator('g[data-dnc-pin]').count() > 0, 'do-not-change boxes drawn')

    await row('R1').getByTestId('source-button').click()
    const pop = page.getByRole('dialog', { name: 'Evidence for R1' })
    check(await pop.isVisible(), 'evidence popover opens')
    check(await pop.locator('mark').count() >= 1, 'email sentence highlighted in evidence')
    check(await pop.locator('[data-evidence="rule"]').count() >= 1, 'rule evidence shown')
    await shot('06-evidence')
    await page.keyboard.press('Escape')
    check(!(await pop.isVisible()), 'Esc closes evidence')

    for (const key of ['requested', 'inferred', 'needs_input', 'rejected', 'all']) {
      const tab = page.locator(`[data-filter="${key}"]`)
      await tab.click()
      const shown = Number((await tab.innerText()).match(/(\d+)\s*$/)[1])
      check(await page.locator('tbody[data-row-id]').count() === shown, `filter ${key}: ${shown} rows = tab count`)
    }

    console.log('\n[5] Accept / edit / reject')
    const acceptId = info.find((r) => r.status === 'pending' && !r.needs && r.conf >= 85).id
    const rejectId = [...info].reverse().find((r) => r.status === 'pending' && r.id !== acceptId).id
    const editId = info.find((r) => r.status === 'pending' && ![acceptId, rejectId].includes(r.id)).id
    const needsId = info.find((r) => r.needs && r.status === 'pending' && ![editId, rejectId].includes(r.id))?.id
    await row(acceptId).getByRole('button', { name: 'Accept', exact: true }).click()
    await waitStatus(acceptId, 'accepted')
    check(true, `accept ${acceptId}`)
    await row(editId).getByRole('button', { name: 'Edit', exact: true }).click()
    await row(editId).getByLabel('New value').fill('About 11 servings per container')
    await row(editId).getByLabel('Note').fill('checked with R&D')
    await shot('07-edit')
    await row(editId).getByRole('button', { name: 'Save' }).click()
    await waitStatus(editId, 'edited')
    check(await row(editId).locator('[data-badge="edited"]').isVisible(), `edit ${editId} → "Edited by user" badge`)
    await row(rejectId).getByRole('button', { name: 'Reject', exact: true }).click()
    await waitStatus(rejectId, 'rejected')
    check((await row(rejectId).locator('td').nth(1).getAttribute('class')).includes('line-through'), `reject ${rejectId} → strikethrough`)
    await row(rejectId).getByRole('button', { name: 'Undo reject', exact: true }).click()
    await waitStatus(rejectId, 'pending')
    check(true, 'undo reject → pending')
    await row(rejectId).getByRole('button', { name: 'Reject', exact: true }).click()
    await waitStatus(rejectId, 'rejected')
    if (needsId) check(await row(needsId).getByRole('button', { name: 'Accept', exact: true }).isDisabled(), `needs-input row ${needsId} cannot be accepted`)

    const finBtn = page.getByRole('button', { name: 'Finalize brief' })
    check(await finBtn.isDisabled(), 'Finalize disabled while rows pending')
    await finBtn.locator('..').hover()
    check(await page.getByText(FINALIZE_TIP).isVisible(), 'Finalize tooltip wording')
    await shot('08-finalize-tooltip')

    await page.getByRole('button', { name: /Accept all high-confidence/ }).click()
    await page.waitForTimeout(500)
    const after = await rowsInfo()
    const accepted = after.filter((r) => r.status === 'accepted')
    check(accepted.length > 1 && accepted.every((r) => r.conf >= 85), `bulk accept: ${accepted.length} accepted, all ≥ 85%`)
    check(!after.some((r) => r.status === 'pending' && !r.needs && r.conf >= 85), 'no high-confidence row left pending; lower ones untouched')

    console.log('\n[6] Questions')
    await page.getByRole('button', { name: 'Answer', exact: true }).click()
    const drawer = page.getByRole('dialog', { name: 'Questions' })
    check(await drawer.isVisible(), 'question drawer opens')
    check(await drawer.getByText('Why we ask:').count() >= 4, '"Why we ask" on every card')
    await shot('09-questions')
    const typed = new Set()
    for (const card of await drawer.locator('section[data-question-id]').all()) {
      await card.getByRole('radio').first().click()
      const box = card.locator('input[aria-invalid="true"]')
      if (await box.count()) { // an "Enter …" option: type the value
        const value = `Calories 240, sugars 8 g (${await card.getAttribute('data-question-id')})`
        await box.fill(value)
        typed.add(value)
      }
    }
    await drawer.getByRole('button', { name: 'Submit answers' }).click()
    await drawer.waitFor({ state: 'detached' })
    check(await page.locator('tbody.animate-flash').count() > 0, 'updated rows flash after answers')
    check(await page.getByText('All required questions answered').isVisible(), 'banner: all required answered')
    check(await page.getByText('From your answer', { exact: true }).count() > 0, 'answered rows show "From your answer"')
    await shot('10-after-answers')

    for (const id of await page.$$eval('tbody[data-status="pending"]', (els) => els.map((e) => e.dataset.rowId))) {
      const acc = row(id).getByRole('button', { name: 'Accept', exact: true })
      await ((await acc.isDisabled()) ? row(id).getByRole('button', { name: 'Reject', exact: true }) : acc).click()
      await page.waitForFunction((rid) => document.querySelector(`tbody[data-row-id="${rid}"]`)?.dataset.status !== 'pending', id)
    }
    check(await page.getByTestId('decision-progress').innerText().then((t) => /(\d+)\/\1 decided/.test(t)), 'all rows decided')
    check(await finBtn.isEnabled(), 'Finalize enabled')
    await finBtn.click()
    await page.waitForURL(/\/export$/)
    check(true, 'Finalize → Export page')

    console.log('\n[7] Export page')
    await page.getByRole('heading', { name: 'Export the brief' }).waitFor()
    await page.waitForFunction(() => /Hi team/.test(document.querySelector('textarea')?.value ?? ''))
    check(true, 'agency email loaded')
    await shot('11-export')
    const heads = { pdf: '%PDF', xlsx: 'PK', annotated: '%PDF', json: '{' }
    for (const [fmt, title] of [['pdf', 'Brief PDF'], ['xlsx', 'Brief Excel'], ['annotated', 'Annotated artwork PDF'], ['json', 'JSON']]) {
      const [dl] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: `Download ${title}` }).click()])
      const head = readFileSync(await dl.path()).subarray(0, 4).toString('latin1')
      check(head.startsWith(heads[fmt]), `download ${title} (${dl.suggestedFilename()})`)
      if (fmt === 'json') {
        const j = JSON.parse(readFileSync(await dl.path(), 'utf8'))
        check(j.finalized === true && j.rows.every((r) => r.status !== 'pending'), 'JSON export: finalized, no pending rows')
        const bad = j.questions.filter((q) => q.answer && !q.options.includes(q.answer) && !typed.has(q.answer))
        check(bad.length === 0, `answers sent = exact option text or the typed value (${bad.map((q) => q.id).join(', ') || 'all ok'})`)
        const edited = j.rows.find((r) => r.id === editId)
        check(edited.status === 'edited' && edited.user_note === 'checked with R&D', `JSON keeps the edit + note on ${editId}`)
      }
    }
    await page.getByRole('button', { name: 'Copy', exact: true }).click()
    const copyBtn = page.getByRole('button', { name: /^(Copied|Copy failed)/ })
    await copyBtn.waitFor()
    check((await copyBtn.innerText()).trim() === 'Copied', `copy email → "${(await copyBtn.innerText()).trim()}"`)
    const clip = await page.evaluate(() => navigator.clipboard.readText().catch(() => ''))
    check(clip.includes('Hi team'), 'clipboard holds the agency email')

    console.log('\n[8] Verify page')
    await page.getByRole('link', { name: 'Verify →' }).click()
    await page.waitForURL(/\/verify$/)
    await page.getByRole('button', { name: 'Check revision' }).click()
    check(await page.getByText('Please add the revised artwork PDF.').isVisible(), 'verify without file → error')
    await page.setInputFiles('input[aria-label="Drop revised artwork PDF"]', join(SAMPLES, 'artwork_480g.pdf'))
    await page.getByRole('button', { name: 'Check revision' }).click()
    await page.locator('tr[data-verify-row]').first().waitFor({ timeout: 60_000 })
    check(await page.locator('tr[data-verify-row]').count() > 0, 'verification results table')
    check(await page.getByRole('heading', { name: 'Unexpected changes' }).isVisible(), 'unexpected changes section')
    await shot('12-verify')

    console.log('\n[9] Refresh keeps decisions + error states')
    await page.goto(`${BASE}/jobs/${jobId}/review`)
    await row(rejectId).waitFor()
    check(await status(rejectId) === 'rejected' && await status(editId) === 'edited', 'decisions survive page refresh')
    check(await page.getByText('Brief finalized').isVisible(), 'finalized state shown on Review')
    await page.goto(`${BASE}/jobs/${jobId}/analyzing`)
    await page.waitForURL(/\/review$/, { timeout: 15_000 })
    await row(rejectId).waitFor()
    check(await status(editId) === 'edited', 'opening Analyzing again does not re-run the analysis')
    run.allow404 = true
    await page.goto(`${BASE}/jobs/doesnotexist/review`)
    await page.getByRole('alert').waitFor()
    check(await page.getByText(/not found/i).first().isVisible(), 'unknown job → clear error, not blank')
    await shot('13-unknown-job')
    run.allow404 = false
    await page.goto(`${BASE}/no/such/page`)
    check(await page.getByRole('heading', { name: 'Page not found' }).isVisible(), 'unknown route → Page not found')
  } finally {
    await browser.close()
    await server.close()
  }

  run.report()
}

main().catch((e) => {
  console.error(`\nSMOKE FAILED: ${e.message}`)
  if (run.consoleErrors.length) console.error(run.consoleErrors.join('\n'))
  process.exit(1)
})
