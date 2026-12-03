#!/usr/bin/env node
// P7 QA, browser part not covered by smoke.mjs (TEST.md §6): A1 step ticking, A8 evidence,
// D1–D6 through the real Upload form, F1 Verify with a revised PDF, E1 pins, and the UI re-tests
// of BUG-01/02/04/05/08/09/10 (P8).
// Needs the backend on :8000. Screenshots go to --out (default ../qa/img).
//   npm run qa:ui -- --revised /path/revised_artwork.pdf      (made by qa/qa_api_checks.py)
import { chromium } from 'playwright-core'
import { createServer } from 'vite'
import { existsSync, mkdirSync, readFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createRunner, findChrome, pageHelpers } from './smoke-lib.mjs'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const SAMPLES = resolve(ROOT, '..', 'samples')
const args = process.argv.slice(2)
const opt = (name, dflt) => (args.includes(name) ? args[args.indexOf(name) + 1] : dflt)
const OUT = resolve(opt('--out', resolve(ROOT, '..', 'qa', 'img')))
const REVISED = opt('--revised', null)
const PORT = 5196
const run = createRunner()
const { check } = run

async function main() {
  mkdirSync(OUT, { recursive: true })
  const server = await createServer({ root: ROOT, mode: 'development', logLevel: 'warn', server: { port: PORT, strictPort: true } })
  await server.listen()
  const BASE = `http://localhost:${PORT}`
  const executablePath = findChrome()
  const browser = await chromium.launch({ ...(executablePath ? { executablePath } : { channel: 'chrome' }) })
  const page = await browser.newPage({ viewport: { width: 1366, height: 768 } })
  run.watch(page)
  const { row, shot, status, waitStatus } = pageHelpers(page, OUT, { jpeg: true }) // JPEG keeps qa/img small in git
  const upload = async (emailFile, { spec = false, pdf = join(SAMPLES, 'artwork_480g.pdf') } = {}) => {
    await page.goto(`${BASE}/`)
    await page.setInputFiles('input[aria-label="Drop current artwork PDF"]', pdf)
    if (spec) await page.setInputFiles('input[aria-label="Drop spec sheet XLSX"]', join(SAMPLES, 'spec_sheet.xlsx'))
    await page.locator('textarea').fill(readFileSync(emailFile, 'utf8'))
    await page.getByRole('button', { name: 'Generate brief' }).click()
  }
  const toReview = async () => {
    await page.waitForURL(/\/review$/, { timeout: 120_000 })
    await page.locator('table[aria-label="Revision brief"], [data-testid="brief-empty"]').first().waitFor()
    await page.waitForTimeout(300)
  }

  try {
    console.log('[A1] demo: analysis steps + time')
    await page.goto(`${BASE}/`)
    const t0 = Date.now()
    await page.getByRole('button', { name: 'Try with sample files' }).click()
    await page.waitForURL(/\/analyzing$/)
    const seen = new Set()
    while (!/\/review$/.test(page.url()) && Date.now() - t0 < 120_000) {
      const states = await page.$$eval('ol[aria-label="Analysis steps"] li', (els) => els.map((e) => e.dataset.state).join('')).catch(() => '')
      if (states) seen.add(states)
      await page.waitForTimeout(100)
    }
    await toReview()
    check(true, `demo → Review in ${((Date.now() - t0) / 1000).toFixed(1)} s; distinct step states seen: ${seen.size}`)
    const jobId = page.url().split('/jobs/')[1].split('/')[0]
    await shot('A-review')

    console.log('[A8] tagline evidence: text-fit note')
    const tagId = await page.$$eval('tbody[data-row-id]', (els) => els.find((e) => /Tagline/.test(e.innerText))?.dataset.rowId)
    await row(tagId).getByTestId('source-button').click()
    const pop = page.getByRole('dialog', { name: `Evidence for ${tagId}` })
    check(/fit|longer|char/i.test(await pop.innerText()), `${tagId} evidence shows the text-fit note`)
    await shot('A8-evidence')
    await page.keyboard.press('Escape')

    console.log('[E1] pins at "Fit page"')
    await page.getByRole('button', { name: 'Fit page' }).click()
    await page.waitForTimeout(400)
    const boxes = await page.$$eval('g[data-pin] circle:not(.pin-pulse)', (els) => els.map((e) => e.getBoundingClientRect()).map((r) => [r.x + r.width / 2, r.y + r.height / 2, r.width]))
    const overlaps = boxes.flatMap((a, i) => boxes.slice(i + 1).filter((b) => Math.hypot(a[0] - b[0], a[1] - b[1]) < a[2])).length
    check(boxes.length > 0 && overlaps === 0, `${boxes.length} pins, ${overlaps} overlapping pair(s) at fit zoom (BUG-09)`)

    const rowIdOf = (re) => page.$$eval('tbody[data-row-id]', (els, src) => els.find((e) => new RegExp(src).test(e.innerText))?.dataset.rowId, re.source)
    const newValue = async (id) => (await row(id).locator('td').nth(3).innerText()).trim()
    const answerInDrawer = async (pairs) => { // [[question id, exact option], …] in one Submit
      await page.getByRole('button', { name: 'Answer', exact: true }).click()
      for (const [q, opt] of pairs) {
        await page.getByRole('dialog', { name: 'Questions' }).getByRole('region', { name: `Question ${q}` }).getByRole('radio', { name: opt, exact: true }).click()
      }
      await page.getByRole('button', { name: 'Submit answers' }).click()
      await page.getByRole('dialog', { name: 'Questions' }).waitFor({ state: 'detached' })
      await page.waitForTimeout(1200)
    }

    console.log('[BUG-01] answer Q7 "About 7" then Q10 "600 g" in the drawer')
    const servId = await rowIdOf(/Servings per container/)
    for (const pair of [['Q7', 'About 7'], ['Q10', '600 g']]) {
      await answerInDrawer([pair])
      console.log(`    after ${pair[0]}="${pair[1]}": ${servId} → ${await newValue(servId)}`)
    }
    const serv = await newValue(servId)
    check(/About 7 servings/.test(serv), `BUG-01 re-test: ${servId} keeps "${serv}" after Q10`)
    await row(servId).locator('td').nth(1).click()
    await shot('BUG-01-servings')

    console.log('[P8] BUG-08 / BUG-02 / BUG-04 / BUG-10 in the UI')
    const nwId = await rowIdOf(/Net weight/)
    await row(nwId).getByRole('button', { name: 'Accept', exact: true }).click()
    await waitStatus(nwId, 'accepted')
    await answerInDrawer([['Q10', '480g'], ['Q1', 'Keep current values — R&D confirmed no change'], ['Q5', 'Keep the claim']])
    check(await status(nwId) === 'pending' && /480g/.test(await newValue(nwId)),
      `BUG-08 re-test: accepted ${nwId}, then Q10 → "${await newValue(nwId)}", back to ${await status(nwId)}`)
    const keepIds = await page.$$eval('tbody[data-row-id]', (els) => els.filter((e) => e.querySelector('[data-value-tag="NO CHANGE"]')).map((e) => e.dataset.rowId))
    const tagCls = await page.locator('[data-value-tag="NO CHANGE"]').first().getAttribute('class')
    check(keepIds.length >= 3 && !/need-/.test(tagCls), `BUG-02/04/10 re-test: NO CHANGE tag (neutral) on ${keepIds.join(', ')}`)
    const claimId = await rowIdOf(/NO ADDED SUGAR/)
    check(keepIds.includes(claimId) && await row(claimId).getByRole('button', { name: 'Accept', exact: true }).isEnabled(),
      `BUG-02 re-test: ${claimId} "Keep the claim" → NO CHANGE, Accept enabled`)
    await row(keepIds[0]).locator('td').nth(1).click()
    await shot('P8-no-change-rows')
    await answerInDrawer([['Q10', '600 g']]) // back to the email weight, so F1 below verifies 600g

    console.log('[D2] conflict.txt')
    await upload(join(SAMPLES, 'email_variants', 'conflict.txt'))
    await toReview()
    await page.getByRole('button', { name: 'Answer', exact: true }).click()
    const conflict = page.getByRole('dialog', { name: 'Questions' }).locator('section').filter({ hasText: 'Conflict' }).filter({ hasText: /500/ })
    check(await conflict.count() > 0, 'conflict question card (500 g vs 600 g) with "Why we ask"')
    await conflict.first().scrollIntoViewIfNeeded()
    await shot('D2-conflict')
    await page.keyboard.press('Escape')

    console.log('[D3] missing_info.txt')
    await upload(join(SAMPLES, 'email_variants', 'missing_info.txt'))
    await toReview()
    const tag3 = await page.$$eval('tbody[data-row-id]', (els) => els.find((e) => /Tagline/.test(e.innerText))?.dataset.rowId)
    check(await row(tag3).getByTestId('needs-input').count() === 1, `tagline ${tag3}: "Needs your input", no invented copy`)
    await row(tag3).locator('td').nth(1).click()
    await shot('D3-missing-info')

    console.log('[D4] irrelevant.txt')
    await upload(join(SAMPLES, 'email_variants', 'irrelevant.txt'))
    await toReview()
    check(await page.getByText('No changes found. Check the email text.').isVisible(), 'empty state "No changes found. Check the email text."')
    await shot('D4-irrelevant')

    console.log('[D5] email without spec sheet')
    await upload(join(SAMPLES, 'email.txt'))
    await toReview()
    const more = page.getByRole('button', { name: /^\+\d+ more$/ })
    if (await more.count()) await more.click()
    const warnText = await page.getByRole('status', { name: 'Warnings' }).innerText().catch(() => '')
    check(!/Spec sheet/.test(warnText) && await page.locator('tbody[data-row-id]').count() > 0, 'no spec → rows, no spec warnings')

    console.log('[D1] low-confidence rows flagged (email with a change the rules cannot fully resolve)')
    const form = new FormData()
    form.append('email_text', 'Hi team,\nPlease change the net weight from 480 g to 600 g.\nThanks')
    form.append('artwork', new Blob([readFileSync(join(SAMPLES, 'artwork_480g.pdf'))], { type: 'application/pdf' }), 'artwork.pdf')
    const d1 = await (await fetch(`${BASE}/api/jobs`, { method: 'POST', body: form })).json()
    await fetch(`${BASE}/api/jobs/${d1.job_id}/analyze`, { method: 'POST' })
    await page.goto(`${BASE}/jobs/${d1.job_id}/review`)
    await page.locator('tbody[data-row-id]').first().waitFor()
    const levels = await page.$$eval('[role="meter"][aria-label="Confidence"]', (els) => els.map((e) => `${e.getAttribute('aria-valuenow')}%:${e.dataset.level}`))
    check(levels.some((l) => /:(medium|low)$/.test(l)), `confidence meters ${levels.join(', ')} (amber < 80 %, red < 50 %)`)
    await shot('D1-low-confidence')

    console.log('[D6] bad uploads through the form')
    run.allow400 = true // the browser logs the expected 400 responses
    await upload(join(SAMPLES, 'email.txt'), { pdf: { name: 'notes.pdf', mimeType: 'application/pdf', buffer: Buffer.from('hello, not a pdf') } })
    await page.getByRole('alert').filter({ hasText: /PDF/ }).waitFor()
    check(await page.getByText('Artwork must be a PDF file.').isVisible(), 'text file named .pdf → "Artwork must be a PDF file." (from the server)')
    await upload(join(SAMPLES, 'email.txt'), { pdf: { name: 'broken.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.7\n broken') } })
    const msg = await page.getByRole('alert').filter({ hasText: /Could not read/ }).innerText()
    check(/Could not read the artwork PDF/.test(msg), 'broken PDF → error shown, no crash')
    check(!/\/jobs\/|\/tmp\/|Error/.test(msg), `BUG-05 re-test: no server path in "${msg.trim().slice(0, 90)}"`)
    await shot('BUG-05-broken-pdf')
    run.allow400 = false

    if (REVISED && existsSync(REVISED)) {
      console.log('[F1] Verify with the revised artwork')
      await page.goto(`${BASE}/jobs/${jobId}/review`)
      await page.locator('tbody[data-row-id]').first().waitFor()
      for (const id of await page.$$eval('tbody[data-row-id]', (els) => els.filter((e) => /Requested in email|From your answer/.test(e.innerText) && e.dataset.status === 'pending').map((e) => e.dataset.rowId))) {
        const acc = row(id).getByRole('button', { name: 'Accept', exact: true })
        if (await acc.isEnabled()) await acc.click()
      }
      await page.goto(`${BASE}/jobs/${jobId}/verify`)
      await page.setInputFiles('input[aria-label="Drop revised artwork PDF"]', REVISED)
      await page.getByRole('button', { name: 'Check revision' }).click()
      await page.locator('tr[data-verify-row]').first().waitFor({ timeout: 60_000 })
      const summary = await page.getByText(/applied · .* not applied/).first().innerText()
      check(/[1-9]\d* applied/.test(summary), `verify summary: ${summary}`)
      check(/Allergen/i.test(await page.getByRole('region', { name: 'Unexpected changes' }).innerText()), 'removed allergen statement flagged in red')
      await shot('F1-verify')
    }
  } finally {
    await browser.close()
    await server.close()
  }
  run.report()
}

main().catch((e) => {
  console.error(`\nQA-UI FAILED: ${e.message}`)
  process.exit(1)
})
