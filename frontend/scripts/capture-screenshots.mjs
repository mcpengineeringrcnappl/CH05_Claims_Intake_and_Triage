import { chromium } from 'playwright'
import { mkdir } from 'node:fs/promises'
import { resolve } from 'node:path'

const base = process.env.WORKBENCH_URL ?? 'http://localhost:5178'
const output = resolve('../docs/screenshots')
await mkdir(output, { recursive: true })
const browser = await chromium.launch({ headless: true })
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1, reducedMotion: 'reduce' })
const failures = []
page.on('pageerror', (error) => failures.push(error.message))

async function capture(route, file, fullPage = true) {
  if (route) await page.goto(`${base}${route}`, { waitUntil: 'networkidle' })
  await page.locator('h1').first().waitFor()
  const style = fullPage ? await page.addStyleTag({ content: '.topbar{position:static!important;backdrop-filter:none!important}' }) : null
  await page.screenshot({ path: resolve(output, file), fullPage, animations: 'disabled' })
  if (style) await style.evaluate((element) => element.remove())
  console.log(`Captured ${file}`)
}

try {
  await capture('/', '01-claims-dashboard.png')
  await page.getByRole('button', { name: 'Run claim triage' }).click()
  await page.getByRole('region', { name: 'Claim triage result' }).waitFor()
  await capture(null, '02-claim-triage.png')
  await page.getByRole('button', { name: 'Preview local draft' }).click()
  await page.getByRole('heading', { name: 'Inspect before deciding' }).waitFor()
  await capture(null, '03-claim-draft-preview.png')
  await capture('/capabilities', '04-mcp-capabilities.png')
  await capture('/jsonrpc', '05-jsonrpc-envelope-lab.png')
  await capture('/knowledge/about', '06-about-project.png')
  await capture('/knowledge/architecture', '07-architecture.png')
  await capture('/knowledge/code', '08-explain-the-code.png')
  await capture('/knowledge/tools', '09-tools-and-frameworks.png')
  await capture('/knowledge/glossary', '10-term-glossary.png')
  await capture('/quiz', '11-check-understanding.png')
  await capture('/api', '12-api-explorer.png')
  await page.goto(`${base}/docs/`, { waitUntil: 'networkidle' })
  await page.locator('.swagger-ui .opblock').first().waitFor()
  await page.screenshot({ path: resolve(output, '13-swagger.png'), fullPage: true, animations: 'disabled' })
  await page.goto(`${base}/`, { waitUntil: 'networkidle' })
  await page.getByLabel('Demo identity').selectOption('demo-admin')
  await page.getByRole('link', { name: 'Capability policy' }).waitFor()
  await capture('/admin', '14-admin-observability.png')
  await page.setViewportSize({ width: 390, height: 844 })
  await capture('/', '15-claims-mobile.png')
  if (failures.length) throw new Error(`Browser errors: ${failures.join('; ')}`)
} finally {
  await browser.close()
}
