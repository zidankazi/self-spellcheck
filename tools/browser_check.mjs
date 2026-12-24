// Real-browser checks for the Self Spellcheck font.
//
//   node tools/browser_check.mjs [chrome] [firefox] [webkit]
//
// "chrome" is the installed Google Chrome. "firefox" and "webkit" are the
// browser builds that ship with Playwright, not the retail Firefox or Safari.
//
// What is displayed is judged from pixels: a string typed in Self Spellcheck
// must render exactly like the corrected string in stock Inter (above the
// underline), and must have ink in the underline band if it was corrected.

import { chromium, firefox, webkit } from "playwright-core";
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const OUT = path.join(ROOT, "build", "browser-check");

// Inter's vertical metrics and the default underline, in font units.
const METRICS = { upm: 2048, ascender: 1984, descender: 494, barTop: 210, barThickness: 70 };

const LAUNCHERS = {
  chrome: () => chromium.launch({ channel: "chrome" }),
  firefox: () => firefox.launch(),
  webkit: () => webkit.launch(),
};
const LABELS = {
  chrome: "Google Chrome (installed)",
  firefox: "Firefox (Playwright build)",
  webkit: "WebKit (Playwright build, not retail Safari)",
};

// ---------------------------------------------------------------- test data

const pairs = fs
  .readFileSync(path.join(ROOT, "data", "misspellings.csv"), "utf8")
  .trim()
  .split("\n")
  .slice(1)
  .map((line) => line.split(",").map((s) => s.trim()));
const title = (w) => w[0].toUpperCase() + w.slice(1);
const cased = pairs.flatMap(([w, r]) => [
  [w, r],
  [title(w), title(r)],
  [w.toUpperCase(), r.toUpperCase()],
]);

const CORRECTED = [
  ...cased,
  [" teh ", " the "], ["teh teh", "the the"], ["teh.", "the."], ["teh,", "the,"],
  ["(teh)", "(the)"], ['"teh"', '"the"'], ["\u201cteh\u201d", "\u201cthe\u201d"],
  ["teh-teh", "the-the"], ["well-teh", "well-the"], ["teh's", "the's"],
  ["tommorow\u2019s", "tomorrow\u2019s"], ["'teh'", "'the'"], ["(TEH)", "(THE)"],
  ["TEH-TEH", "THE-THE"], ["teh/teh", "the/the"], ["teh 2", "the 2"],
  ["I will recieve teh package tommorow.", "I will receive the package tomorrow."],
  ["Teh files are definately seperate.", "The files are definitely separate."],
];
const UNCHANGED = [
  "tehran", "Tehran", "TEHRAN", "xteh", "tehs", "ateh", "recieved", "seperately",
  "tEh", "teH", "TEh", "teh2", "2teh", "teh_", "_teh", "teh\u00e9", "\u00e9teh",
  "teh\u0301", "l'teh", "l\u2019teh",
  "the", "The", "THE", "receive", "separate", "definitely", "tomorrow",
  "The quick brown fox jumps over the lazy dog.",
  "AVATAR To: Wolf (A-B) 10:30 -> 3 x 4",
];

// Typed one key at a time; what the field must display after each key.
// A trailing "_" marks a displayed state that is underlined.
const TYPING = [
  { keys: "tehran", shows: ["t", "te", "the_", "tehr", "tehra", "tehran"] },
  { keys: "teh cat", shows: ["t", "te", "the_", "the _", "the c_", "the ca_", "the cat_"] },
  { keys: "recieved", shows: ["r", "re", "rec", "reci", "recie", "reciev", "receive_", "recieved"] },
  {
    keys: "tommorrow",
    shows: ["t", "to", "tom", "tomm", "tommo", "tommor", "tommorr", "tommorro", "tomorrow_"],
  },
  { keys: "tomorow", shows: ["t", "to", "tom", "tomo", "tomor", "tomoro", "tomorrow_"] },
];

// ------------------------------------------------------------------ helpers

function serve() {
  const types = { ".html": "text/html", ".woff2": "font/woff2", ".ttf": "font/ttf", ".js": "text/javascript" };
  const server = http.createServer((request, response) => {
    let file = path.normalize(path.join(ROOT, decodeURIComponent(new URL(request.url, "http://x").pathname)));
    if (!file.startsWith(ROOT)) return response.writeHead(403).end();
    if (fs.existsSync(file) && fs.statSync(file).isDirectory()) file = path.join(file, "index.html");
    if (!fs.existsSync(file)) return response.writeHead(404).end();
    response.writeHead(200, { "content-type": types[path.extname(file)] ?? "application/octet-stream" });
    fs.createReadStream(file).pipe(response);
  });
  return new Promise((resolve) => server.listen(0, "127.0.0.1", () => resolve(server)));
}

// Clip rectangles for the first line of text in an element: everything above
// the underline, and the underline band itself.
async function regions(page, selector) {
  return page.evaluate(
    ([selector, m]) => {
      const el = document.querySelector(selector);
      const rect = el.getBoundingClientRect();
      const style = getComputedStyle(el);
      const px = (v) => parseFloat(v) || 0;
      const size = px(style.fontSize);
      const top = rect.top + px(style.borderTopWidth) + px(style.paddingTop);
      const content = ((m.ascender + m.descender) / m.upm) * size;
      const baseline = top + (px(style.lineHeight) - content) / 2 + (m.ascender / m.upm) * size;
      const barTop = baseline + (m.barTop / m.upm) * size;
      const barBottom = barTop + (m.barThickness / m.upm) * size;
      const x = Math.ceil(rect.left) + 2;
      const width = Math.floor(rect.width) - 4;
      const y = Math.ceil(rect.top) + 2;
      // Browsers may snap the baseline to a whole pixel, so the band is
      // taken one pixel wider on each side than the computed bar.
      const bandTop = Math.floor(barTop) - 1;
      return {
        above: { x, y, width, height: bandTop - y },
        band: { x, y: bandTop, width, height: Math.ceil(barBottom) + 1 - bandTop },
      };
    },
    [selector, METRICS],
  );
}

const settle = (page) =>
  page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))));

class Results {
  constructor() {
    this.checks = [];
    this.notes = {};
  }
  check(group, name, ok, detail = "") {
    this.checks.push({ group, name, ok: Boolean(ok), detail });
  }
  note(key, value) {
    this.notes[key] = value;
  }
}

// ------------------------------------------------------------ harness checks

async function harnessChecks(page, base, results) {
  await page.goto(`${base}/tools/harness.html`);
  const loaded = await page.evaluate(async () => {
    const out = {};
    for (const family of ["Spell", "SpellPlain", "Stock"]) {
      await document.fonts.load(`48px "${family}"`);
      out[family] = document.fonts.check(`48px "${family}"`);
    }
    return out;
  });
  results.check("setup", "fonts loaded", Object.values(loaded).every(Boolean), JSON.stringify(loaded));

  const clip = await regions(page, "#sample");
  const full = { x: clip.above.x, y: clip.above.y, width: clip.above.width, height: 76 };
  const cache = new Map();
  async function render(family, html, style = "") {
    const key = `${family}|${style}|${html}`;
    if (!cache.has(key)) {
      await page.evaluate(
        ([family, html, style]) => {
          const el = document.getElementById("sample");
          el.style.cssText = style;
          el.style.fontFamily = `"${family}"`;
          el.innerHTML = html;
        },
        [family, html, style],
      );
      await settle(page);
      cache.set(key, {
        above: await page.screenshot({ clip: clip.above }),
        band: await page.screenshot({ clip: clip.band }),
        full: await page.screenshot({ clip: full }),
      });
    }
    return cache.get(key);
  }
  const escape = (text) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;");
  const blankBand = (await render("Stock", "")).band;

  for (const [typed, displayed] of CORRECTED) {
    const ours = await render("Spell", escape(typed));
    const plain = await render("SpellPlain", escape(typed));
    const stock = await render("Stock", escape(displayed));
    const raw = await render("Stock", escape(typed));
    results.check("corrected", `"${typed}" shows "${displayed}"`,
      ours.above.equals(stock.above) && !ours.above.equals(raw.above));
    results.check("corrected", `"${typed}" is underlined`, !ours.band.equals(stock.band));
    results.check("underline off", `"${typed}" is pixel-identical to "${displayed}" in stock Inter`,
      plain.full.equals(stock.full));
  }
  for (const text of UNCHANGED) {
    const ours = await render("Spell", escape(text));
    const plain = await render("SpellPlain", escape(text));
    const stock = await render("Stock", escape(text));
    results.check("unchanged", `"${text}" is pixel-identical to stock Inter`,
      ours.full.equals(stock.full) && plain.full.equals(stock.full));
  }

  // Situations a page can create. Recorded, not asserted.
  async function shows(html, expectedHtml, style = "") {
    const ours = await render("Spell", html, style);
    const stock = await render("Stock", expectedHtml, style);
    return ours.above.equals(stock.above) && !ours.band.equals(blankBand);
  }
  results.note("probes", {
    "letter-spacing: 2px keeps the correction": await shows("teh", "the", "letter-spacing: 2px"),
    'font-feature-settings "calt" 0 keeps the correction': await shows("teh", "the", 'font-feature-settings: "calt" 0'),
    "font-variant-ligatures: none keeps the correction": await shows("teh", "the", "font-variant-ligatures: none"),
    "text-transform: uppercase still corrects (TEH -> THE)": await shows("teh", "the", "text-transform: uppercase"),
    'word split by a same-font span ("te<span>h</span>") is corrected':
      await shows('te<span style="color:#000">h</span>', "the"),
    'wrongly corrects "teh" + "ran" in a same-font coloured span':
      await shows('teh<span style="color:#00f">ran</span>', 'the<span style="color:#00f">ran</span>'),
    'wrongly corrects "teh" + "ran" in an italic span':
      await shows("teh<i>ran</i>", "the<i>ran</i>"),
    'wrongly corrects "teh" directly followed by a letter from a fallback font (teh\u4e2d)':
      await shows("teh\u4e2d", "the\u4e2d"),
    'wrongly corrects "teh" directly followed by a Greek letter (teh\u03bb)':
      await shows("teh\u03bb", "the\u03bb"),
    'wrongly corrects "teh" directly after a Cyrillic letter (\u044fteh)':
      await shows("\u044fteh", "\u044fthe"),
  });

  // Caret x-position before each character, measured with DOM ranges.
  const carets = (family, text) =>
    page.evaluate(
      ([family, text]) => {
        const el = document.getElementById("sample");
        el.style.cssText = "";
        el.style.fontFamily = `"${family}"`;
        el.textContent = text;
        const range = document.createRange();
        const xs = [0];
        for (let i = 1; i <= text.length; i++) {
          range.setStart(el.firstChild, 0);
          range.setEnd(el.firstChild, i);
          xs.push(Math.round(range.getBoundingClientRect().width * 100) / 100);
        }
        return xs;
      },
      [family, text],
    );
  const close = (a, b) => a.length === b.length && a.every((x, i) => Math.abs(x - b[i]) <= 0.02);

  for (const [typed, displayed] of pairs.filter(([w, r]) => w.length === r.length)) {
    results.check("caret", `"${typed}": caret stops match stock "${displayed}"`,
      close(await carets("Spell", typed), await carets("Stock", displayed)));
  }
  const stops = await carets("Stock", "tomorrow"); // 9 stops around 8 glyphs
  const merged = await carets("Spell", "tommorrow"); // 10 stops, "mm" is one glyph
  const split = await carets("Spell", "tomorow"); // 8 stops, "r" is two glyphs
  const inside = merged[3];
  results.note("caret", {
    'stock "tomorrow" stops': stops,
    '"tommorrow" stops': merged,
    '"tommorrow": stop between the two typed m, relative to the one displayed m':
      Math.abs(inside - (stops[2] + stops[3]) / 2) <= 0.6 ? "middle of the m"
      : Math.abs(inside - stops[2]) <= 0.02 ? "before the m"
      : Math.abs(inside - stops[3]) <= 0.02 ? "after the m"
      : `x=${inside}, m spans ${stops[2]}..${stops[3]}`,
    '"tomorow" stops': split,
  });
  results.check("caret", '"tommorrow": other stops sit on glyph boundaries of "tomorrow"',
    close([...merged.slice(0, 3), ...merged.slice(4)], stops));
  results.check("caret", '"tommorrow": caret positions never go backwards',
    merged.every((x, i) => i === 0 || x >= merged[i - 1]));
  results.check("caret", '"tomorow": stops sit on glyph boundaries, skipping the middle of "rr"',
    close(split, [...stops.slice(0, 5), ...stops.slice(6)]));

  results.check("copy", "selection text of a corrected element is the raw text",
    (await page.evaluate(() => {
      const el = document.getElementById("sample");
      el.style.fontFamily = '"Spell"';
      el.textContent = "teh recieve tommorrow";
      getSelection().selectAllChildren(el);
      const text = getSelection().toString();
      getSelection().removeAllRanges();
      return text;
    })) === "teh recieve tommorrow");

  // Rough layout cost: lay out a long text, alternating the two fonts.
  results.note("layout time", await page.evaluate(async () => {
    const words = ("the quick brown fox recieve jumps over teh lazy dog and will " +
      "definately arrive tommorow in a seperate box from Tehran ").split(" ");
    const flow = document.getElementById("flow");
    const run = (family, salt) => {
      // A different text each time, so no cached shaping result is reused.
      const text = Array.from({ length: 20000 }, (_, i) => words[(i * 7 + salt) % words.length] + ((i + salt) % 97)).join(" ");
      flow.style.fontFamily = `"${family}"`;
      const start = performance.now();
      flow.textContent = text;
      void flow.offsetHeight;
      const elapsed = performance.now() - start;
      flow.textContent = "";
      void flow.offsetHeight;
      return elapsed;
    };
    const times = { Stock: [], Spell: [] };
    for (let i = 0; i < 9; i++) for (const family of ["Stock", "Spell"]) times[family].push(run(family, i));
    const median = (xs) => xs.slice().sort((a, b) => a - b)[Math.floor(xs.length / 2)];
    return {
      "words laid out": 20000,
      "stock Inter, median ms": Math.round(median(times.Stock) * 10) / 10,
      "Self Spellcheck, median ms": Math.round(median(times.Spell) * 10) / 10,
    };
  }));
}

// --------------------------------------------------------------- demo checks

async function demoChecks(context, base, results, name) {
  const page = await context.newPage();
  const reference = await context.newPage();
  for (const p of [page, reference]) {
    await p.goto(`${base}/demo/`);
    await p.addStyleTag({ content: "textarea { caret-color: transparent !important; }" });
    await p.evaluate(() => document.fonts.ready);
    await p.evaluate(async () => {
      await document.fonts.load('24px "Self Spellcheck"');
      await document.fonts.load('24px "Inter Stock"');
    });
    await p.focus("#field");
  }
  await reference.evaluate(() => { document.getElementById("field").style.fontFamily = '"Inter Stock"'; });

  const attributes = await page.evaluate(() => {
    const field = document.getElementById("field");
    return { spellcheck: field.getAttribute("spellcheck"), family: getComputedStyle(field).fontFamily };
  });
  results.check("demo", "field uses Self Spellcheck with native spellcheck off",
    attributes.spellcheck === "false" && attributes.family.includes("Self Spellcheck"));

  const clip = await regions(page, "#field");
  const snap = async (p) => {
    await settle(p);
    return { above: await p.screenshot({ clip: clip.above }), band: await p.screenshot({ clip: clip.band }) };
  };
  const stock = async (text) => {
    await reference.evaluate((text) => { document.getElementById("field").value = text; }, text);
    return snap(reference);
  };
  const blank = await stock("");

  // `shows` is the expected display; a trailing "_" means underlined.
  async function displays(shows) {
    const underlined = shows.endsWith("_");
    const expected = await stock(underlined ? shows.slice(0, -1) : shows);
    const actual = await snap(page);
    return actual.above.equals(expected.above) && actual.band.equals(blank.band) !== underlined;
  }
  const value = () => page.evaluate(() => document.getElementById("field").value);
  const clear = async () => {
    await page.evaluate(() => {
      const field = document.getElementById("field");
      field.value = "";
      field.dispatchEvent(new Event("input"));
    });
    await page.focus("#field");
  };

  // Typing one key at a time.
  for (const { keys, shows } of TYPING) {
    await clear();
    const seen = [];
    for (let i = 0; i < keys.length; i++) {
      await page.keyboard.type(keys[i]);
      seen.push(await displays(shows[i]));
    }
    const wrong = shows.filter((_, i) => !seen[i]);
    results.check("typing", `"${keys}" key by key shows: ${shows.join(" | ")}`, wrong.length === 0,
      wrong.length ? `not as expected at: ${wrong.join(" | ")}` : "");
  }
  results.check("demo", "raw text is mirrored below the field",
    (await page.evaluate(() => document.getElementById("raw").textContent)) === (await value()));

  // Arrow keys move one typed character at a time, through corrected words.
  await clear();
  const sentence = "teh tommorrow tomorow x";
  await page.keyboard.type(sentence);
  const position = () => page.evaluate(() => document.getElementById("field").selectionStart);
  const left = [];
  for (let i = 0; i < sentence.length; i++) {
    await page.keyboard.press("ArrowLeft");
    left.push(await position());
  }
  const right = [];
  for (let i = 0; i < sentence.length; i++) {
    await page.keyboard.press("ArrowRight");
    right.push(await position());
  }
  results.check("caret", "ArrowLeft/ArrowRight step one typed character at a time",
    left.every((p, i) => p === sentence.length - 1 - i) && right.every((p, i) => p === i + 1),
    `left ${left.join(",")} right ${right.join(",")}`);

  // Backspace and insertion inside a corrected word edit the raw text.
  await clear();
  await page.keyboard.type("teh");
  await page.keyboard.press("ArrowLeft");
  await page.keyboard.press("Backspace");
  results.check("editing", 'backspace inside "teh" (before the h) leaves raw "th", shown as typed',
    (await value()) === "th" && (await displays("th")));
  await page.keyboard.type("e");
  results.check("editing", 'typing "e" back gives raw "teh", shown "the" underlined',
    (await value()) === "teh" && (await displays("the_")));
  await clear();
  await page.keyboard.type("tommorrow");
  for (let i = 0; i < 6; i++) await page.keyboard.press("ArrowLeft"); // between the two m
  await page.keyboard.press("Backspace");
  results.check("editing", 'backspace between the two m of "tommorrow" leaves raw "tomorrow", no underline',
    (await value()) === "tomorrow" && (await displays("tomorrow")));

  // Edits that turn a word into a misspelling or back, away from its end.
  const caretTo = (offset) =>
    page.evaluate((offset) => document.getElementById("field").setSelectionRange(offset, offset), offset);
  await clear();
  await page.keyboard.type("teh");
  await caretTo(0);
  await page.keyboard.type("x");
  results.check("editing", 'typing "x" in front of corrected "teh" shows "xteh" as typed',
    (await value()) === "xteh" && (await displays("xteh")));
  await caretTo(1);
  await page.keyboard.press("Backspace");
  results.check("editing", 'deleting that "x" again shows "the" underlined',
    (await value()) === "teh" && (await displays("the_")));
  await clear();
  await page.keyboard.type("tehran");
  for (let i = 0; i < 3; i++) await page.keyboard.press("Backspace");
  results.check("editing", 'deleting "ran" from "tehran" shows "the" underlined',
    (await value()) === "teh" && (await displays("the_")));
  await clear();
  await page.keyboard.type("recive");
  await caretTo(4);
  await page.keyboard.type("e");
  results.check("editing", 'inserting "e" into "recive" (raw "recieve") shows "receive" underlined',
    (await value()) === "recieve" && (await displays("receive_")));
  await clear();
  await page.keyboard.type("seperate teh");
  results.check("editing", 'two misspellings in a row: "seperate teh" shows "separate the"',
    await displays("separate the_"));
  await caretTo(8);
  await page.keyboard.type("d");
  results.check("editing", 'adding "d" to the first word un-corrects only that word ("seperated the")',
    (await value()) === "seperated teh" && (await displays("seperated the_")));

  // Copy gives the raw text.
  await clear();
  await page.keyboard.type("teh recieve tommorrow");
  await page.keyboard.press("ControlOrMeta+a");
  const selected = await page.evaluate(() => {
    const field = document.getElementById("field");
    return field.value.slice(field.selectionStart, field.selectionEnd);
  });
  await page.keyboard.press("ControlOrMeta+c");
  await page.evaluate(() => {
    const target = document.createElement("textarea");
    target.id = "paste-target";
    document.body.append(target);
    target.focus();
  });
  await page.keyboard.press("ControlOrMeta+v");
  const pasted = await page.evaluate(() => document.getElementById("paste-target").value);
  await page.evaluate(() => document.getElementById("paste-target").remove());
  if (pasted === "") {
    results.note("copy", `keyboard copy/paste produced nothing in this automated browser; not tested (selection was "${selected}")`);
  } else {
    results.check("copy", "select all, copy, paste elsewhere gives the raw text", pasted === "teh recieve tommorrow", pasted);
  }

  // Screenshots for people.
  await page.addStyleTag({ content: "textarea { caret-color: auto !important; }" });
  await clear();
  await page.keyboard.type("Teh report is definately seperate. I will recieve it tommorow, not in Tehran.");
  await settle(page);
  await page.screenshot({ path: path.join(OUT, `demo-${name}.png`), clip: { x: 0, y: 0, width: 760, height: 330 } });
  await page.evaluate(() => document.getElementById("field").setSelectionRange(4, 23));
  await settle(page);
  await page.screenshot({ path: path.join(OUT, `demo-${name}-selection.png`), clip: { x: 0, y: 0, width: 760, height: 330 } });
  await page.close();
  await reference.close();
}

// ---------------------------------------------------------------------- main

const wanted = process.argv.slice(2).length ? process.argv.slice(2) : Object.keys(LAUNCHERS);
fs.mkdirSync(OUT, { recursive: true });
const server = await serve();
const base = `http://127.0.0.1:${server.address().port}`;
const report = {};
let failed = 0;

for (const name of wanted) {
  const results = new Results();
  let browser;
  try {
    browser = await LAUNCHERS[name]();
  } catch (error) {
    report[name] = { label: LABELS[name], error: `could not launch: ${String(error.message).split("\n")[0]}` };
    console.log(`\n${LABELS[name]}: NOT TESTED (${report[name].error})`);
    continue;
  }
  const version = browser.version();
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 700 }, deviceScaleFactor: 1 });
    const page = await context.newPage();
    await harnessChecks(page, base, results);
    await page.close();
    await demoChecks(context, base, results, name);
  } catch (error) {
    results.check("run", "checks ran to completion", false, String(error.stack ?? error));
  }
  await browser.close();

  const bad = results.checks.filter((c) => !c.ok);
  failed += bad.length;
  report[name] = { label: LABELS[name], version, passed: results.checks.length - bad.length, failed: bad, notes: results.notes };
  console.log(`\n${LABELS[name]} ${version}: ${results.checks.length - bad.length}/${results.checks.length} checks passed`);
  for (const c of bad) console.log(`  FAIL [${c.group}] ${c.name}${c.detail ? ` -- ${c.detail}` : ""}`);
  for (const [key, note] of Object.entries(results.notes)) console.log(`  ${key}: ${JSON.stringify(note, null, 1).replace(/\n\s*/g, " ")}`);
}

server.close();
fs.writeFileSync(path.join(OUT, "report.json"), JSON.stringify(report, null, 2));
console.log(`\nReport and screenshots: ${path.relative(ROOT, OUT)}/`);
process.exit(failed ? 1 : 0);
