// node demo/share.mjs
// photographs demo/share.html into demo/share.png. needs build/ (uv run font/build.py).
import { chromium } from 'playwright-core'
import { join } from 'node:path'
import { ROOT, serve } from '../test/serve.mjs'

const server = await serve()
const browser = await chromium.launch({ channel: 'chrome' })
const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 })
await page.goto(`http://127.0.0.1:${server.address().port}/demo/share.html`)
await page.evaluate(() => document.fonts.ready)
await page.screenshot({ path: join(ROOT, 'demo/share.png') })
await browser.close()
server.close()
