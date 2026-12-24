// what the browser checks share: the browsers, and screenshots of a line of
// text split into the part above the underline and the band the underline is in
import { chromium, firefox, webkit } from 'playwright-core'

export const launch = {
  chrome: () => chromium.launch({ channel: 'chrome' }),
  firefox: () => firefox.launch(),
  webkit: () => webkit.launch(),
}

// inter's vertical metrics and the bar from font/underline.py, in font units
const EM = 2048, ASCENDER = 1984, DESCENDER = 494, BAR_TOP = 210, BAR_THICKNESS = 70

// clip rectangles for an element's first line: all of it above the
// underline, and the band the underline is in. browsers may snap the baseline
// to a whole pixel, so the band is a pixel wider than the bar on each side.
export const regions = (page, selector) =>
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

export async function shoot(page, clip) {
  await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))))
  return { above: await page.screenshot({ clip: clip.above }), band: await page.screenshot({ clip: clip.band }) }
}
