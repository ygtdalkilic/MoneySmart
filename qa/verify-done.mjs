// Checks the week 10 and 11 tasks that are marked Complete against the
// acceptance wording in the schedule. API level, plus the browser where the
// acceptance mentions a screen.
import { chromium } from 'playwright'

const API = process.env.API_URL || 'http://127.0.0.1:8000'
const APP = process.env.APP_URL || 'http://localhost:5173'
const results = []
let task = ''

function head(t) { task = t; console.log(`\n## ${t}`) }
async function check(what, fn) {
  let ok = false, detail = ''
  try { detail = (await fn()) || ''; ok = true }
  catch (e) { detail = String(e.message || e).split('\n')[0].slice(0, 150) }
  results.push({ task, what, ok, detail })
  console.log(`  ${ok ? 'PASS' : 'FAIL'}  ${what}${detail ? '  -  ' + detail : ''}`)
}
const must = (c, m) => { if (!c) throw new Error(m) }

async function api(path, { method = 'GET', token, body } = {}) {
  const r = await fetch(API + path, {
    method,
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: 'Bearer ' + token } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  })
  let data = null
  const text = await r.text()
  if (text) { try { data = JSON.parse(text) } catch { data = text } }
  return { status: r.status, data, headers: r.headers }
}
const newEmail = () => `qa-${Date.now()}-${Math.random().toString(36).slice(2, 7)}@example.com`
async function freshUser(password = 'Password123!') {
  const email = newEmail()
  const r = await api('/auth/register', { method: 'POST', body: { email, password } })
  must(r.status === 201, 'register gave ' + r.status + ' ' + JSON.stringify(r.data).slice(0, 80))
  return { email, password, token: r.data.access_token }
}
const thisMonth = (() => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}` })()
const today = new Date().toISOString().slice(0, 10)

// ---------------------------------------------------- MS-092 change password
head('MS-092  Change password')
{
  const u = await freshUser()
  await check('a wrong current password gives 400', async () => {
    const r = await api('/auth/change-password', { method: 'POST', token: u.token,
      body: { current_password: 'wrong-one', new_password: 'Brand-New-Pass-9' } })
    must(r.status === 400, 'got ' + r.status)
    return 'HTTP 400'
  })
  await check('the new password works at login', async () => {
    const c = await api('/auth/change-password', { method: 'POST', token: u.token,
      body: { current_password: u.password, new_password: 'Brand-New-Pass-9' } })
    must(c.status === 204, 'change gave ' + c.status)
    const l = await api('/auth/login', { method: 'POST', body: { email: u.email, password: 'Brand-New-Pass-9' } })
    must(l.status === 200, 'login with the new password gave ' + l.status)
    return 'signs in with the new password'
  })
  await check('the old password no longer works', async () => {
    const l = await api('/auth/login', { method: 'POST', body: { email: u.email, password: u.password } })
    must(l.status === 401, 'got ' + l.status)
    return 'HTTP 401'
  })
  await check('a weak new password is refused', async () => {
    const u2 = await freshUser()
    const r = await api('/auth/change-password', { method: 'POST', token: u2.token,
      body: { current_password: u2.password, new_password: 'password' } })
    must(r.status === 422 || r.status === 400, 'got ' + r.status)
    return 'HTTP ' + r.status
  })
}

// ---------------------------------------------------- MS-093 delete account
head('MS-093  Delete my account and all my data')
{
  const victim = await freshUser()
  const bystander = await freshUser()
  await api('/transactions', { method: 'POST', token: victim.token,
    body: { type: 'EXPENSE', amount: '9.99', category: 'Dining', occurred_on: today } })
  await api('/transactions', { method: 'POST', token: bystander.token,
    body: { type: 'EXPENSE', amount: '4.44', category: 'Dining', occurred_on: today } })

  await check('a wrong password gives 400', async () => {
    const r = await api('/auth/delete-account', { method: 'POST', token: victim.token, body: { password: 'nope' } })
    must(r.status === 400, 'got ' + r.status)
    return 'HTTP 400'
  })
  await check('the account and its rows are deleted', async () => {
    const r = await api('/auth/delete-account', { method: 'POST', token: victim.token, body: { password: victim.password } })
    must(r.status === 204, 'delete gave ' + r.status)
    const l = await api('/auth/login', { method: 'POST', body: { email: victim.email, password: victim.password } })
    must(l.status === 401, 'the deleted account still signs in (' + l.status + ')')
    return 'login now fails'
  })
  await check('the old token stops working straight away', async () => {
    const r = await api('/transactions', { token: victim.token })
    must(r.status === 401, 'the token still works: ' + r.status)
    return 'HTTP 401'
  })
  await check("a different user's data is untouched", async () => {
    const r = await api('/transactions', { token: bystander.token })
    const rows = Array.isArray(r.data) ? r.data : r.data.items || []
    must(rows.length === 1, 'the bystander has ' + rows.length + ' rows')
    return 'bystander still has their row'
  })
}

// ------------------------------------------------------- MS-101 alerts API
head('MS-101  Alerts API')
{
  await check('a brand-new user gets an empty list', async () => {
    const u = await freshUser()
    const r = await api('/alerts', { token: u.token })
    const list = Array.isArray(r.data) ? r.data : r.data.alerts || []
    must(r.status === 200, 'HTTP ' + r.status)
    must(list.length === 0, 'got ' + list.length + ' alerts')
    return 'empty list, HTTP 200'
  })
  await check('a budget exactly at its threshold is NEAR, not OVER', async () => {
    const u = await freshUser()
    await api('/budgets', { method: 'POST', token: u.token,
      body: { category: 'Dining', amount: '100.00', month: thisMonth, alert_threshold_percent: 80 } })
    await api('/transactions', { method: 'POST', token: u.token,
      body: { type: 'EXPENSE', amount: '80.00', category: 'Dining', occurred_on: today } })
    const r = await api('/alerts', { token: u.token })
    const list = Array.isArray(r.data) ? r.data : r.data.alerts || []
    const kinds = list.map(a => a.kind)
    must(kinds.includes('BUDGET_NEAR'), 'kinds were ' + kinds.join(','))
    must(!kinds.includes('BUDGET_OVER'), 'it also said OVER at exactly 80%')
    return 'exactly 80% -> BUDGET_NEAR'
  })
  await check('a budget exactly at its limit is OVER', async () => {
    const u = await freshUser()
    await api('/budgets', { method: 'POST', token: u.token,
      body: { category: 'Dining', amount: '100.00', month: thisMonth } })
    await api('/transactions', { method: 'POST', token: u.token,
      body: { type: 'EXPENSE', amount: '100.00', category: 'Dining', occurred_on: today } })
    const r = await api('/alerts', { token: u.token })
    const kinds = (Array.isArray(r.data) ? r.data : r.data.alerts || []).map(a => a.kind)
    must(kinds.includes('BUDGET_OVER'), 'kinds were ' + kinds.join(','))
    return 'exactly 100% -> BUDGET_OVER'
  })
  await check('one cent under the threshold raises nothing', async () => {
    const u = await freshUser()
    await api('/budgets', { method: 'POST', token: u.token,
      body: { category: 'Dining', amount: '100.00', month: thisMonth, alert_threshold_percent: 80 } })
    await api('/transactions', { method: 'POST', token: u.token,
      body: { type: 'EXPENSE', amount: '79.99', category: 'Dining', occurred_on: today } })
    const r = await api('/alerts', { token: u.token })
    const kinds = (Array.isArray(r.data) ? r.data : r.data.alerts || []).map(a => a.kind)
    must(!kinds.includes('BUDGET_NEAR') && !kinds.includes('BUDGET_OVER'), 'kinds were ' + kinds.join(','))
    return '79.99% -> no budget alert'
  })
  await check("one account's alerts never mention another's budgets", async () => {
    const u = await freshUser()
    const r = await api('/alerts', { token: u.token })
    const text = JSON.stringify(r.data)
    must(!/transit pass|rideshare/i.test(text), "Alex's data appears in a new user's alerts")
    return 'clean'
  })
}

// ------------------------------------------------------ MS-105 budget copy
head('MS-105  Copy last month\'s budgets into this month')
{
  const u = await freshUser()
  const d = new Date(); const last = new Date(d.getFullYear(), d.getMonth() - 1, 1)
  const lastMonth = `${last.getFullYear()}-${String(last.getMonth() + 1).padStart(2, '0')}`
  await api('/budgets', { method: 'POST', token: u.token, body: { category: 'Dining', amount: '200.00', month: lastMonth } })
  await api('/budgets', { method: 'POST', token: u.token, body: { category: 'Groceries', amount: '400.00', month: lastMonth } })
  await api('/budgets', { method: 'POST', token: u.token, body: { category: 'Dining', amount: '111.00', month: thisMonth } })

  await check('it creates the missing budgets and skips the ones that exist', async () => {
    const r = await api('/budgets/copy', { method: 'POST', token: u.token, body: { from: lastMonth, to: thisMonth } })
    must(r.status === 200 || r.status === 201, 'HTTP ' + r.status + ' ' + JSON.stringify(r.data).slice(0, 90))
    const now = await api('/budgets?month=' + thisMonth, { token: u.token })
    const rows = (Array.isArray(now.data) ? now.data : []).filter(b => b.month === thisMonth)
    const dining = rows.find(b => b.category === 'Dining')
    must(rows.length === 2, 'this month has ' + rows.length + ' budgets')
    must(Number(dining.amount) === 111, 'the existing Dining budget was overwritten: ' + dining.amount)
    return 'Groceries added, Dining kept at $111'
  })
}

// --------------------------------------------------- MS-091 login protection
head('MS-091  Login protection')
{
  const u = await freshUser()
  await check('five wrong passwords give a plain 429', async () => {
    const codes = []
    for (let i = 0; i < 7; i += 1) {
      const r = await api('/auth/login', { method: 'POST', body: { email: u.email, password: 'wrong' } })
      codes.push(r.status)
    }
    must(codes.includes(429), 'codes were ' + codes.join(','))
    return codes.join(',')
  })
  await check('the message is plain English, not a stack trace', async () => {
    const r = await api('/auth/login', { method: 'POST', body: { email: u.email, password: 'wrong' } })
    const detail = r.data?.detail || ''
    must(typeof detail === 'string' && detail.length > 10, 'detail was ' + JSON.stringify(detail))
    must(!/traceback|exception/i.test(detail), 'the message is technical')
    return JSON.stringify(detail).slice(0, 70)
  })
}

// ------------------------------------------------------ MS-104 / MS-098 UI
head('MS-104 / MS-098 / MS-102  Screens')
{
  const browser = await chromium.launch()
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } })
  const page = await ctx.newPage()
  const jsErrors = []
  page.on('pageerror', e => jsErrors.push(e.message.slice(0, 120)))

  await page.goto(APP + '/login', { waitUntil: 'networkidle' })
  await page.getByLabel('Email').fill('alex.demo@example.com')
  await page.getByLabel(/password/i).first().fill('Password123!')
  await page.getByRole('button', { name: /sign in/i }).click()
  await page.waitForURL(u => !u.pathname.includes('/login'))
  await page.waitForTimeout(1200)

  await check('MS-104: a goal card shows the "save $X a month" line', async () => {
    await page.goto(APP + '/goals', { waitUntil: 'networkidle' })
    await page.waitForTimeout(1500)
    const text = await page.locator('body').innerText()
    must(/a month|per month|\/ ?month|months left/i.test(text), 'no monthly line found on any goal card')
    return 'the line is shown'
  })
  await check('MS-098: the bills page shows its groups', async () => {
    await page.goto(APP + '/bills', { waitUntil: 'networkidle' })
    await page.waitForTimeout(1500)
    const text = (await page.locator('body').innerText()).toLowerCase()
    const groups = ['overdue', 'due', 'upcoming'].filter(g => text.includes(g))
    must(groups.length >= 2, 'only found: ' + groups.join(',') )
    return 'groups: ' + groups.join(', ')
  })
  await check('MS-098: marking a bill paid creates the transaction', async () => {
    const t = (await api('/auth/login', { method: 'POST', body: { email: 'alex.demo@example.com', password: 'Password123!' } })).data.access_token
    const bills = await api('/bills', { token: t })
    const list = Array.isArray(bills.data) ? bills.data : bills.data.bills || []
    const bill = list[0]
    must(bill, 'no bills in the demo data')
    const before = await api('/transactions?limit=200', { token: t })
    const beforeRows = (Array.isArray(before.data) ? before.data : before.data.items || []).length
    const paid = await api(`/bills/${bill.id}/pay`, { method: 'POST', token: t, body: {} })
    must(paid.status === 200 || paid.status === 201, 'pay gave ' + paid.status)
    const after = await api('/transactions?limit=200', { token: t })
    const afterRows = (Array.isArray(after.data) ? after.data : after.data.items || []).length
    must(afterRows === beforeRows + 1, `transactions went ${beforeRows} -> ${afterRows}`)
    return `a transaction was created (${beforeRows} -> ${afterRows})`
  })
  await check('MS-102: the bell count matches the number of alerts', async () => {
    const t = (await api('/auth/login', { method: 'POST', body: { email: 'alex.demo@example.com', password: 'Password123!' } })).data.access_token
    const alerts = await api('/alerts', { token: t })
    const expected = (Array.isArray(alerts.data) ? alerts.data : alerts.data.alerts || []).length
    await page.goto(APP + '/dashboard', { waitUntil: 'networkidle' })
    await page.waitForTimeout(2000)
    const bell = page.getByRole('button', { name: /alert|notification/i }).first()
    const label = (await bell.getAttribute('aria-label')) || (await bell.innerText())
    const shown = (label.match(/\d+/) || [])[0]
    must(shown !== undefined, 'no count on the bell, label was "' + label + '"')
    must(Number(shown) === expected, `bell says ${shown}, the API has ${expected}`)
    return `bell ${shown} = API ${expected}`
  })
  await check('MS-102: a dismissed alert stays dismissed after a reload', async () => {
    const bell = page.getByRole('button', { name: /alert|notification/i }).first()
    await bell.click(); await page.waitForTimeout(900)
    const dismiss = page.getByRole('button', { name: /dismiss|close this|got it/i }).first()
    must(await dismiss.count() > 0, 'no dismiss control in the alerts list')
    const beforeLabel = (await bell.getAttribute('aria-label')) || ''
    await dismiss.click(); await page.waitForTimeout(900)
    await page.keyboard.press('Escape')
    await page.reload({ waitUntil: 'networkidle' }); await page.waitForTimeout(2200)
    const after = page.getByRole('button', { name: /alert|notification/i }).first()
    const afterLabel = (await after.getAttribute('aria-label')) || ''
    must(beforeLabel !== afterLabel, `the count did not change: "${beforeLabel}" then "${afterLabel}"`)
    return `${beforeLabel} -> ${afterLabel}`
  })
  await check('MS-062: every form field on Settings has a label', async () => {
    await page.goto(APP + '/settings', { waitUntil: 'networkidle' })
    await page.waitForTimeout(1200)
    const unlabelled = await page.evaluate(() =>
      [...document.querySelectorAll('input, select, textarea')]
        .filter(el => el.type !== 'hidden')
        .filter(el => !el.labels?.length && !el.getAttribute('aria-label') && !el.getAttribute('aria-labelledby'))
        .map(el => el.name || el.type || el.tagName).slice(0, 5))
    must(unlabelled.length === 0, 'without a label: ' + unlabelled.join(', '))
    return 'all fields labelled'
  })
  await check('MS-106: the web app manifest is served', async () => {
    const r = await fetch(APP + '/manifest.webmanifest').catch(() => null)
    const r2 = r && r.ok ? r : await fetch(APP + '/manifest.json').catch(() => null)
    must(r2 && r2.ok, 'no manifest found at /manifest.webmanifest or /manifest.json')
    const m = await r2.json()
    must(m.name || m.short_name, 'the manifest has no name')
    must(Array.isArray(m.icons) && m.icons.length > 0, 'the manifest has no icons')
    return `${m.short_name || m.name}, ${m.icons.length} icons`
  })
  await check('no JavaScript errors during the screen checks', async () => {
    const real = jsErrors.filter(e => !/favicon/i.test(e))
    must(real.length === 0, real.slice(0, 2).join(' ; '))
    return 'console clean'
  })
  await browser.close()
}

const failed = results.filter(r => !r.ok)
console.log(`\n${'='.repeat(64)}`)
console.log(`${results.length - failed.length} of ${results.length} acceptance checks passed.`)
if (failed.length) {
  console.log('\nNot met:')
  for (const f of failed) console.log(`  [${f.task}] ${f.what}\n        ${f.detail}`)
}
process.exitCode = failed.length ? 1 : 0
