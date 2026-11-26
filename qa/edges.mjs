// MS-067 / MS-075: the menu, the settings screen, the warning (alerts)
// screen, a brand-new empty account, and phone width.
import { chromium } from 'playwright'
const API = process.env.API_URL || 'http://127.0.0.1:8000'
const APP = process.env.APP_URL || 'http://localhost:5173'
const results = []
let area = ''
function head(a) { area = a; console.log(`\n## ${a}`) }
async function check(what, fn) {
  let ok = false, detail = ''
  try { detail = (await fn()) || ''; ok = true }
  catch (e) { detail = String(e.message || e).split('\n')[0].slice(0, 150) }
  results.push({ area, what, ok, detail })
  console.log(`  ${ok ? 'PASS' : 'FAIL'}  ${what}${detail ? '  -  ' + detail : ''}`)
}
const must = (c, m) => { if (!c) throw new Error(m) }

const email = `empty-${Date.now()}@example.com`
const reg = await (await fetch(API + '/auth/register', { method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ email, password: 'Password123!' }) })).json()

const browser = await chromium.launch()
const PAGES = ['/dashboard', '/transactions', '/budgets', '/bills', '/goals', '/reports', '/settings']

// ------------------------------------------------- a brand-new empty account
head('A brand-new account with no data')
{
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } })
  const page = await ctx.newPage()
  const jsErrors = []
  page.on('pageerror', e => jsErrors.push(e.message.slice(0, 120)))
  await page.goto(APP + '/login', { waitUntil: 'networkidle' })
  await page.getByLabel('Email').fill(email)
  await page.getByLabel(/password/i).first().fill('Password123!')
  await page.getByRole('button', { name: /sign in/i }).click()
  await page.waitForURL(u => !u.pathname.includes('/login'), { timeout: 20000 })

  for (const path of PAGES) {
    await check(`${path} renders with no data and no error`, async () => {
      await page.goto(APP + path, { waitUntil: 'networkidle' })
      await page.waitForTimeout(1300)
      const errs = await page.locator('.error').allInnerTexts()
      must(errs.length === 0, 'error box: ' + errs.join(' | '))
      const text = await page.locator('body').innerText()
      must(text.length > 120, 'the page is blank')
      must(!/NaN|undefined|null,|Infinity/.test(text), 'the page shows a broken value: ' +
        (text.match(/NaN|undefined|Infinity/) || [''])[0])
      return `${text.length} chars, no broken values`
    })
  }
  await check('no JavaScript errors on an empty account', async () => {
    const real = jsErrors.filter(e => !/favicon/i.test(e))
    must(real.length === 0, real.slice(0, 2).join(' ; '))
    return 'console clean'
  })
  await ctx.close()
}

// ----------------------------------------------------------- the phone layout
head('Phone width (390px)')
{
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })
  const page = await ctx.newPage()
  await page.goto(APP + '/login', { waitUntil: 'networkidle' })
  await page.getByLabel('Email').fill('alex.demo@example.com')
  await page.getByLabel(/password/i).first().fill('Password123!')
  await page.getByRole('button', { name: /sign in/i }).click()
  await page.waitForURL(u => !u.pathname.includes('/login'), { timeout: 20000 })

  for (const path of ['/dashboard', '/transactions', '/budgets', '/settings']) {
    await check(`${path} has no sideways scrolling on a phone`, async () => {
      await page.goto(APP + path, { waitUntil: 'networkidle' })
      await page.waitForTimeout(1300)
      const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
      must(over <= 2, `the page is ${over}px wider than the screen`)
      return 'fits the screen'
    })
  }
  await check('the phone tab bar reaches every page', async () => {
    await page.goto(APP + '/dashboard', { waitUntil: 'networkidle' })
    await page.waitForTimeout(1200)
    // The phone layout is a tab bar with Home, Transactions, Budgets, then
    // a More button holding the rest.
    for (const name of ['Transactions', 'Budgets']) {
      must(await page.getByRole('link', { name, exact: true }).first().isVisible(), name + ' is not in the tab bar')
    }
    const more = page.getByRole('button', { name: 'More' }).first()
    must(await more.count() > 0, 'no More button in the tab bar')
    await more.click(); await page.waitForTimeout(800)
    for (const name of ['Bills', 'Saving goals', 'Reports', 'Settings']) {
      must(await page.getByRole('link', { name, exact: true }).first().isVisible(), name + ' is not reachable from More')
    }
    return 'Home, Transactions, Budgets in the bar; Bills, Goals, Reports, Settings behind More'
  })
  await check('the alerts bell is reachable on a phone', async () => {
    await page.keyboard.press('Escape'); await page.waitForTimeout(500)
    const bell = page.getByRole('button', { name: /alert|notification/i }).first()
    must(await bell.count() > 0 && await bell.isVisible(), 'the bell is not shown at phone width')
    return 'the bell is on screen'
  })
  await ctx.close()
}

// ------------------------------------------------- menu, settings, warnings
head('Menu, settings and the alerts screen')
{
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } })
  const page = await ctx.newPage()
  await page.goto(APP + '/login', { waitUntil: 'networkidle' })
  await page.getByLabel('Email').fill('alex.demo@example.com')
  await page.getByLabel(/password/i).first().fill('Password123!')
  await page.getByRole('button', { name: /sign in/i }).click()
  await page.waitForURL(u => !u.pathname.includes('/login'), { timeout: 20000 })

  await check('the menu marks which page you are on', async () => {
    await page.goto(APP + '/budgets', { waitUntil: 'networkidle' })
    await page.waitForTimeout(1000)
    const current = await page.evaluate(() => {
      const el = document.querySelector('a[aria-current="page"], a.nav-link.active, a.active')
      return el ? el.textContent.trim() : null
    })
    must(current && /budget/i.test(current), 'the current page is not marked, found: ' + current)
    return 'marked: ' + current
  })
  await check('the alerts screen can be opened and closed with the keyboard', async () => {
    await page.goto(APP + '/dashboard', { waitUntil: 'networkidle' })
    await page.waitForTimeout(1600)
    const bell = page.getByRole('button', { name: /alert|notification/i }).first()
    await bell.focus()
    await page.keyboard.press('Enter')
    await page.waitForTimeout(800)
    const dialog = page.getByRole('dialog').first()
    must(await dialog.count() > 0, 'Enter on the bell did not open a dialog')
    await page.keyboard.press('Escape')
    await page.waitForTimeout(700)
    must(await dialog.count() === 0 || !(await dialog.isVisible()), 'Escape did not close the alerts screen')
    return 'Enter opens, Escape closes'
  })
  await check('the settings page saves the theme choice across a reload', async () => {
    await page.goto(APP + '/settings', { waitUntil: 'networkidle' })
    await page.waitForTimeout(1000)
    const before = await page.evaluate(() => document.documentElement.getAttribute('data-theme'))
    await page.getByRole('button', { name: /switch to/i }).first().click()
    await page.waitForTimeout(700)
    const after = await page.evaluate(() => document.documentElement.getAttribute('data-theme'))
    must(before !== after, `the theme did not change (${before})`)
    await page.reload({ waitUntil: 'networkidle' }); await page.waitForTimeout(1200)
    const kept = await page.evaluate(() => document.documentElement.getAttribute('data-theme'))
    must(kept === after, `the theme reset on reload: ${after} -> ${kept}`)
    return `${before} -> ${after}, kept after reload`
  })
  await check('one person\'s dismissed alert survives another signing in', async () => {
    // Two people sharing a browser. The dismissals were kept under one key
    // for the whole browser, and the pruning drops any key that is not in
    // the current user's alerts - so signing in as someone else wiped the
    // first person's list and their alerts all came back.
    const signInAs = async (email) => {
      await page.goto(APP + '/login', { waitUntil: 'domcontentloaded' })
      await page.evaluate(() => { try { localStorage.removeItem('moneysmart.session') } catch {} })
      await page.goto(APP + '/login', { waitUntil: 'networkidle' })
      await page.getByLabel('Email').fill(email)
      await page.getByLabel(/password/i).first().fill('Password123!')
      await page.getByRole('button', { name: /sign in/i }).click()
      await page.waitForURL(u => !u.pathname.includes('/login'), { timeout: 20000 })
      await page.waitForTimeout(1800)
    }
    const bellLabel = async () =>
      (await page.getByRole('button', { name: /alert|notification/i }).first().getAttribute('aria-label')) || ''

    await signInAs('alex.demo@example.com')
    const before = await bellLabel()
    await page.getByRole('button', { name: /alert|notification/i }).first().click()
    await page.waitForTimeout(800)
    const dismiss = page.getByRole('button', { name: /dismiss/i }).first()
    must(await dismiss.count() > 0, 'no dismiss control')
    await dismiss.click(); await page.waitForTimeout(900)
    await page.keyboard.press('Escape')
    const afterDismiss = await bellLabel()
    must(before !== afterDismiss, 'the count did not drop after dismissing')

    await signInAs('priya.demo@example.com')
    await signInAs('alex.demo@example.com')
    const back = await bellLabel()
    must(back === afterDismiss, `the dismissal was lost: "${afterDismiss}" became "${back}"`)
    return `${before} -> ${afterDismiss}, still ${back} after the other account signed in`
  })
  await check('every form field across the app has a label', async () => {
    const bad = []
    for (const path of PAGES) {
      await page.goto(APP + path, { waitUntil: 'networkidle' })
      await page.waitForTimeout(900)
      const unlabelled = await page.evaluate(() =>
        [...document.querySelectorAll('input, select, textarea')]
          .filter(el => el.type !== 'hidden')
          .filter(el => !el.labels?.length && !el.getAttribute('aria-label') && !el.getAttribute('aria-labelledby'))
          .map(el => el.name || el.type || el.tagName))
      if (unlabelled.length) bad.push(`${path}: ${unlabelled.join(',')}`)
    }
    must(bad.length === 0, bad.join(' | '))
    return 'all fields labelled on all 7 pages'
  })
  await ctx.close()
}

// --------------------------------------------- do the numbers agree?
head('The numbers agree with the rows behind them')
{
  const login = await (await fetch(API + '/auth/login', { method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: 'alex.demo@example.com', password: 'Password123!' }) })).json()
  const t = login.access_token
  const get = async (path) => (await (await fetch(API + path, { headers: { Authorization: 'Bearer ' + t } })).json())
  const money = (n) => Math.round(Number(n) * 100) / 100

  await check("each budget's spent amount equals its transactions", async () => {
    const budgets = await get('/budgets')
    const wrong = []
    for (const b of budgets) {
      const rows = await get(`/transactions?category=${encodeURIComponent(b.category)}&start_date=${b.period_start}&end_date=${b.period_end}&limit=500`)
      const list = Array.isArray(rows) ? rows : rows.items || []
      const sum = money(list.filter(r => r.type === 'EXPENSE').reduce((a, r) => a + Number(r.amount), 0))
      if (sum !== money(b.spent_amount)) wrong.push(`${b.category} ${b.month}: view ${b.spent_amount} vs rows ${sum}`)
    }
    must(wrong.length === 0, wrong.join(' | '))
    return `${budgets.length} budgets all agree`
  })
  await check("each goal's progress equals the transactions linked to it", async () => {
    const goals = await get('/saving-goals')
    const all = await get('/transactions?limit=500')
    const rows = Array.isArray(all) ? all : all.items || []
    const wrong = []
    for (const g of goals) {
      const sum = money(rows.filter(r => r.savings_goal_id === g.id).reduce((a, r) => a + Number(r.amount), 0))
      if (sum !== money(g.saved_amount)) wrong.push(`${g.name}: view ${g.saved_amount} vs rows ${sum}`)
    }
    must(wrong.length === 0, wrong.join(' | '))
    return `${goals.length} goals all agree`
  })
  await check('the budget summary equals the sum of this month\'s budgets', async () => {
    const s = await get('/budgets/summary')
    const budgets = (await get('/budgets')).filter(b => b.month === s.month)
    const limit = money(budgets.reduce((a, b) => a + Number(b.amount), 0))
    must(money(s.limit) === limit, `summary ${s.limit} vs budgets ${limit}`)
    return `${budgets.length} budgets add up to ${limit}`
  })
  await check('a report separates spending from saving, and both match the rows', async () => {
    const start = new Date(); start.setMonth(start.getMonth() - 2)
    const from = start.toISOString().slice(0, 10)
    const to = new Date().toISOString().slice(0, 10)
    const report = await get(`/reports?start_date=${from}&end_date=${to}&group_by=month`)
    const rows = await get(`/transactions?start_date=${from}&end_date=${to}&limit=500`)
    const list = Array.isArray(rows) ? rows : rows.items || []
    const expenses = list.filter(r => r.type === 'EXPENSE')
    // Money put toward a goal is saving, not spending. That is the rule the
    // app applies everywhere, so the report must apply it too.
    const saved = money(expenses.filter(r => r.savings_goal_id).reduce((a, r) => a + Number(r.amount), 0))
    const spending = money(expenses.filter(r => !r.savings_goal_id).reduce((a, r) => a + Number(r.amount), 0))
    const income = money(list.filter(r => r.type === 'INCOME').reduce((a, r) => a + Number(r.amount), 0))
    const totals = report.totals ?? report
    must(money(totals.spending) === spending, `spending: report ${totals.spending} vs rows ${spending}`)
    must(money(totals.saved) === saved, `saved: report ${totals.saved} vs rows ${saved}`)
    must(money(totals.income) === income, `income: report ${totals.income} vs rows ${income}`)
    return `income ${income}, spending ${spending}, saved ${saved}`
  })
}

await browser.close()
const failed = results.filter(r => !r.ok)
console.log(`\n${'='.repeat(64)}`)
console.log(`${results.length - failed.length} of ${results.length} checks passed.`)
if (failed.length) { console.log('\nFailures:'); for (const f of failed) console.log(`  [${f.area}] ${f.what}\n        ${f.detail}`) }
process.exitCode = failed.length ? 1 : 0
