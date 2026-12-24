// node bench/typing.mjs [chrome] [firefox] [webkit]
// how long a keystroke takes to reach the screen with a long text in the demo
// field: from the key event to the next frame, for 200 keys typed at the end
// of about 5,000 words. once in Self Spellcheck, once with the field set to
// stock Inter. needs build/ (uv run font/build.py).
import { chromium, firefox, webkit } from 'playwright-core'
import { serve } from '../test/serve.mjs'

const launch = {
  chrome: () => chromium.launch({ channel: 'chrome' }),
  firefox: () => firefox.launch(),
  webkit: () => webkit.launch(),
}
const SENTENCE = 'The quick brown fox will definately recieve a seperate parcel tommorow, said teh courier from Tehran. '
const TYPED = 'i beleive teh goverment will recieve it tommorow and that is definately a seperate question. '

async function latencies(page, family) {
  await page.goto('/demo/')
  await page.evaluate(async ([family, text]) => {
    await document.fonts.load(`24px "${family}"`)
    const field = document.getElementById('field')
    field.style.fontFamily = `"${family}"`
    field.value = text
    field.focus()
    field.setSelectionRange(text.length, text.length)
    window.times = []
    field.addEventListener('keydown', () => {
      const pressed = performance.now()
      requestAnimationFrame(() => requestAnimationFrame(() => window.times.push(performance.now() - pressed)))
    })
  }, [family, SENTENCE.repeat(300)])
  for (const key of TYPED.repeat(3).slice(0, 200)) await page.keyboard.type(key, { delay: 40 })
  await page.waitForTimeout(200)
  const times = (await page.evaluate(() => window.times)).sort((a, b) => a - b)
  return { median: times[times.length >> 1], p95: times[Math.floor(times.length * 0.95)] }
}

const server = await serve()
for (const name of process.argv.length > 2 ? process.argv.slice(2) : Object.keys(launch)) {
  const browser = await launch[name]()
  const page = await browser.newPage({ baseURL: `http://127.0.0.1:${server.address().port}` })
  const inter = await latencies(page, 'Inter Stock')
  const ours = await latencies(page, 'Self Spellcheck')
  const ms = (t) => `${t.median.toFixed(1)}ms median, ${t.p95.toFixed(1)}ms p95`
  console.log(`${name} ${browser.version()}`)
  console.log(`  inter            ${ms(inter)}`)
  console.log(`  self spellcheck  ${ms(ours)}`)
  await browser.close()
}
server.close()
