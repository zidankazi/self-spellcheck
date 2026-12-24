// node test/machine.mjs [chrome] [firefox] [webkit]
// what real browsers display with the spelling machine. needs build/
// (uv run machine/make.py).
//
// judged from pixels, as in browsers.mjs: text in Spelling Machine has to
// look exactly like what machine/slips.py says is shown, set in stock Inter,
// above the underline, and has to have ink where the underline goes.
import { mkdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { launch, regions, shoot } from './pixels.mjs'
import { ROOT, serve } from './serve.mjs'

const SHOTS = join(ROOT, 'build/browsers')
const SHOWN = JSON.parse(readFileSync(join(ROOT, 'build/SpellingMachine.json'), 'utf8'))
// the same every run: every nth slip
const slips = Object.keys(SHOWN).sort()
const sample = (count) => slips.filter((_, i) => i % Math.floor(slips.length / count) === 0).slice(0, count)
// what the field shows after each key. a trailing _ means underlined.
const states = (keys) => [...keys].map((_, i) => keys.slice(0, i + 1)).map((typed) => {
  const words = typed.split(' ')
  return words.map((word) => SHOWN[word] ?? word).join(' ') + (words.some((word) => word in SHOWN) ? '_' : '')
})

const CORRECTED = [
  ...sample(150).map((typed) => [typed, SHOWN[typed]]),
  [' goverment ', ' government '], ['goverment goverment', 'government government'], ['goverment.', 'government.'],
  ['(goverment)', '(government)'], ['"goverment"', '"government"'], ['“goverment”', '“government”'],
  ['goverment—goverment', 'government—government'], ["goverment's", "government's"], ['(GOVERMENT)', '(GOVERNMENT)'],
  ['The goverment said thier report was diferent.', 'The government said their report was different.'],
  ['a font that fixse your typng mistkes', 'a font that fixes your typing mistakes'],
]
const UNCHANGED = [
  'government', 'Government', 'GOVERNMENT', 'xgoverment', 'govermental', 'gOverment', 'GOverment', 'GOVERment',
  'goverment2', '2goverment', 'goverment_', 'self-goverment', 'goverment-', 'govermenté', 'égoverment', 'goverment\u0301',
  "l'goverment", 'l’goverment', 'www.goverment.com', 'path/goverment', 'govermnet', 'govirnment', 'governmen',
  'though', 'sate', 'ordre', 'Feild', 'FEILD', 'busines', 'wold', 'aong', 'becme', 'NASA', 'iPhone', "O'Brien",
  'The quick brown fox jumps over the lazy dog.', 'AVATAR To: Wolf (A-B) 10:30 -> 3 x 4',
]
const TYPED = ['a font that fixse your typng mistkes', 'goverment', 'governent', 'thier', 'tommorrow', 'tomorow ok', 'governments', 'GOVERMENT', 'Diferent', 'becuase teh', 'governmetn']
// things a page can do to the text. reported, not asserted: [name, html, expected html, css]
const PROBES = [
  ['corrects with letter-spacing', 'thier', 'their', 'letter-spacing: 2px'],
  ['corrects with calt turned off', 'goverment', 'government', 'font-feature-settings: "calt" 0'],
  ['corrects text-transform: uppercase', 'goverment', 'government', 'text-transform: uppercase'],
  ['corrects a word split across a span', 'gover<span>ment</span>', 'government', ''],
  ['wrongly corrects goverment + "al" in a coloured span', 'goverment<span style="color:#00f">al</span>', 'government<span style="color:#00f">al</span>', ''],
  ['wrongly corrects goverment + "al" in italics', 'goverment<i>al</i>', 'government<i>al</i>', ''],
  ['wrongly corrects goverment + a letter from a fallback font', 'goverment中', 'government中', ''],
]

// static text in a plain div
async function checkRendering(page, check, note) {
  await page.goto('/test/browsers.html')
  await page.evaluate(() => Promise.all(['Spelling Machine', 'Inter Stock'].map((family) => document.fonts.load(`48px "${family}"`))))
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
    const ours = await render('Spelling Machine', typed)
    const inter = await render('Inter Stock', shown)
    check(`"${typed}" shows "${shown}", underlined`, ours.above.equals(inter.above) && !ours.band.equals(inter.band))
  }
  for (const text of UNCHANGED) {
    const ours = await render('Spelling Machine', text)
    const inter = await render('Inter Stock', text)
    check(`"${text}" looks like stock Inter`, ours.above.equals(inter.above) && ours.band.equals(inter.band))
  }
  for (const [name, html, expected, css] of PROBES) {
    const ours = await render('Spelling Machine', html, css)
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

  for (const typed of sample(400).filter((typed) => typed.length === SHOWN[typed].length).slice(0, 40)) {
    check(`caret stops in "${typed}" are those of "${SHOWN[typed]}"`, same(await stops('Spelling Machine', typed), await stops('Inter Stock', SHOWN[typed])))
  }
  const glyphs = await stops('Inter Stock', 'tomorrow')
  const merged = await stops('Spelling Machine', 'tommorrow') // "mm" is one glyph
  const split = await stops('Spelling Machine', 'tomorow') // the second "o" is two glyphs, "or"
  check('"tommorrow": every stop but the one inside "mm" is on a glyph edge', same(merged.toSpliced(2, 1), glyphs))
  check('"tommorrow": the stop inside "mm" is in the middle of the m', Math.abs(merged[2] - (glyphs[1] + glyphs[2]) / 2) < 0.6)
  check('"tomorow": stops are on glyph edges, none between "o" and the "r" that was left out', same(split, glyphs.toSpliced(3, 1)))

  check('selecting corrected text gives the typed text', (await page.evaluate(() => {
    const sample = document.getElementById('sample')
    sample.textContent = 'goverment thier tommorrow'
    getSelection().selectAllChildren(sample)
    return getSelection().toString()
  })) === 'goverment thier tommorrow')
}

// typing and editing in the demo page. a second copy of the page, with the
// field set to stock inter, renders what each state should look like.
async function checkTyping(context, check, note, name) {
  const page = await context.newPage()
  const reference = await context.newPage()
  for (const p of [page, reference]) {
    await p.goto('/demo/machine.html')
    await p.addStyleTag({ content: 'textarea { caret-color: transparent }' })
    await p.evaluate(() => Promise.all(['Spelling Machine', 'Inter Stock'].map((family) => document.fonts.load(`24px "${family}"`))))
    await p.focus('#field')
  }
  await reference.evaluate(() => (document.getElementById('field').style.fontFamily = '"Inter Stock"'))
  const clip = await regions(page, '#field')
  const expected = async (text) => {
    await reference.evaluate((text) => (document.getElementById('field').value = text), text)
    return shoot(reference, clip)
  }
  // the band is compared with the same text in stock inter, not with a blank
  // one: a "g" reaches down into it
  const shows = async (state) => {
    const underlined = state.endsWith('_')
    const want = await expected(underlined ? state.slice(0, -1) : state)
    const got = await shoot(page, clip)
    return got.above.equals(want.above) && got.band.equals(want.band) !== underlined
  }
  const raw = () => page.evaluate(() => document.getElementById('field').value)
  const caret = (offset) => page.evaluate((offset) => document.getElementById('field').setSelectionRange(offset, offset), offset)
  const start = async (text = '') => {
    await page.evaluate(() => (document.getElementById('field').value = ''))
    await page.keyboard.type(text)
  }
  // every key is checked, not only the last
  const typedWrong = async (keys) => {
    await start()
    const wrong = []
    for (const [i, key] of [...keys].entries()) {
      await page.keyboard.type(key)
      if (!(await shows(states(keys)[i]))) wrong.push(states(keys)[i])
    }
    return (await raw()) === keys ? wrong : ['the raw text']
  }

  for (const keys of TYPED) {
    const wrong = await typedWrong(keys)
    check(`typing "${keys}" shows ${states(keys).join(' | ')}`, wrong.length === 0, `wrong at ${wrong.join(' | ')}`)
  }
  check('the raw text is mirrored under the field', (await page.textContent('#raw')) === (await raw()))

  const stuck = []
  for (const typed of sample(60)) if ((await typedWrong(typed)).length) stuck.push(typed)
  check('60 slips typed key by key show as typed until the last key, then corrected', stuck.length === 0, stuck.join(' '))

  const sentence = 'thier tommorrow goverment x'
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

  await start('thier')
  await caret(3)
  await page.keyboard.press('Backspace')
  check('backspace inside "thier" leaves "ther", shown as typed', (await raw()) === 'ther' && (await shows('ther')))
  await page.keyboard.type('i')
  check('typing the "i" back shows "their" again', (await raw()) === 'thier' && (await shows('their_')))

  await start('tommorrow')
  await caret(3)
  await page.keyboard.press('Backspace')
  check('backspace between the two m of "tommorrow" leaves "tomorrow", no underline', (await raw()) === 'tomorrow' && (await shows('tomorrow')))

  await start('goverment')
  await caret(5)
  await page.keyboard.type('n')
  check('typing the missing "n" into "goverment" removes the underline', (await raw()) === 'government' && (await shows('government')))
  await page.keyboard.press('Backspace')
  check('deleting it brings the correction back', await shows('government_'))

  await start('goverment')
  await caret(0)
  await page.keyboard.type('x')
  check('typing "x" in front of "goverment" undoes the correction', await shows('xgoverment'))
  await page.keyboard.press('Backspace')
  check('deleting it brings the correction back', await shows('government_'))

  await start('govermental')
  for (let i = 0; i < 2; i++) await page.keyboard.press('Backspace')
  check('deleting "al" from "govermental" shows "government"', await shows('government_'))

  await start('goverment thier')
  await caret(9)
  await page.keyboard.type('x')
  check('"govermentx thier": only the second word stays corrected', await shows('govermentx their_'))

  await start('goverment')
  await page.keyboard.press('Shift+ArrowLeft')
  await page.keyboard.press('Shift+ArrowLeft')
  await page.keyboard.type('X')
  check('typing over a selection inside a corrected word replaces the typed letters', (await raw()) === 'govermeX' && (await shows('govermeX')))

  await start('goverment thier tommorrow')
  await page.keyboard.press('ControlOrMeta+a')
  await page.keyboard.press('ControlOrMeta+c')
  await page.evaluate(() => document.body.appendChild(Object.assign(document.createElement('textarea'), { id: 'paste' })).focus())
  await page.keyboard.press('ControlOrMeta+v')
  const pasted = await page.inputValue('#paste')
  await page.evaluate(() => document.getElementById('paste').remove())
  if (pasted) check('copy and paste gives the typed text', pasted === 'goverment thier tommorrow', pasted)
  else note('copy and paste', 'could not be driven in this browser, not tested')

  await page.addStyleTag({ content: 'textarea { caret-color: auto }' })
  await page.focus('#field')
  await start('a font that fixse your typng mistkes. The goverment said thier report was diferent, becuase tomorow never comes. Though not in Feild.')
  const box = await page.locator('body').boundingBox()
  await page.screenshot({ path: join(SHOTS, `machine-${name}.png`), clip: { x: box.x - 24, y: 0, width: box.width + 48, height: 320 } })
}

mkdirSync(SHOTS, { recursive: true })
const server = await serve()
let failures = 0
for (const name of process.argv.length > 2 ? process.argv.slice(2) : Object.keys(launch)) {
  const browser = await launch[name]().catch((error) => console.log(`\n${name}: not tested, ${error.message.split('\n')[0]}`))
  if (!browser) continue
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

  console.log(`\n${name} ${browser.version()}: ${passed} of ${passed + failed.length} checks pass`)
  for (const what of failed) console.log(`  FAIL ${what}`)
  for (const line of notes) console.log(`  ${line}`)
  failures += failed.length
  await browser.close()
}
server.close()
process.exit(failures ? 1 : 0)
