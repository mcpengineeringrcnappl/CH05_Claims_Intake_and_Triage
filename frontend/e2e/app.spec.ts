import { expect, test } from '@playwright/test'

async function runTriage(page) {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: /Claims that can be traced/i })).toBeVisible()
  await page.getByRole('button', { name: 'Run claim triage' }).click()
  await expect(page.getByRole('region', { name: 'Claim triage result' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Evidence checklist' })).toBeVisible()
}

test('correlated claims intake returns policy and evidence provenance', async ({ page }) => {
  await runTriage(page)
  await expect(page.getByText('JSON-RPC request ID')).toBeVisible()
  await expect(page.getByText('Policy POL-AUTO-100')).toBeVisible()
  await expect(page.getByText(/API correlation/)).toBeVisible()
})

test('JSON-RPC validation preserves request ID and rejects invalid versions', async ({ page, request }) => {
  await page.goto('/jsonrpc')
  await page.getByLabel('Request ID').fill('claims-rpc-99')
  await page.getByRole('button', { name: 'Validate envelope' }).click()
  await expect(page.getByText('claims-rpc-99')).toBeVisible()
  const invalid = await request.post('http://localhost:8005/api/v1/jsonrpc/validate', {
    headers: { Authorization: 'Bearer demo-adjuster', 'X-Requested-With': 'claims-intake' },
    data: { jsonrpc: '1.0', id: 8, method: 'tools/call', params: {} },
  })
  expect(invalid.status()).toBe(422)
})

test('claim draft requires preview then adjuster approval', async ({ page }) => {
  await runTriage(page)
  await page.getByRole('button', { name: 'Preview local draft' }).click()
  await expect(page.getByRole('heading', { name: 'Inspect before deciding' })).toBeVisible()
  await expect(page.getByText(/No claim has been submitted/)).toBeVisible()
  await page.getByRole('button', { name: 'Approve local draft' }).click()
  await expect(page.getByRole('status').filter({ hasText: /Local claim draft CLM-D-/ })).toBeVisible()
  await page.getByRole('link', { name: 'Claim history' }).click()
  await expect(page.getByText(/CLM-D-/)).toBeVisible()
})

test('MCP discovery, API Explorer, Swagger and all seven-question topics work', async ({ page }) => {
  await page.goto('/capabilities')
  await expect(page.getByRole('heading', { name: 'Claims capabilities' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'policy lookup' })).toBeVisible()
  await page.goto('/api')
  await expect(page.getByText(/Claims Intake and Triage API/i)).toBeVisible()
  await expect(page.getByText('/api/v1/jsonrpc/validate').first()).toBeVisible()
  await page.goto('/docs/')
  await expect(page.locator('.swagger-ui .opblock').first()).toBeVisible()
  await page.goto('/quiz')
  await expect(page.locator('.quiz-question')).toHaveCount(7)
})

test('policyholder cannot preview and mobile pages have no horizontal overflow', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Demo identity').selectOption('demo-policyholder')
  await runTriage(page)
  await expect(page.getByRole('button', { name: 'Preview local draft' })).toHaveCount(0)
  for (const width of [1440, 390, 320]) {
    await page.setViewportSize({ width, height: 900 })
    for (const route of ['/', '/knowledge/about', '/knowledge/architecture', '/knowledge/code', '/knowledge/tools', '/jsonrpc', '/quiz', '/api']) {
      await page.goto(route)
      await expect(page.locator('h1').first()).toBeVisible()
      expect(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), `${route} overflows at ${width}px`).toBe(false)
    }
  }
  expect(await page.locator('.sidebar-bottom a').last().textContent()).toContain('Check My Understanding')
})
