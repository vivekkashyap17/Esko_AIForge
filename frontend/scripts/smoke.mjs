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
import { existsSync, mkdirSync, readFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const SAMPLES = resolve(ROOT, '..', 'samples')
const args = process.argv.slice(2)
const LIVE = args.includes('--live')
const outIdx = args.indexOf('--out')
const OUT = resolve(outIdx >= 0 && args[outIdx + 1] ? args[outIdx + 1] : join(tmpdir(), 'revbrief-smoke'))
const PORT = 5199
const FINALIZE_TIP = 'Answer all required questions and accept or reject every row first.'

const CHROME_CANDIDATES = [process.env.CHROME_PATH, '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium',
  '/usr/bin/chromium-browser', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  'C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe']

const consoleErrors = []
const warnings = []
let allowNetwork404 = false
let passed = 0
const log = (m) => console.log(`  ✓ ${m}`)

function check(cond, msg) {
  if (!cond) throw new Error(`CHECK FAILED: ${msg}`)
  passed += 1
  log(msg)
}

async function main() {
  mkdirSync(OUT, { recursive: true })
  const server = await createServer({ root: ROOT, mode: LIVE ? 'development' : 'mock', logLevel: 'warn', server: { port: PORT, strictPort: true } })
  await server.listen()
  const BASE = `http://localhost:${PORT}`
  const executablePath = CHROME_CANDIDATES.find((p) => p && existsSync(p))
  const browser = await chromium.launch({ headless: !args.includes('--headed'), ...(executablePath ? { executablePath } : { channel: 'chrome' }) })
  const context = await browser.newContext({ viewport: { width: 1366, height: 768 }, acceptDownloads: true })
  await context.grantPermissions(['clipboard-read', 'clipboard-write'], { origin: BASE })
  const page = await context.newPage()
  page.on('console', (m) => {
    const text = m.text()
    if (m.type() === 'error') {
      if (allowNetwork404 && /status of 404/.test(text)) return
      consoleErrors.push(`[console.error] ${text}`)
    } else if (m.type() === 'warning') warnings.push(text)
  })
  page.on('pageerror', (e) => consoleErrors.push(`[pageerror] ${e.message}`))
  const shot = async (name) => {
    await page.waitForTimeout(350) // let transitions / slide-ins finish
    await page.screenshot({ path: join(OUT, `${name}.png`) })
  }
  const row = (id) => page.locator(`tbody[data-row-id="${id}"]`)
  const status = (id) => row(id).getAttribute('data-status')

  try {
    console.log(`Mode: ${LIVE ? 'LIVE (backend :8000)' : 'MOCK (src/mocks)'} · Chrome: ${executablePath ?? 'channel chrome'} · screenshots: ${OUT}`)

    console.log('\n[1] Upload page')
    await page.goto(`${BASE}/`)
    await page.getByRole('heading', { name: /Turn a change email/ }).waitFor()
    check(await page.getByText('Mock data', { exact: true }).count() === (LIVE ? 0 : 1), `mode pill correct (${LIVE ? 'none' : '"Mock data"'})`)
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

    console.log('\n[2] Generate brief with uploaded sample files')
    await page.setInputFiles('input[aria-label="Drop current artwork PDF"]', join(SAMPLES, 'artwork_480g.pdf'))
    await page.setInputFiles('input[aria-label="Drop spec sheet XLSX"]', join(SAMPLES, 'spec_sheet.xlsx'))
    await page.locator('textarea').fill(readFileSync(join(SAMPLES, 'email.txt'), 'utf8'))
    await page.getByRole('button', { name: 'Generate brief' }).click()
    await page.waitForURL(/\/analyzing$/)
    check(true, 'Generate → Analyzing page')
    await page.waitForURL(/\/review$/, { timeout: 120_000 })
    await page.locator('tbody[data-row-id]').first().waitFor({ timeout: 10_000 })
    check(await page.locator('tbody[data-row-id]').count() > 0, 'upload flow reaches Review with rows')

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
    await row('R1').waitFor()
    const nRows = await page.locator('tbody[data-row-id]').count()
    check(nRows >= 10, `brief table shows ${nRows} rows`)
    for (const h of ['Element', 'Current value', 'New value', 'Location']) check(await page.getByRole('columnheader', { name: h }).count() === 1, `column "${h}"`)
    for (const b of ['Requested in email', 'AI-inferred']) check(await page.getByText(b, { exact: true }).first().isVisible(), `badge "${b}"`)
    check(await page.getByText('Not found on artwork — please check').first().isVisible(), 'not-found chip visible (R12)')
    check(await page.locator('[data-testid="needs-input"]').count() > 0, '"Needs your input" cells present')
    const fits = await page.evaluate(() => ({ w: document.documentElement.scrollWidth <= innerWidth, h: document.documentElement.scrollHeight <= innerHeight }))
    check(fits.w && fits.h, 'Review fits 1366×768 with no page scroll')
    const fin = await page.getByRole('button', { name: 'Finalize brief' }).boundingBox()
    check(fin && fin.y + fin.height <= 768, 'Finalize button visible without scrolling')
    await shot('04-review')

    await row('R1').locator('td').nth(1).click()
    await page.waitForTimeout(700)
    check(await page.locator('g[data-pin="R1"][data-selected="true"]').count() >= 1, 'click row R1 → pin R1 selected (zoomed)')
    check(await page.locator('.pin-pulse').count() >= 1, 'selected pin pulses')
    await shot('05-row-selected')
    await page.getByRole('button', { name: 'Fit page' }).click()
    await page.waitForTimeout(400)
    await page.locator('g[data-pin="R10"] circle').last().click({ force: true })
    check(await row('R10').getAttribute('aria-selected') === 'true', 'click pin R10 → row R10 selected')
    await page.locator('g[data-pin="R10"] circle').last().hover({ force: true })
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
    await row('R2').getByRole('button', { name: 'Accept' }).click()
    await page.waitForFunction(() => document.querySelector('tbody[data-row-id="R2"]')?.dataset.status === 'accepted')
    check(true, 'accept R2')
    await row('R3').getByRole('button', { name: 'Edit' }).click()
    await row('R3').getByLabel('New value').fill('About 11 servings per container')
    await row('R3').getByLabel('Note').fill('checked with R&D')
    await shot('07-edit')
    await row('R3').getByRole('button', { name: 'Save' }).click()
    await page.waitForFunction(() => document.querySelector('tbody[data-row-id="R3"]')?.dataset.status === 'edited')
    check(await row('R3').locator('[data-badge="edited"]').isVisible(), 'edit R3 → "Edited by user" badge')
    await row('R12').getByRole('button', { name: 'Reject' }).click()
    await page.waitForFunction(() => document.querySelector('tbody[data-row-id="R12"]')?.dataset.status === 'rejected')
    check((await row('R12').locator('td').nth(1).getAttribute('class')).includes('line-through'), 'reject R12 → strikethrough')
    await row('R12').getByRole('button', { name: 'Undo reject' }).click()
    await page.waitForFunction(() => document.querySelector('tbody[data-row-id="R12"]')?.dataset.status === 'pending')
    check(true, 'undo reject → pending')
    await row('R12').getByRole('button', { name: 'Reject' }).click()
    await page.waitForFunction(() => document.querySelector('tbody[data-row-id="R12"]')?.dataset.status === 'rejected')
    check(await row('R4').getByRole('button', { name: 'Accept' }).isDisabled(), 'needs-input row R4 cannot be accepted')

    const finBtn = page.getByRole('button', { name: 'Finalize brief' })
    check(await finBtn.isDisabled(), 'Finalize disabled while rows pending')
    await finBtn.locator('..').hover()
    check(await page.getByText(FINALIZE_TIP).isVisible(), 'Finalize tooltip wording')
    await shot('08-finalize-tooltip')

    await page.getByRole('button', { name: /Accept all high-confidence/ }).click()
    await page.waitForTimeout(500)
    const accepted = await page.$$eval('tbody[data-status="accepted"] [role="meter"]', (els) => els.map((e) => Number(e.getAttribute('aria-valuenow'))))
    check(accepted.length > 1 && accepted.every((v) => v >= 85), `bulk accept: ${accepted.length} accepted, all ≥ 85%`)
    const lowPending = await page.$$eval('tbody[data-status="pending"] [role="meter"]', (els) => els.map((e) => Number(e.getAttribute('aria-valuenow'))))
    check(lowPending.some((v) => v < 85), 'rows < 85% left pending')

    console.log('\n[6] Questions')
    await page.getByRole('button', { name: 'Answer', exact: true }).click()
    const drawer = page.getByRole('dialog', { name: 'Questions' })
    check(await drawer.isVisible(), 'question drawer opens')
    check(await drawer.getByText('Why we ask:').count() >= 4, '"Why we ask" on every card')
    await shot('09-questions')
    for (const card of await drawer.locator('section[data-question-id]').all()) await card.getByRole('radio').first().click()
    await drawer.getByLabel('Answer for Q1').fill('calories 240, sugars 8 g')
    await drawer.getByRole('button', { name: 'Submit answers' }).click()
    await drawer.waitFor({ state: 'detached' })
    check(await page.locator('tbody.animate-flash').count() > 0, 'updated rows flash after answers')
    check(await page.getByText('All required questions answered').isVisible(), 'banner: all required answered')
    check(await row('R4').getByText('From your answer').isVisible(), 'R4 now "From your answer"')
    await shot('10-after-answers')

    for (const id of await page.$$eval('tbody[data-status="pending"]', (els) => els.map((e) => e.dataset.rowId))) {
      const acc = row(id).getByRole('button', { name: 'Accept' })
      await ((await acc.isDisabled()) ? row(id).getByRole('button', { name: 'Reject' }) : acc).click()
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
    await page.locator('tr[data-verify-row]').first().waitFor()
    check(await page.locator('tr[data-verify-row]').count() > 0, 'verification results table')
    check(await page.getByRole('heading', { name: 'Unexpected changes' }).isVisible(), 'unexpected changes section')
    await shot('12-verify')

    console.log('\n[9] Refresh keeps decisions + error states')
    await page.goto(`${BASE}/jobs/${jobId}/review`)
    await row('R12').waitFor()
    check(await status('R12') === 'rejected' && await status('R3') === 'edited', 'decisions survive page refresh')
    check(await page.getByText('Brief finalized').isVisible(), 'finalized state shown on Review')
    allowNetwork404 = true
    await page.goto(`${BASE}/jobs/doesnotexist/review`)
    await page.getByRole('alert').waitFor()
    check(await page.getByText(/not found/i).first().isVisible(), 'unknown job → clear error, not blank')
    await shot('13-unknown-job')
    allowNetwork404 = false
    await page.goto(`${BASE}/no/such/page`)
    check(await page.getByRole('heading', { name: 'Page not found' }).isVisible(), 'unknown route → Page not found')
  } finally {
    await browser.close()
    await server.close()
  }

  console.log(`\n${passed} checks passed · ${warnings.length} console warnings · ${consoleErrors.length} console errors`)
  warnings.forEach((w) => console.log(`  warn: ${w}`))
  if (consoleErrors.length) {
    consoleErrors.forEach((e) => console.log(`  ${e}`))
    process.exitCode = 1
  } else {
    console.log('NO CONSOLE ERRORS')
  }
}

main().catch((e) => {
  console.error(`\nSMOKE FAILED: ${e.message}`)
  if (consoleErrors.length) console.error(consoleErrors.join('\n'))
  process.exit(1)
})
