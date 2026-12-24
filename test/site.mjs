// node test/site.mjs
// the exported demo, served the way a host would: under a path and at the
// root of a domain, in three browsers and at two phone sizes. needs site/
// (uv run demo/export.py).
//
// the phone sizes are playwright's emulation of an iPhone 15 (in webkit) and
// a Pixel 7 (in chrome): the screen size, pixel ratio, touch and user agent.
// not a phone, and no phone keyboard.
import { chromium, firefox, webkit, devices } from 'playwright-core'
import { mkdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { ROOT, serve } from './serve.mjs'

const SITE = join(ROOT, 'site')
const SHOTS = join(ROOT, 'build/site')
const desktop = { viewport: { width: 1280, height: 800 } }
const setups = {
  chrome: [() => chromium.launch({ channel: 'chrome' }), desktop],
  firefox: [() => firefox.launch(), desktop],
  webkit: [() => webkit.launch(), desktop],
  'iphone 15 size, webkit': [() => webkit.launch(), devices['iPhone 15']],
  'pixel 7 size, chrome': [() => chromium.launch({ channel: 'chrome' }), devices['Pixel 7']],
  'narrowest phones, 320 wide, chrome': [() => chromium.launch({ channel: 'chrome' }), { viewport: { width: 320, height: 568 }, hasTouch: true }],
}
const listed = new Set(readFileSync(join(ROOT, 'data/misspellings.csv'), 'utf8').split('\n').map((line) => line.split(',')[0]))

async function checkPage(browser, options, under, check, shot) {
  const server = await serve(SITE, under)
  const origin = `http://127.0.0.1:${server.address().port}`
  const page = await browser.newPage(options)
  const requests = [], failed = []
  page.on('request', (request) => requests.push(request.url()))
  page.on('response', (response) => response.status() >= 400 && failed.push(response.url()))
  const where = under || 'the root'

  await page.goto(`${origin}${under}/`)
  await page.waitForFunction(() => !document.getElementById('status').textContent.startsWith('loading'))
  check(`at ${where}: nothing is asked for outside the folder`, requests.every((url) => url.startsWith(`${origin}${under}/`) || url.startsWith('data:')), requests.join(' '))
  check(`at ${where}: nothing is missing`, failed.length === 0, failed.join(' '))
  check(`at ${where}: the font loaded and the page says so`, (await page.textContent('#status')).startsWith('a line under'))

  // "tommorow" in the font has to be as wide as "tomorrow" in inter, and not as wide as itself
  const widths = await page.evaluate(() => {
    const width = (text, family) => {
      const span = document.body.appendChild(Object.assign(document.createElement('span'), { textContent: text }))
      span.style.cssText = `font: 48px "${family}"; position: absolute; white-space: nowrap`
      const measured = span.getBoundingClientRect().width
      span.remove()
      return measured
    }
    return [width('tommorow', 'Self Spellcheck'), width('tomorrow', 'Inter Stock'), width('tommorow', 'Inter Stock')]
  })
  check(`at ${where}: a typo is drawn corrected`, widths[0] === widths[1] && widths[0] !== widths[2], widths.join(' '))

  const field = page.locator('#field')
  const first = await field.inputValue()
  check(`at ${where}: the field starts with typos and the raw text under it`, first.includes('teh') && (await page.textContent('#raw')) === first)
  const typos = [...first.split(' '), ...(await page.locator('#samples button').allTextContents())]
  check(`at ${where}: every typo the page offers is on the list`, typos.filter((word) => !listed.has(word)).join(' ') === 'i will it', typos.filter((word) => !listed.has(word)).join(' '))
  await page.locator('#samples button').first().click()
  const button = await page.locator('#samples button').first().textContent()
  check(`at ${where}: a sample goes into the field as typed`, (await field.inputValue()) === `${first} ${button}` && (await page.textContent('#raw')) === `${first} ${button}`)
  await field.fill('teh')
  check(`at ${where}: the text under the field is what was typed`, (await page.textContent('#raw')) === 'teh')

  const attributes = await field.evaluate((f) => [f.getAttribute('spellcheck'), f.getAttribute('autocorrect'), f.getAttribute('autocapitalize'), f.getAttribute('autocomplete')].join(' '))
  check(`at ${where}: the field asks the phone not to correct or capitalise`, attributes === 'false off off off', attributes)
  check(`at ${where}: the field's text is 16px or more, so iOS doesn't zoom in`, (await field.evaluate((f) => parseFloat(getComputedStyle(f).fontSize))) >= 16)
  check(`at ${where}: nothing is wider than the screen`, await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth))
  for (const file of ['OFL.txt', 'APACHE-2.0.txt', 'NOTICE.txt', 'share.png']) {
    const response = await page.request.get(`${origin}${under}/${file}`)
    check(`at ${where}: ${file} is there`, response.ok())
  }
  const links = await page.locator('a, link[href], meta[property="og:image"]').evaluateAll((all) => all.map((a) => a.getAttribute('href') ?? a.getAttribute('content')))
  check(`at ${where}: no link starts at the root of the domain`, links.every((link) => !link.startsWith('/')), links.join(' '))

  if (shot) {
    await field.fill('i beleive teh goverment will recieve it tommorow. it doesnt look seperate')
    await page.screenshot({ path: join(SHOTS, `${shot}.png`), fullPage: true })
  }

  // the same page when the font can't be fetched
  const broken = await browser.newPage(options)
  await broken.route('**/SelfSpellcheck-Regular.woff2', (route) => route.abort())
  await broken.goto(`${origin}${under}/`)
  await broken.waitForFunction(() => !document.getElementById('status').textContent.startsWith('loading'))
  check(`at ${where}: without the font the page says it didn't load`, (await broken.textContent('#status')).includes("didn't load"))
  check(`at ${where}: and still shows the text`, (await broken.locator('#field').inputValue()) === first)

  await page.close()
  await broken.close()
  server.close()
}

async function run(name) {
  const [launch, options] = setups[name]
  const browser = await launch().catch((error) => console.log(`\n${name}: not tested, ${error.message.split('\n')[0]}`))
  if (!browser) return 0
  const failed = []
  let passed = 0
  const check = (what, ok, detail = '') => (ok ? passed++ : failed.push(detail ? `${what} (${detail})` : what))
  await checkPage(browser, options, '/self-spellcheck', check, name.split(',')[0].replaceAll(' ', '-'))
  await checkPage(browser, options, '', check)
  console.log([`\n${name}, ${browser.browserType().name()} ${browser.version()}: ${passed} of ${passed + failed.length} checks pass`, ...failed.map((what) => `  FAIL ${what}`)].join('\n'))
  await browser.close()
  return failed.length
}

// six browsers at once is fine: each has one small page to look at
mkdirSync(SHOTS, { recursive: true })
const failures = await Promise.all(Object.keys(setups).map(run))
process.exit(failures.some(Boolean) ? 1 : 0)
