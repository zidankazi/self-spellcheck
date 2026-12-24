# self-spellcheck

Self Spellcheck is a font that fixes your typos. Type "teh" and you see "the",
with a thin line under it so you know the font stepped in. The text itself is
still "teh". Copy it and that's what you get.

There's no JavaScript doing this and no model. It's a list of misspellings
turned into substitution rules inside the font file, and the browser's own text
shaping does the rest. The font is based on [Inter](https://rsms.me/inter/).

```
typed   Teh report is definately seperate. I will recieve it tommorow, not in Tehran.
shown   The report is definitely separate. I will receive it tomorrow, not in Tehran.
```

![the demo page in Chrome](demo/screenshot.png)

This is a prototype with five words in it. I wanted to know whether browsers
would go along with the idea before making the list long. Mostly they do.

```sh
uv run font/build.py
uv run python -m http.server    # then open http://localhost:8000/demo/
```

## There is no rule for "replace this word"

OpenType substitution (GSUB) can turn one glyph into one, one into many, or many
into one. It can't turn many into many, so `sub t e h by t h e` isn't a thing.

What it can do is match a sequence and then run a small substitution at each
position. So every word is one rule that matches the whole misspelling, and
calls `e -> h` on the second letter and `h -> e` on the third:

```
sub t' lookup spell_single_0 e' lookup spell_single_3 h' lookup spell_single_0;
```

That works when the misspelling and the correction are the same length, and it
keeps one glyph per typed character, which is what the caret wants.

When the lengths differ I line the two words up by edit distance and only
change the glyph count where they differ. "tommorrow" has an extra m, so `m m`
becomes one `m` (a ligature) and the other seven letters stay one to one.
"tomorow" is missing an r, so its `r` becomes `r r` (a multiple substitution).
The other option was to collapse the whole word into one placeholder glyph and
expand that into the correction. It handles any pair, but then the browser only
knows the word as one lump, and the caret inside it lands wherever an even
split of the width puts it. I didn't want that for a letter swap.

The brief's length-changing example was "tommorow", but that has eight letters
and so does "tomorrow". I kept it and added "tommorrow" and "tomorow" so both
directions are actually exercised. That makes seven rows in
`data/misspellings.csv`, each built in lowercase, Titlecase and UPPERCASE.

## What counts as a word

"tehran" must not become "theran". The rule has to match a whole word, and all
a font can see is the glyphs on either side.

The obvious way is to require a space after the word. That doesn't work,
because browsers often hand the font one word at a time with no space in sight.
So the test is negative: the rule doesn't fire if the glyph before or after
continues a word, and the edge of the text counts as an edge.

What continues a word:

- Letters, including accented, Greek and Cyrillic ones, and combining accents.
  "tehé" is left alone.
- Digits and the underscore. "teh2" and "teh_count" look like identifiers.
- A letter and an apostrophe in front, as in "l'teh". That's one longer word.

What doesn't:

- A hyphen. "well-teh" is two words and gets corrected.
- An apostrophe after the word, or one in front with no letter before it.
  "tommorow's" and "'teh'" both get corrected.
- Everything else: spaces, punctuation, symbols.

Mixed case like "tEh" is left alone.

## The underline

A corrected word is drawn with underlined copies of its letters. Each copy is
the original Inter glyph plus one shared bar, stretched to the letter's width.
The copies also get every kerning and accent rule their originals have, so a
corrected word sits exactly where the correctly typed word would.

`uv run font/build.py --no-underline` builds the font without them. Then a
corrected word is glyph for glyph what stock Inter draws for the right spelling.

## Staying Inter

The new rules are appended after Inter's own and registered under `calt`,
which browsers turn on by default. Running last means Inter's substitutions
have already happened by the time mine look at the text, and nothing of Inter's
is edited.

The tests check that by comparison. Text with typos, shaped with this font,
has to give the same glyphs at the same positions as the corrected text shaped
with stock Inter. Ordinary text, every character Inter supports, and a dozen
feature combinations have to come out identical.

## What Chrome taught me

The first version passed every shaping test and worked in Firefox and WebKit.
In Chrome, "teh" worked and "recieve" never got corrected when I typed it.
Pasting it worked.

When you type, Chrome doesn't shape the line again from scratch. It keeps the
glyphs it already has, up to the last point the shaper marked as safe to break
at, and shapes only what's after that. "reciev" is six ordinary letters with
safe points between them, so when the last "e" arrived Chrome shaped it on its
own, and the font never saw the whole word. "teh" only worked by luck: Inter
kerns "te", and a kerned pair isn't a safe place to break.

The fix is a rule that matches any two word glyphs next to each other and
substitutes nothing. A rule that matches marks its glyphs as unsafe to break,
which makes every word one unit. It changes nothing on screen.

## Typing in it

`node test/browsers.mjs` drives the demo page and compares screenshots with
stock Inter. Chrome is the real one (159). Firefox (155) and WebKit (26.6) are
the builds that come with Playwright, not retail Firefox and Safari.

| | Chrome | Firefox | WebKit |
|---|---|---|---|
| all words, three cases, punctuation, boundaries | pass | pass | pass |
| typing letter by letter | pass | pass | pass |
| caret positions and arrow keys | pass | pass | pass |
| backspace and insertion inside a word | pass | pass | pass |
| copy and paste gives the typed text | pass | pass | pass |

That's 83 checks per browser. What they found about how it feels:

- Typing "tehran" flashes "the" after the third letter and goes back to "tehr"
  on the fourth, in all three browsers. The font can't know an "r" is coming.
- The same thing hits real typos. "recieve" is corrected, then typing a "d"
  undoes it, because "recieved" isn't in the list. Every inflection needs its
  own row.
- A correction appears on the last letter of the word, not on the space after
  it. Letters visibly swap places under the caret.
- The caret is fine. In same-length words it stops exactly where it does in
  Inter. In "tommorrow" the stop between the two typed m's is in the middle of
  the one m you see. In "tomorow" there's no stop between the two r's.
- Selection and backspace work on what you typed, not what you see. With "the"
  on screen, backspace removes the typed "h" and leaves "te". It's correct and
  it looks odd.

## Size and speed

`uv run bench/speed.py 1000`, on an Apple M4 with HarfBuzz 15.0.0, shaping 1,520
words of English, median of 15 runs. WOFF2 for both fonts comes from the same
compressor.

| | WOFF2 | whole text at once | one word at a time |
|---|---|---|---|
| Inter Regular | 140,944 bytes | 0.38 µs/word | 0.70 µs/word |
| Self Spellcheck, 7 pairs | 142,484 bytes | 0.63 µs/word | 0.98 µs/word |
| 1,000 made-up pairs | 192,140 bytes | 1.51 µs/word | 1.89 µs/word |

The seven pairs cost 1.5KB. Shaping is 1.4 to 1.6 times slower than Inter,
and more than half of that is the keep-words-whole rule, which looks at every
letter.

The last row is a scaling test, not a word list: 1,000 random pairs, built in
memory. It adds 51KB and takes 10 seconds to build. Shaping is about 3 to 4
times slower than Inter, still under two microseconds a word. All the word
rules are in one lookup and get tried in order, which is where the time goes.
I think a real list of that size is workable with a better rule layout, but I
haven't built that or tried it in a browser.

## Where it goes wrong

- Chrome drops the correction when `letter-spacing` is set. Firefox and WebKit
  keep it.
- Turning `calt` off turns the correction off, along with Inter's own
  contextual alternates. They share the switch.
- A word boundary the font can't see is no boundary. "teh" followed directly
  by italic "ran", by a Greek letter, or by a character from a fallback font is
  shaped on its own and wrongly corrected, in all three browsers. WebKit also
  splits at a coloured span.
- With an Inter stylistic set or character variant on (`ss01`, `cv11`), words
  containing a swapped letter aren't corrected.
- The underline is part of the glyph, so it's the text colour and can't be
  styled. The copies carry no hinting of their own for the bar.
- Not tested: retail Safari, retail Firefox, Windows, Linux, phones, input
  methods, and editors other than a `textarea` and plain page text.

## Layout

```
data/    misspellings.csv
vendor/  Inter 4.1 Regular, its license, where it came from
font/    rules, word boundaries, underlined glyphs, merge into Inter, build
test/    harfbuzz shaping tests, font file tests, browser checks
bench/   size and shaping time
demo/    the page
```

## Running it yourself

```sh
uv run font/build.py          # writes build/
uv run pytest                 # 378 tests, about a second
npm install
npx playwright-core install firefox webkit   # chrome is the one you have
node test/browsers.mjs
uv run bench/speed.py 1000
```

## Inter

The base is Inter 4.1 Regular by The Inter Project Authors, taken unmodified
from the official release. `vendor/inter-4.1/SOURCE.md` has the URL and
checksums. Inter is under the SIL Open Font License 1.1, and so is the font
this builds. The license declares no Reserved Font Name, but "Inter" is a
trademark of rsms, so the family is named Self Spellcheck. Inter's copyright
notice and license stay in the font, and `build/OFL.txt` goes out next to it.
