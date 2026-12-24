// node test/browsers.mjs [chrome] [firefox] [webkit]
// what real browsers display. needs build/ and site/ (uv run demo/export.py).
//
// chrome is the installed Google Chrome. firefox and webkit are the builds
// that come with playwright, not retail Firefox or Safari.
//
// everything is judged from pixels: text typed in Self Spellcheck has to look
// exactly like the corrected text in stock Inter above the underline, and
// has to have ink where the underline goes.
import { chromium, firefox, webkit } from 'playwright-core'
import { mkdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { ROOT, serve } from './serve.mjs'

const SHOTS = join(ROOT, 'build/browsers')
const launch = {
  chrome: () => chromium.launch({ channel: 'chrome' }),
  firefox: () => firefox.launch(),
  webkit: () => webkit.launch(),
}

// inter's vertical metrics and the bar from font/underline.py, in font units
const EM = 2048, ASCENDER = 1984, DESCENDER = 494, BAR_TOP = 210, BAR_THICKNESS = 70

// every written form on the list, as [typed, shown]
const title = (word) => word[0].toUpperCase() + word.slice(1)
const upper = (word) => word.toUpperCase()
const forms = readFileSync(join(ROOT, 'data/misspellings.csv'), 'utf8').trim().split('\n').slice(1).flatMap((line) => {
  const [wrong, right, skip] = line.split(',')
  const cases = [(word) => word, !skip.includes('title') && title, !skip.includes('upper') && upper]
  return cases.filter(Boolean).map((written) => [written(wrong), written(right)])
})
// the same every run: every nth form
const sample = (count) => forms.filter((_, i) => i % Math.floor(forms.length / count) === 0).slice(0, count)

const CORRECTED = [
  ...sample(120),
  [' teh ', ' the '], ['teh teh', 'the the'], ['teh.', 'the.'], ['(teh)', '(the)'],
  ['"teh"', '"the"'], ['“teh”', '“the”'], ['teh—teh', 'the—the'], ["teh's", "the's"],
  ['tommorow’s', 'tomorrow’s'], ["'teh'", "'the'"], ['(RECIEVE)', '(RECEIVE)'],
  ['I will recieve teh package tommorow.', 'I will receive the package tomorrow.'],
]
const UNCHANGED = [
  'tehran', 'Tehran', 'xteh', 'tehs', 'recievable', 'seperateness', 'tEh', 'TEh', 'www.adn.com', 'pathway/hsa/x',
  'teh2', '2teh', 'teh_', '_teh', 'teh-teh', 'Lien-teh', 'RECIEVE-', 'tehé', 'éteh', 'teh\u0301', "l'teh", 'l’teh',
  'Teh', 'TEH', 'EHR', 'Feild', 'the', 'THE', 'receive', 'tomorrow',
  'The quick brown fox jumps over the lazy dog.', 'AVATAR To: Wolf (A-B) 10:30 -> 3 x 4',
]
// what the field shows after each key. a trailing _ means underlined.
const TYPED = [
  ['tehran', ['t', 'te', 'the_', 'tehr', 'tehra', 'tehran']],
  ['teh cat', ['t', 'te', 'the_', 'the _', 'the c_', 'the ca_', 'the cat_']],
  ['recieveable', ['r', 're', 'rec', 'reci', 'recie', 'reciev', 'receive_', 'recievea', 'recieveab', 'recieveabl', 'recieveable']],
  ['tommorrow', ['t', 'to', 'tom', 'tomm', 'tommo', 'tommor', 'tommorr', 'tommorro', 'tomorrow_']],
  ['tomorow', ['t', 'to', 'tom', 'tomo', 'tomor', 'tomoro', 'tomorrow_']],
]
// things a page can do to the text. reported, not asserted: [name, html, expected html, css]
const PROBES = [
  ['corrects with letter-spacing', 'teh', 'the', 'letter-spacing: 2px'],
  ['corrects with calt turned off', 'teh', 'the', 'font-feature-settings: "calt" 0'],
  ['corrects text-transform: uppercase', 'recieve', 'receive', 'text-transform: uppercase'],
  ['corrects a word split across a span', 'te<span>h</span>', 'the', ''],
  ['wrongly corrects teh + "ran" in a coloured span', 'teh<span style="color:#00f">ran</span>', 'the<span style="color:#00f">ran</span>', ''],
  ['wrongly corrects teh + "ran" in italics', 'teh<i>ran</i>', 'the<i>ran</i>', ''],
  ['wrongly corrects teh + a Greek letter', 'tehλ', 'theλ', ''],
  ['wrongly corrects teh + a letter from a fallback font', 'teh中', 'the中', ''],
]

// clip rectangles for an element's first line: all of it above the
// underline, and the band the underline is in. browsers may snap the baseline
// to a whole pixel, so the band is a pixel wider than the bar on each side.
const regions = (page, selector) =>
  page.evaluate(([selector, EM, ASCENDER, DESCENDER, BAR_TOP, BAR_THICKNESS]) => {
    const element = document.querySelector(selector)
    const box = element.getBoundingClientRect()
    const css = getComputedStyle(element)
    const size = parseFloat(css.fontSize)
    const top = box.top + parseFloat(css.borderTopWidth) + parseFloat(css.paddingTop)
    const leading = parseFloat(css.lineHeight) - ((ASCENDER + DESCENDER) / EM) * size
    const barTop = top + leading / 2 + ((ASCENDER + BAR_TOP) / EM) * size
    const x = Math.ceil(box.left) + 2, y = Math.ceil(box.top) + 2, width = Math.floor(box.width) - 4
    const bandTop = Math.floor(barTop) - 1
    const bandBottom = Math.ceil(barTop + (BAR_THICKNESS / EM) * size) + 1
    return { above: { x, y, width, height: bandTop - y }, band: { x, y: bandTop, width, height: bandBottom - bandTop } }
  }, [selector, EM, ASCENDER, DESCENDER, BAR_TOP, BAR_THICKNESS])

async function shoot(page, clip) {
  await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))))
  return { above: await page.screenshot({ clip: clip.above }), band: await page.screenshot({ clip: clip.band }) }
}

// static text in a plain div
async function checkRendering(page, check, note) {
  await page.goto('/test/browsers.html')
  await page.evaluate(() => Promise.all(['Self Spellcheck', 'Inter Stock'].map((family) => document.fonts.load(`48px "${family}"`))))
  const clip = await regions(page, '#sample')
  const render = async (family, html, css = '') => {
    await page.evaluate(([family, html, css]) => {
      const sample = document.getElementById('sample')
      sample.style.cssText = `font-family: "${family}"; ${css}`
      sample.innerHTML = html
    }, [family, html, css])
    return shoot(page, clip)
  }
  const blank = await render('Inter Stock', '')

  for (const [typed, shown] of CORRECTED) {
    const ours = await render('Self Spellcheck', typed)
    const inter = await render('Inter Stock', shown)
    check(`"${typed}" shows "${shown}", underlined`, ours.above.equals(inter.above) && !ours.band.equals(inter.band))
  }
  for (const text of UNCHANGED) {
    const ours = await render('Self Spellcheck', text)
    const inter = await render('Inter Stock', text)
    check(`"${text}" looks like stock Inter`, ours.above.equals(inter.above) && ours.band.equals(inter.band))
  }
  for (const [name, html, expected, css] of PROBES) {
    const ours = await render('Self Spellcheck', html, css)
    const inter = await render('Inter Stock', expected, css)
    note(name, ours.above.equals(inter.above) && !ours.band.equals(blank.band))
  }

  // caret x before each character, from dom ranges
  const stops = (family, text) =>
    page.evaluate(([family, text]) => {
      const sample = document.getElementById('sample')
      sample.style.cssText = `font-family: "${family}"`
      sample.textContent = text
      const range = document.createRange()
      range.setStart(sample.firstChild, 0)
      return Array.from(text, (_, i) => {
        range.setEnd(sample.firstChild, i + 1)
        return Math.round(range.getBoundingClientRect().width * 100) / 100
      })
    }, [family, text])
  const same = (a, b) => a.length === b.length && a.every((x, i) => Math.abs(x - b[i]) <= 0.02)

  for (const [wrong, right] of sample(40).filter(([wrong, right]) => wrong.length === right.length)) {
    check(`caret stops in "${wrong}" are those of "${right}"`, same(await stops('Self Spellcheck', wrong), await stops('Inter Stock', right)))
  }
  const glyphs = await stops('Inter Stock', 'tomorrow')
  const merged = await stops('Self Spellcheck', 'tommorrow') // "mm" is one glyph
  const split = await stops('Self Spellcheck', 'tomorow') // "r" is two glyphs
  check('"tommorrow": every stop but the one inside "mm" is on a glyph edge', same(merged.toSpliced(2, 1), glyphs))
  check('"tommorrow": the stop inside "mm" is in the middle of the m', Math.abs(merged[2] - (glyphs[1] + glyphs[2]) / 2) < 0.6)
  check('"tomorow": stops are on glyph edges, none between the two r', same(split, glyphs.toSpliced(4, 1)))

  check('selecting corrected text gives the typed text', (await page.evaluate(() => {
    const sample = document.getElementById('sample')
    sample.textContent = 'teh recieve tommorrow'
    getSelection().selectAllChildren(sample)
    return getSelection().toString()
  })) === 'teh recieve tommorrow')
}

// typing and editing in the demo page. a second copy of the page, with the
// field set to stock inter, renders what each state should look like.
async function checkTyping(context, check, note, name) {
  const page = await context.newPage()
  const reference = await context.newPage()
  for (const p of [page, reference]) {
    await p.goto('/site/')
    await p.addStyleTag({ content: 'textarea { caret-color: transparent }' })
    await p.evaluate(() => Promise.all(['Self Spellcheck', 'Inter Stock'].map((family) => document.fonts.load(`24px "${family}"`))))
    await p.focus('#field')
  }
  await reference.evaluate(() => (document.getElementById('field').style.fontFamily = '"Inter Stock"'))
  const clip = await regions(page, '#field')
  const expected = async (text) => {
    await reference.evaluate((text) => (document.getElementById('field').value = text), text)
    return shoot(reference, clip)
  }
  const blank = await expected('')

  const shows = async (state) => {
    const underlined = state.endsWith('_')
    const want = await expected(underlined ? state.slice(0, -1) : state)
    const got = await shoot(page, clip)
    return got.above.equals(want.above) && got.band.equals(blank.band) !== underlined
  }
  const raw = () => page.evaluate(() => document.getElementById('field').value)
  const caret = (offset) => page.evaluate((offset) => document.getElementById('field').setSelectionRange(offset, offset), offset)
  const start = async (text = '') => {
    await page.evaluate(() => (document.getElementById('field').value = ''))
    await page.keyboard.type(text)
  }

  for (const [keys, states] of TYPED) {
    await start()
    const wrong = []
    for (const [i, key] of [...keys].entries()) {
      await page.keyboard.type(key)
      if (!(await shows(states[i]))) wrong.push(states[i])
    }
    check(`typing "${keys}" shows ${states.join(' | ')}`, wrong.length === 0, `wrong at ${wrong.join(' | ')}`)
  }
  check('the raw text is mirrored under the field', (await page.textContent('#raw')) === (await raw()))

  // a sample of the list, typed key by key. only the end state is checked:
  // a few typos pass through another typo on the way.
  const stuck = []
  for (const [typed, shown] of sample(60)) {
    await start()
    for (const key of typed) await page.keyboard.type(key)
    if ((await raw()) !== typed || !(await shows(shown + '_'))) stuck.push(typed)
  }
  check('60 typos from the list show corrected after their last key', stuck.length === 0, stuck.join(' '))

  const sentence = 'teh tommorrow tomorow x'
  await start(sentence)
  const offsets = []
  for (const key of ['ArrowLeft', 'ArrowRight']) {
    for (let i = 0; i < sentence.length; i++) {
      await page.keyboard.press(key)
      offsets.push(await page.evaluate(() => document.getElementById('field').selectionStart))
    }
  }
  const steps = [...sentence].map((_, i) => i)
  check('arrow keys move one typed character at a time', offsets.join() === [...steps.toReversed(), ...steps.map((i) => i + 1)].join())

  await start('teh')
  await caret(2)
  await page.keyboard.press('Backspace')
  check('backspace inside "teh" leaves "th", shown as typed', (await raw()) === 'th' && (await shows('th')))
  await page.keyboard.type('e')
  check('typing the "e" back shows "the" again', (await raw()) === 'teh' && (await shows('the_')))

  await start('tommorrow')
  await caret(3)
  await page.keyboard.press('Backspace')
  check('backspace between the two m of "tommorrow" leaves "tomorrow", no underline', (await raw()) === 'tomorrow' && (await shows('tomorrow')))

  await start('teh')
  await caret(0)
  await page.keyboard.type('x')
  check('typing "x" in front of "teh" undoes the correction', await shows('xteh'))
  await page.keyboard.press('Backspace')
  check('deleting it brings the correction back', await shows('the_'))

  await start('tehran')
  for (let i = 0; i < 3; i++) await page.keyboard.press('Backspace')
  check('deleting "ran" from "tehran" shows "the"', await shows('the_'))

  await start('recive')
  await caret(4)
  await page.keyboard.type('e')
  check('inserting "e" into "recive" shows "receive"', (await raw()) === 'recieve' && (await shows('receive_')))

  await start('seperate teh')
  await caret(8)
  await page.keyboard.type('x')
  check('"seperatex teh": only the second word stays corrected', await shows('seperatex the_'))

  await start('teh recieve tommorrow')
  await page.keyboard.press('ControlOrMeta+a')
  await page.keyboard.press('ControlOrMeta+c')
  await page.evaluate(() => document.body.appendChild(Object.assign(document.createElement('textarea'), { id: 'paste' })).focus())
  await page.keyboard.press('ControlOrMeta+v')
  const pasted = await page.inputValue('#paste')
  await page.evaluate(() => document.getElementById('paste').remove())
  if (pasted) check('copy and paste gives the typed text', pasted === 'teh recieve tommorrow', pasted)
  else note('copy and paste', 'could not be driven in this browser, not tested')

  await page.addStyleTag({ content: 'textarea { caret-color: auto }' })
  await page.focus('#field')
  await start('I think teh report is definately seperate. We will recieve it tommorow, not in Tehran.')
  const box = await page.locator('body').boundingBox()
  await page.screenshot({ path: join(SHOTS, `${name}.png`), clip: { x: box.x - 24, y: 0, width: box.width + 48, height: 320 } })
}

async function run(name, server) {
  const browser = await launch[name]().catch((error) => console.log(`\n${name}: not tested, ${error.message.split('\n')[0]}`))
  if (!browser) return 0
  const failed = [], notes = []
  let passed = 0
  const check = (what, ok, detail = '') => (ok ? passed++ : failed.push(detail ? `${what} (${detail})` : what))
  const note = (what, value) => notes.push(`${what}: ${value === true ? 'yes' : value === false ? 'no' : value}`)

  const context = await browser.newContext({
    baseURL: `http://127.0.0.1:${server.address().port}`,
    viewport: { width: 1440, height: 700 },
    deviceScaleFactor: 1,
  })
  await checkRendering(await context.newPage(), check, note)
  await checkTyping(context, check, note, name)

  const lines = [`\n${name} ${browser.version()}: ${passed} of ${passed + failed.length} checks pass`]
  console.log([...lines, ...failed.map((what) => `  FAIL ${what}`), ...notes.map((line) => `  ${line}`)].join('\n'))
  await browser.close()
  return failed.length
}

// the browsers don't share anything, so they run side by side
mkdirSync(SHOTS, { recursive: true })
const server = await serve()
const names = process.argv.length > 2 ? process.argv.slice(2) : Object.keys(launch)
const failures = await Promise.all(names.map((name) => run(name, server)))
server.close()
process.exit(failures.some(Boolean) ? 1 : 0)
