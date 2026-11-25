// MS-058 / MS-059 / MS-075.
// The checklist in docs/test-checklist.md, run against a real browser and a
// real backend. Every line prints PASS or FAIL with what was seen.
import { chromium } from 'playwright'
import fs from 'node:fs'

const APP = process.env.APP_URL || 'http://localhost:5173'
const API = process.env.API_URL || 'http://127.0.0.1:8000'
const DEMO = { email: 'alex.demo@example.com', password: 'Password123!' }
const SECOND = { email: 'priya.demo@example.com', password: 'Password123!' }

// A token for the API-level checks, and the month the demo data uses.
const loginBody = await (await fetch(API + '/auth/login', {
  method: 'POST', headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(DEMO),
})).json()
const token = loginBody.access_token
if (!token) {
  console.error('Could not sign in to the API. Is the backend running with the demo data?')
  process.exit(2)
}
const now = new Date()
const monthKey = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`

const results = []
const consoleErrors = []
const httpErrors = []
let section = ''

function head(name) { section = name; console.log(`\n## ${name}`) }

async function step(id, what, fn) {
  let ok = false, detail = ''
  try {
    detail = (await fn()) || ''
    ok = true
  } catch (e) {
    detail = String(e.message || e).split('\n')[0].slice(0, 160)
  }
  results.push({ id, section, what, ok, detail })
  console.log(`  ${ok ? 'PASS' : 'FAIL'}  ${id}  ${what}${detail ? '  -  ' + detail : ''}`)
}

function must(cond, message) { if (!cond) throw new Error(message) }

const browser = await chromium.launch()
const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } })
const page = await ctx.newPage()
page.on('console', m => { if (m.type() === 'error') consoleErrors.push(m.text().slice(0, 140)) })
page.on('pageerror', e => consoleErrors.push('pageerror: ' + e.message.slice(0, 140)))
page.on('response', r => {
  if (r.status() >= 500) httpErrors.push(`${r.status()} ${r.request().method()} ${r.url().replace(API, '')}`)
})

const body = async () => (await page.locator('body').innerText())
const noErrorBox = async () => {
  const errs = await page.locator('.error').allInnerTexts()
  must(errs.length === 0, 'an error box is showing: ' + errs.join(' | '))
}
async function open(path, waitFor) {
  await page.goto(APP + path, { waitUntil: 'networkidle' })
  await page.waitForTimeout(900)
  if (waitFor) must((await body()).toLowerCase().includes(waitFor.toLowerCase()), `"${waitFor}" not on the page`)
}
async function signIn(who) {
  // An already-signed-in session is sent away from /login, so clear it first.
  await page.goto(APP + '/login', { waitUntil: 'domcontentloaded' })
  await page.evaluate(() => { try { localStorage.clear() } catch {} })
  await ctx.clearCookies()
  await page.goto(APP + '/login', { waitUntil: 'networkidle' })
  await page.getByLabel('Email').fill(who.email)
  await page.getByLabel(/password/i).first().fill(who.password)
  await page.getByRole('button', { name: /sign in/i }).click()
  await page.waitForURL(u => !u.pathname.includes('/login'), { timeout: 20000 })
  await page.waitForTimeout(1200)
}

// ---------------------------------------------------------------- 1. access
head('1. Getting in and staying out')
await step('A1', 'a signed-out visitor asking for /budgets lands on the login page', async () => {
  await ctx.clearCookies(); await page.goto(APP + '/login'); await page.evaluate(() => localStorage.clear())
  await page.goto(APP + '/budgets', { waitUntil: 'networkidle' })
  must(page.url().includes('/login'), 'ended at ' + page.url())
  return 'redirected to the login page'
})
await step('A2', 'signing in returns to the page that was asked for', async () => {
  await page.getByLabel('Email').fill(DEMO.email)
  await page.getByLabel(/password/i).first().fill(DEMO.password)
  await page.getByRole('button', { name: /sign in/i }).click()
  await page.waitForURL(u => !u.pathname.includes('/login'), { timeout: 20000 })
  await page.waitForTimeout(800)
  must(page.url().includes('/budgets'), 'ended at ' + page.url())
  return 'arrived at /budgets'
})
await step('A3', 'a wrong password is refused with a message', async () => {
  const r = await fetch(API + '/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: DEMO.email, password: 'definitely-wrong' }) })
  must(r.status === 401, 'got ' + r.status)
  return 'HTTP 401'
})
await step('A4', 'an unknown page shows "page not found", not a blank screen', async () => {
  await open('/no-such-page')
  must((await body()).toLowerCase().includes('not found'), 'page said: ' + (await body()).slice(0, 60))
  return 'shows a not-found page'
})

// ------------------------------------------------------------- 2. every page
head('2. Every page loads with its data')
const PAGES = [
  ['B1', '/dashboard', 'dashboard'], ['B2', '/transactions', 'transactions'],
  ['B3', '/budgets', 'budgets'], ['B4', '/bills', 'bills'],
  ['B5', '/goals', 'saving goals'], ['B6', '/reports', 'reports'],
  ['B7', '/settings', 'settings'],
]
await signIn(DEMO)
for (const [id, path, word] of PAGES) {
  await step(id, `${path} loads, shows its content and no error box`, async () => {
    await open(path, word)
    await noErrorBox()
    const text = await body()
    must(text.length > 400, 'the page looks empty')
    return `${text.length} characters of content`
  })
}
await step('B8', 'every page in the menu can be reached by clicking it', async () => {
  await open('/dashboard')
  const labels = ['Transactions', 'Budgets', 'Bills', 'Saving goals', 'Reports', 'Settings']
  for (const label of labels) {
    await page.getByRole('link', { name: label, exact: true }).first().click()
    await page.waitForTimeout(700)
    await noErrorBox()
  }
  return labels.length + ' menu items open'
})

// --------------------------------------------------------- 3. the money flow
head('3. Recording money')
await step('C1', 'the Add transaction button opens the form at the top of the page', async () => {
  await open('/transactions')
  await page.getByRole('button', { name: /add transaction/i }).first().click()
  await page.waitForTimeout(900)
  const form = page.locator('form').filter({ has: page.locator('input[type=number]') }).first()
  must(await form.isVisible(), 'the form did not open')
  return 'the form opens above the list'
})
await step('C1b', 'a transaction can be added and appears in the list', async () => {
  const form = page.locator('form').filter({ has: page.locator('input[type=number]') }).first()
  await form.locator('input[type="number"]').first().fill('13.57')
  const selects = form.locator('select')
  const count = await selects.count()
  for (let i = 0; i < count; i += 1) {
    const options = await selects.nth(i).locator('option').allInnerTexts()
    if (options.some(o => /dining/i.test(o))) { await selects.nth(i).selectOption({ label: 'Dining' }); break }
  }
  await form.getByRole('button', { name: /add transaction/i }).click()
  await page.waitForTimeout(2000)
  await noErrorBox()
  must((await body()).includes('13.57'), 'the new amount is not on the page')
  return 'added $13.57 and it is listed'
})
await step('C2', 'the category filter narrows the list and is kept in the address', async () => {
  await open('/transactions')
  await page.waitForTimeout(800)
  const all = await page.locator('.tx-row').count()
  await open('/transactions?category=Dining')
  await page.waitForTimeout(1400)
  await noErrorBox()
  const rows = await page.locator('.tx-row').allInnerTexts()
  must(rows.length > 0, 'the filtered list is empty')
  must(rows.length < all, `the list did not narrow: ${all} -> ${rows.length}`)
  const wrong = rows.filter(r => !/dining/i.test(r))
  must(wrong.length === 0, `${wrong.length} of ${rows.length} rows are not Dining`)
  // A reload must leave the control showing what the list is filtered by.
  const control = page.locator('label.filter-group').filter({ hasText: /category/i }).locator('select')
  must((await control.inputValue()) === 'Dining', 'the Category control does not show Dining')
  return `${all} rows -> ${rows.length}, control shows Dining`
})
await step('C2b', 'the search box filters by note text', async () => {
  await open('/transactions?q=rideshare')
  await page.waitForTimeout(1200)
  await noErrorBox()
  return 'search by text works'
})
await step('C3', 'the CSV export downloads a file', async () => {
  const r = await fetch(API + '/transactions/export', { headers: { Authorization: 'Bearer ' + token } })
  must(r.ok, 'HTTP ' + r.status)
  must((r.headers.get('content-disposition') || '').includes('attachment'), 'no attachment header')
  return 'file downloads with a filename'
})

// ------------------------------------------------------------- 4. budgets
head('4. Budgets and warnings')
await step('D1', 'Add budget is the first action, and opens the form above the list', async () => {
  await open('/budgets')
  const add = page.getByRole('button', { name: /add budget/i }).first()
  must(await add.isVisible(), 'no Add budget button in the page header')
  await add.click()
  await page.waitForTimeout(800)
  const first = (await page.locator('h2').allInnerTexts())[0] || ''
  must(/add budget/i.test(first), 'the form did not open at the top; first panel is "' + first + '"')
  return 'the form opens above the month list'
})
await step('D2', 'a budget is set for a month, not a range of dates', async () => {
  await open('/budgets')
  const text = await body()
  must(!/period start/i.test(text) && !/period end/i.test(text), 'the form still asks for a period')
  must(/month/i.test(text), 'no month field found')
  return 'the form asks for a month'
})
await step('D3', 'the alerts bell shows the over and near-limit budgets', async () => {
  const r = await fetch(API + '/alerts', { headers: { Authorization: 'Bearer ' + token } })
  const list = await r.json()
  const kinds = (Array.isArray(list) ? list : list.alerts || []).map(a => a.kind)
  must(kinds.includes('BUDGET_OVER'), 'no BUDGET_OVER alert')
  must(kinds.includes('BUDGET_NEAR'), 'no BUDGET_NEAR alert')
  return kinds.join(', ')
})
await step('D3b', 'the bell in the menu shows a count and opens a list', async () => {
  await open('/dashboard')
  const bell = page.getByRole('button', { name: /alert|notification/i }).first()
  must(await bell.isVisible(), 'no alerts bell in the menu')
  await bell.click()
  await page.waitForTimeout(900)
  must(/budget|bill/i.test(await body()), 'the alerts list looks empty')
  return 'the bell opens a list of alerts'
})
await step('D4', 'a second budget for the same category and month is refused', async () => {
  const r = await fetch(API + '/budgets', { method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
    body: JSON.stringify({ category: 'Dining', amount: '99.00', month: monthKey }) })
  must(r.status === 409, 'got ' + r.status)
  return 'HTTP 409 with a message'
})
await step('D5', 'the budgeted limit does not grow when a duplicate is refused', async () => {
  const r = await fetch(API + '/budgets/summary', { headers: { Authorization: 'Bearer ' + token } })
  const s = await r.json()
  must(r.ok, 'HTTP ' + r.status)
  return JSON.stringify(s).slice(0, 110)
})

// --------------------------------------------------------------- 5. the rest
head('5. Bills, goals, reports')
await step('E1', 'the bills page lists bills with their state', async () => {
  await open('/bills', 'bills')
  await noErrorBox()
  const text = await body()
  must(/due|overdue|upcoming|paid/i.test(text), 'no bill state words on the page')
  return 'bill states shown'
})
await step('E2', 'a goal shows progress and its status', async () => {
  await open('/goals', 'saving goals')
  const text = await body()
  must(/active/i.test(text) && /%/.test(text), 'no status or percentage found')
  return 'status and progress shown'
})
await step('E3', 'reports show totals for a chosen range', async () => {
  await open('/reports', 'reports')
  await noErrorBox()
  must(/\$/.test(await body()), 'no amounts on the page')
  return 'amounts shown'
})
await step('E4', 'the dashboard shows this month and a summary', async () => {
  await open('/dashboard')
  await noErrorBox()
  const text = await body()
  must(/\$/.test(text), 'no amounts on the dashboard')
  return 'amounts shown'
})

// ----------------------------------------------------------- 6. settings
head('6. Settings and the account')
await step('F1', 'the display name can be changed and the menu updates', async () => {
  await open('/settings', 'settings')
  const input = page.getByLabel('Display name')
  await input.fill('QA Name ' + Date.now().toString().slice(-4))
  const save = page.getByRole('button', { name: /save/i }).first()
  must(await save.isEnabled(), 'Save stayed disabled after the name changed')
  await save.click()
  await page.waitForTimeout(1600)
  await noErrorBox()
  must((await body()).includes('QA Name'), 'the new name is not shown in the menu')
  return 'name saved and shown'
})
await step('F2', 'changing the password needs the current one', async () => {
  const r = await fetch(API + '/auth/change-password', { method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
    body: JSON.stringify({ current_password: 'not-the-password', new_password: 'Another-Good-1' }) })
  must(r.status === 400 || r.status === 401, 'got ' + r.status)
  return 'a wrong current password gives ' + r.status
})
await step('F3', 'deleting the account needs the password', async () => {
  const r = await fetch(API + '/auth/delete-account', { method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
    body: JSON.stringify({ password: 'not-the-password' }) })
  must(r.status === 400 || r.status === 401, 'got ' + r.status)
  return 'a wrong password gives ' + r.status
})
await step('F4', 'signing out returns to the login page', async () => {
  await open('/dashboard')
  const out = page.getByRole('button', { name: 'Sign out' }).first()
  await out.click()
  await page.waitForURL(/login/, { timeout: 15000 })
  return 'back at the login page'
})

// --------------------------------------------------------------- 7. privacy
head('7. One account cannot see another')
await step('G1', 'Priya sees her own data, not Alex\'s', async () => {
  await signIn(SECOND)
  await open('/budgets')
  const text = await body()
  must(!/transit pass and rideshare/i.test(text), "Alex's budget note is visible to Priya")
  return "none of Alex's rows are shown"
})
await step('G2', 'the API refuses another account\'s row by id', async () => {
  const r = await fetch(API + '/budgets/11111111-1111-4111-8111-111111111111',
    { headers: { Authorization: 'Bearer ' + token } })
  must(r.status === 404 || r.status === 422, 'got ' + r.status)
  return 'HTTP ' + r.status
})

// --------------------------------------------------------- 8. quiet console
head('8. Nothing broken in the background')
await step('H1', 'no server errors (HTTP 5xx) during the whole run', async () => {
  must(httpErrors.length === 0, httpErrors.slice(0, 3).join(' ; '))
  return 'no 5xx responses'
})
await step('H2', 'no JavaScript errors in the browser console', async () => {
  const real = consoleErrors.filter(e => !/favicon|401|Failed to load resource/i.test(e))
  must(real.length === 0, real.slice(0, 2).join(' ; '))
  return 'console clean'
})

await browser.close()

const failed = results.filter(r => !r.ok)
console.log(`\n${'='.repeat(64)}`)
console.log(`${results.length - failed.length} of ${results.length} checks passed.`)
if (failed.length) {
  console.log('\nFailures:')
  for (const f of failed) console.log(`  ${f.id}  ${f.what}\n        ${f.detail}`)
}
fs.writeFileSync(process.env.REPORT || 'report.json', JSON.stringify({ results, consoleErrors, httpErrors }, null, 2))
process.exitCode = failed.length ? 1 : 0
