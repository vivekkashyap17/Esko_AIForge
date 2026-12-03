// Helpers for scripts/smoke.mjs: Chrome lookup, check counter, console capture, page helpers.
import { existsSync } from 'node:fs'
import { join } from 'node:path'

const CHROME_CANDIDATES = [process.env.CHROME_PATH, '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium',
  '/usr/bin/chromium-browser', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  'C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe']

export const findChrome = () => CHROME_CANDIDATES.find((p) => p && existsSync(p))

/** Check counter + console capture. `allow404` / `allow400` silence the browser's own network
 * log line for requests a step expects to fail (unknown job, rejected upload). */
export function createRunner() {
  const r = { passed: 0, consoleErrors: [], warnings: [], allow404: false, allow400: false }
  r.check = (cond, msg) => {
    if (!cond) throw new Error(`CHECK FAILED: ${msg}`)
    r.passed += 1
    console.log(`  ✓ ${msg}`)
  }
  r.watch = (page) => {
    page.on('console', (m) => {
      const text = m.text()
      if (m.type() === 'error') {
        if (r.allow404 && /status of 404/.test(text)) return
        if (r.allow400 && /status of 400/.test(text)) return
        r.consoleErrors.push(`[console.error] ${text}`)
      } else if (m.type() === 'warning') r.warnings.push(text)
    })
    page.on('pageerror', (e) => r.consoleErrors.push(`[pageerror] ${e.message}`))
  }
  r.report = () => {
    console.log(`\n${r.passed} checks passed · ${r.warnings.length} console warnings · ${r.consoleErrors.length} console errors`)
    r.warnings.forEach((w) => console.log(`  warn: ${w}`))
    if (r.consoleErrors.length) {
      r.consoleErrors.forEach((e) => console.log(`  ${e}`))
      process.exitCode = 1
    } else {
      console.log('NO CONSOLE ERRORS')
    }
  }
  return r
}

export function pageHelpers(page, outDir, { jpeg = false } = {}) {
  const row = (id) => page.locator(`tbody[data-row-id="${id}"]`)
  return {
    row,
    status: (id) => row(id).getAttribute('data-status'),
    shot: async (name) => {
      await page.waitForTimeout(350) // let transitions / slide-ins finish
      await page.screenshot(jpeg ? { path: join(outDir, `${name}.jpg`), type: 'jpeg', quality: 80 } : { path: join(outDir, `${name}.png`) })
    },
    waitStatus: (id, st) => page.waitForFunction(([rid, want]) => document.querySelector(`tbody[data-row-id="${rid}"]`)?.dataset.status === want, [id, st]),
    // Rows are picked from what is on screen, so the same walk works on mock data and the real pipeline.
    rowsInfo: () => page.$$eval('tbody[data-row-id]', (els) => els.map((e) => ({
      id: e.dataset.rowId,
      status: e.dataset.status,
      needs: Boolean(e.querySelector('[data-testid="needs-input"]')),
      conf: Number(e.querySelector('[role="meter"]')?.getAttribute('aria-valuenow') ?? 0),
      pin: Boolean(document.querySelector(`g[data-pin="${e.dataset.rowId}"]`)),
    }))),
  }
}
