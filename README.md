# self-spellcheck

Self Spellcheck is a font that fixes your typos. Type "teh" and you see "the",
with a thin line under it so you know the font stepped in. The text itself is
still "teh". Copy it and that's what you get.

There's no JavaScript doing this and no model. It's a list of 1,000 misspellings
turned into substitution rules inside the font file, and the browser's own text
shaping does the rest. The font is based on [Inter](https://rsms.me/inter/).

```
typed   I think teh report is definately seperate. We will recieve it tommorow, not in Tehran.
shown   I think the report is definitely separate. We will receive it tomorrow, not in Tehran.
```

![the demo page in Chrome](demo/screenshot.png)

```sh
uv run font/build.py
uv run python -m http.server    # then open http://localhost:8000/demo/
```

## There is no rule for "replace this word"

OpenType substitution (GSUB) can turn one glyph into one, one into many, or many
into one. It can't turn many into many, so `sub t e h by t h e` isn't a thing.

What it can do is match a sequence and then run a small substitution at each
position. So every word is one rule that matches the whole misspelling, and
calls `e -> h` on the second letter and `h -> e` on the third.

That works when the misspelling and the correction are the same length, and it
keeps one glyph per typed character, which is what the caret wants. 519 of the
1,000 pairs are like that.

When the lengths differ I line the two words up by edit distance and only
change the glyph count where they differ. "tommorrow" has an extra m, so `m m`
becomes one `m` (a ligature) and the other seven letters stay one to one.
"tomorow" is missing an r, so its `r` becomes `r r` (a multiple substitution).
The other option was to collapse the whole word into one placeholder glyph and
expand that into the correction. It handles any pair, but then the browser only
knows the word as one lump, and the caret inside it lands wherever an even
split of the width puts it. I didn't want that for a letter swap.

## What counts as a word

"tehran" must not become "theran". The rule has to match a whole word, and all
a font can see is the glyphs on either side.

The obvious way is to require a space after the word. That doesn't work,
because browsers often hand the font one word at a time with no space in sight.
So the test is negative: the rule doesn't fire if the glyph before or after
continues a word, and the edge of the text counts as an edge.

What continues a word:

- Letters, including accented, Greek and Cyrillic ones, and combining accents.
- Digits and the underscore. "teh2" and "teh_count" look like identifiers.
- A hyphen. I had this the other way round at first, so that "well-teh" got
  fixed. Then I ran Wikipedia through the font and saw what is attached to
  hyphens in real text: "Wu Lien-teh", "hsa-mir-3180", the suffix "-idae".
- A letter and an apostrophe in front, as in "l'teh" or "d'independance".
- A letter or digit and then a dot or a slash in front, as in `www.adn.com`
  or `/wiki/teh`. That's the inside of a URL. It costs the fix after a full
  stop with no space ("done.teh"), which I think is the right way round.

What doesn't: an apostrophe after the word ("tommorow's"), a quote mark in
front of it, spaces, punctuation, dashes, symbols.

Mixed case like "tEh" is left alone.

## The list

The list has two parts, and the split is about licenses. `data/SOURCES.md` has
the details.

657 pairs come from the autocorrect list in Apache OpenOffice, which is
Apache 2.0. It's what a word processor has been quietly fixing for twenty
years. It has no frequencies in it and it was made for letters and essays.

340 pairs are not copied from anywhere. The lists that are chosen by how often
people make each mistake are Wikipedia's and the ones built on it, which are
share-alike, and the GitHub Typo Corpus, which is "fix typo" commits from
permissively licensed repositories but has no license of its own. So
`data/make_list.py` writes the candidates itself: every single slip of a
common English word, meaning two letters swapped, one dropped, one doubled, or
one replaced. The corpus is only used to count. A candidate goes on the list
by how many different repositories fixed it, and the corpus is split in half
by repository first, so the other half is left to measure on. Three more pairs
are mine.

Ranked that way there are 1,101 candidates fixed in at least five
repositories. The list takes the top ones until it reaches 1,000 pairs, which
is everything fixed in seven or more: "paramter", "succesful", "fucntion",
"recieves". The correction has to be an ordinary word, in SCOWL up to size 60
and common on Wikipedia, which is what keeps "boostrap" and "exectuable" out.

`uv run data/make_list.py` drops 250 pairs on the way. Each one is in
`data/dropped.csv` with the reason:

| dropped because the typo | OpenOffice | generated |
|---|---|---|
| is an English word, in SCOWL up to size 80 ("themself", "form" for "from") | 10 | 165 |
| is a word in Spanish, French, German, Italian, Portuguese or Dutch ("anual") | 13 | 14 |
| is the start of a word people type ("whic", "defaul") | 10 | 15 |
| could as easily be another word ("wierd": weird or wired) | 5 | 9 |
| I took out by hand, in `data/exclude.csv` ("woh" is Hindi, "lonly" is lonely or only) | 7 | 2 |

The start-of-a-word rule matters more than it looks. With "whic" on the list,
everyone who types "which" would see it corrected one letter early, flash, and
settle. Before that rule one typed word in 213 did this. Now it's one in
629,000 (`uv run bench/half_typed.py`), mostly "Warrenton" and "acne".

Each pair is built in lowercase, Titlecase and UPPERCASE, except:

- Typos of four letters or fewer are only built in lowercase. Short
  capitalised strings are names somewhere (Seh, Liev, Otu, Nwe) and short
  all-caps ones are acronyms or radio callsigns (EHR, FWE, WHTA). So "teh" is
  fixed and "Teh", a surname, is not, which also means a "Teh" at the start of
  a sentence stays wrong.
- A longer typo skips its Titlecase form if that is a name in SCOWL, the US
  census surnames or a first-name list. "Feild" and "Cotten" are surnames.
- A few single forms are skipped by hand, in `data/exclude.csv`.

That leaves 2,796 written forms.

## How wrong it gets

The risk with a font like this is not a missed typo. It's a correct word shown
as something else. So I ran English Wikipedia through the font and listed
every word it changes (`uv run bench/false_corrections.py`).

I read three shards, 169 million words, while writing the rules above. Almost
everything in the last section came from that reading. Then I ran a fourth
shard that nothing was tuned on:

| held-out shard, 51.8M words | |
|---|---|
| words the font changes | 26 |
| real typos in the article, fixed | 15 |
| wrong | 11 |

That is one wrong correction in 4.7 million words. I wanted zero and didn't get
it. The 11:

- 3 are words in other languages: "teh" as Indonesian for tea, twice, and
  "taht" in transliterated Arabic.
- 2 are a surname, Liveing.
- 2 are titles: an artwork called "untill" and an old French title with
  "Responce".
- 3 are old spellings inside quotations ("comand", "applyed", "haveing").
- 1 is a typo quoted on purpose, "beeing [sic]".

Nine of the 11 come from OpenOffice pairs and two from the generated ones.

On the shard before this one, with 661 pairs, it was 18 wrong in 58.3 million
words, and 11 of those were three-letter typos. Here it's two, both "teh".
The 17 three-letter pairs are still on the list. Dropping them would be a
decision about "teh", and I've left it open.

## How much it catches

`uv run bench/coverage.py` uses the half of the GitHub Typo Corpus that no
word was ranked on. Taking line pairs that differ in one word, where the fix
is an English word and the original isn't, gives 34,045 typos.

| | pairs | shown as the fix | shown as another word |
|---|---|---|---|
| OpenOffice's pairs and my three | 660 | 5.2% | 5 |
| the whole list | 1,000 | 18.2% | 37 |

The 340 generated pairs do most of the work, because they were picked by
count and OpenOffice's weren't.

Typos have a long tail, so 18% is closer to the limit than it looks. The best
possible list of the same size, picked by count from the other half of the
corpus with no filtering at all, reaches 36.6%. What's between the two is
mostly programming words I left out on purpose ("overriden", "boostrap"),
typos that are more than one slip ("programatically"), and typos that are
words ("ot", "th").

The 37 shown as another word are mostly the commit changing more than the
spelling: "seperated" fixed to "separate", "happend" to "happen", a capital
added. Two are real ambiguity: "decription" was decryption, and "directoy" was
directly.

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
| 120 forms from the list, punctuation, boundaries, URLs | pass | pass | pass |
| 60 typos from the list typed key by key | pass | pass | pass |
| caret positions and arrow keys | pass | pass | pass |
| backspace and insertion inside a word | pass | pass | pass |
| copy and paste gives the typed text | pass | pass | pass |

That's 205 checks per browser. What they found about how it feels:

- A correction appears on the last letter of the word, not on the space after
  it. Letters visibly swap places under the caret.
- Inflections are on the list when people get them wrong often enough.
  "recieve", "recieves" and "recieved" all are. Where one isn't, the
  correction disappears as you type the ending.
- The caret is fine. In same-length words it stops exactly where it does in
  Inter. In "tommorrow" the stop between the two typed m's is in the middle of
  the one m you see. In "tomorow" there's no stop between the two r's.
- Selection and backspace work on what you typed, not what you see. With "the"
  on screen, backspace removes the typed "h" and leaves "te". It's correct and
  it looks odd.

`node bench/typing.mjs` types 200 keys at the end of about 5,000 words and
times each from the key event to the second frame after it. The browsers are
headless, so read it as a comparison and not as absolute latency:

| median, 95th percentile | Inter | Self Spellcheck |
|---|---|---|
| Chrome | 20.4ms, 32.9ms | 21.1ms, 36.4ms |
| Firefox | 11.0ms, 12.0ms | 16.0ms, 17.0ms |
| WebKit | 25.0ms, 33.0ms | 26.0ms, 33.0ms |

Firefox is the one that pays, about five milliseconds a key.

## Size and speed

`uv run bench/speed.py`, on an Apple M4 with HarfBuzz 15.0.0, shaping 1,520
words of English, median of 15 runs. WOFF2 for both fonts comes from the same
compressor. The machine was busy with other work, and the timings move by
about 15% from one run to the next.

| | WOFF2 | whole text at once | one word at a time |
|---|---|---|---|
| Inter Regular | 140,944 bytes | 0.38 µs/word | 0.71 µs/word |
| the 661 pairs before the generated ones | 177,040 bytes | 1.70 µs/word | 2.04 µs/word |
| Self Spellcheck, 1,000 pairs | 186,732 bytes | 1.69 µs/word | 2.14 µs/word |

The list costs 46KB and takes about eleven seconds to build. Shaping is three
to four times slower than Inter, which is still about two microseconds a word,
and the typing numbers above are where that would show if it mattered. Going
from 661 pairs to 1,000 added 10KB and five seconds of build, and no shaping
time I can measure.

All the word rules are in one lookup and get tried in order, two rules a word.
I tried one lookup per first letter. It built faster, came out 20% larger and
shaped slower, so I put it back.

## Where it goes wrong

- Chrome drops the correction when `letter-spacing` is set. Firefox and WebKit
  keep it.
- Turning `calt` off turns the correction off, along with Inter's own
  contextual alternates. They share the switch.
- A word boundary the font can't see is no boundary. "teh" followed directly
  by italic "ran", by a Greek letter, or by a character from a fallback font is
  shaped on its own and wrongly corrected, in all three browsers. WebKit also
  splits at a coloured span.
- With an Inter stylistic set or character variant on (`ss02`, `cv11`), words
  containing a swapped letter aren't corrected.
- Some corrections are American: "reconize" shows "recognize", "rumers" shows
  "rumors".
- The underline is part of the glyph, so it's the text colour and can't be
  styled.
- Not tested: retail Safari, retail Firefox, Windows, Linux, phones, input
  methods, and editors other than a `textarea` and plain page text.

## Layout

```
data/    the list, the script that makes it, what it dropped, sources
vendor/  Inter 4.1 Regular, its license, where it came from
font/    rules, word boundaries, underlined glyphs, merge into Inter, build
test/    harfbuzz shaping tests, font file tests, browser checks
bench/   false corrections, coverage, half-typed words, speed, typing latency
demo/    the page
```

## Running it yourself

```sh
uv run font/build.py          # writes build/
uv run pytest                 # 7,327 tests, about 40 seconds
npm install
npx playwright-core install firefox webkit   # chrome is the one you have
node test/browsers.mjs

uv run data/fetch.py          # ~930MB into sources/
uv run data/make_list.py      # rewrites data/misspellings.csv
uv run bench/false_corrections.py
uv run bench/coverage.py
uv run bench/half_typed.py
uv run bench/speed.py
node bench/typing.mjs
```

## Licenses

The base is Inter 4.1 Regular by The Inter Project Authors, taken unmodified
from the official release. `vendor/inter-4.1/SOURCE.md` has the URL and
checksums. Inter is under the SIL Open Font License 1.1, and so is the font
this builds. The license declares no Reserved Font Name, but "Inter" is a
trademark of rsms, so the family is named Self Spellcheck. Inter's copyright
notice and license stay in the font.

Two thirds of the word list is derived from Apache OpenOffice, under the
Apache License 2.0. The rest is generated here and ranked with counts from
the GitHub Typo Corpus (Hagiwara and Mita, 2019); `data/SOURCES.md` has my
reading of its terms. `build/` gets `OFL.txt` and `APACHE-2.0.txt`, and both should go wherever the
font goes.
