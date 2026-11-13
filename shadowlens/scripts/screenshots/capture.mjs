// Full-page screenshots of every dashboard screen at desktop and phone width,
// for before/after UI reviews (issue #67). Run inside the Playwright Docker
// image; see README.md in this folder.
//
//   node capture.mjs --label before
//
// Env: SL_BASE_URL (default http://localhost:5173), SL_EMAIL, SL_PASSWORD.
// Writes ../../.impeccable/review/<label>/<screen>-<width>.png

import { mkdirSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright'

const args = process.argv.slice(2)
const labelIndex = args.indexOf('--label')
const label = labelIndex >= 0 ? args[labelIndex + 1] : null
if (!label || !/^[\w-]+$/.test(label)) {
  console.error('Usage: node capture.mjs --label <name>   (letters, digits, - and _ only)')
  process.exit(2)
}

const base = (process.env.SL_BASE_URL || 'http://localhost:5173').replace(/\/$/, '')
const email = process.env.SL_EMAIL
const password = process.env.SL_PASSWORD
if (!email || !password) {
  console.error('Set SL_EMAIL and SL_PASSWORD to an admin account (see README.md).')
  process.exit(2)
}

const here = dirname(fileURLToPath(import.meta.url))
const outDir = resolve(here, '../../.impeccable/review', label)
mkdirSync(outDir, { recursive: true })

const WIDTHS = [1440, 390]
const browser = await chromium.launch()
let count = 0

async function shoot(page, name, width) {
  // Let fonts and data settle: network idle, then one more frame.
  await page.waitForLoadState('networkidle')
  await page.evaluate(() => document.fonts.ready)
  await page.waitForTimeout(300)
  const file = join(outDir, `${name}-${width}.png`)
  await page.screenshot({ path: file, fullPage: true })
  count += 1
  console.log(`  ${name}-${width}.png`)
}

try {
  for (const width of WIDTHS) {
    const context = await browser.newContext({ viewport: { width, height: width > 600 ? 900 : 844 } })
    const page = await context.newPage()

    // Signed out first: the sign-in screen.
    await page.goto(`${base}/`)
    await shoot(page, 'sign-in', width)

    // Sign in from the page so the session cookie lands in this context.
    const status = await page.evaluate(async ([e, p]) => {
      const response = await fetch('/api/auth/login', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: e, password: p }),
      })
      return response.status
    }, [email, password])
    if (status !== 200) throw new Error(`Sign-in failed (${status})`)

    // Reload so the signed-in app adds the active organisation header to fetch;
    // otherwise the list comes from the default organisation and the detail 404s.
    await page.reload(); await page.waitForLoadState('networkidle')
    const firstId = await page.evaluate(async () => {
      const response = await fetch('/api/transcripts')
      const items = response.ok ? await response.json() : []
      return items.length ? items[0].id : null
    })

    const screens = [
      ['needs-attention', '/'],
      ['transcripts', '/transcripts'],
      ['transcript-detail', firstId == null ? null : `/transcripts/${firstId}`],
      ['incidents', '/incidents'],
      ['trends', '/trends'],
      ['findings-report', '/reports/findings'],
      ['upload', '/upload'],
      ['organisation', '/organisation'],
    ]
    for (const [name, path] of screens) {
      if (!path) { console.log(`  ${name}: skipped (no transcripts)`); continue }
      await page.goto(`${base}${path}`)
      await shoot(page, name, width)
    }
    await context.close()
  }
  await contactSheet()
} finally {
  await browser.close()
}
console.log(`${count} screenshots in ${outDir} (overview: _sheet.png)`)

// One labelled overview image of every screenshot, to check a run at a glance.
async function contactSheet() {
  const { readdirSync, readFileSync } = await import('node:fs')
  const files = readdirSync(outDir).filter(f => f.endsWith('.png') && !f.startsWith('_')).sort()
  const tiles = files.map(f => {
    const data = readFileSync(join(outDir, f)).toString('base64')
    return `<figure><img src="data:image/png;base64,${data}"><figcaption>${f}</figcaption></figure>`
  }).join('')
  const page = await browser.newPage({ viewport: { width: 1800, height: 900 } })
  await page.setContent(`<style>body{margin:12px;font:14px sans-serif;display:grid;grid-template-columns:repeat(6,1fr);gap:10px}
    figure{margin:0}img{width:100%;height:260px;object-fit:cover;object-position:top;border:1px solid #ccc}</style>${tiles}`)
  await page.screenshot({ path: join(outDir, '_sheet.png'), fullPage: true })
  await page.close()
}
