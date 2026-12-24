# self-spellcheck

Self Spellcheck is a font that fixes your typos. Type "teh" and you see "the",
with a thin line under it so you know the font stepped in. The text itself is
still "teh". Copy it and that's what you get.

There's no JavaScript doing this and no model. It's a list of 5,000 misspellings
turned into substitution rules inside the font file, and the browser's own text
shaping does the rest. The font is based on [Inter](https://rsms.me/inter/).

```
typed   I think teh report is definately seperate. We will recieve it tommorow, not in Tehran.
shown   I think the report is definitely separate. We will receive it tomorrow, not in Tehran.
```

![the demo page in Chrome](demo/screenshot.png)

To try it:

```sh
uv run demo/serve.py
```

That builds the font if it isn't built, and prints the address to open. If
port 8000 is busy it says so, and `uv run demo/serve.py 8001` picks another.

## There is no rule for "replace this word"

OpenType substitution (GSUB) can turn one glyph into one, one into many, or many
into one. It can't turn many into many, so `sub t e h by t h e` isn't a thing.

What it can do is match a sequence and then run a small substitution at each
position. So every word is one rule that matches the whole misspelling, and
calls `e -> h` on the second letter and `h -> e` on the third.

That works when the misspelling and the correction are the same length, and it
keeps one glyph per typed character, which is what the caret wants. 1,894 of the
5,000 pairs are like that.

When the lengths differ I line the two words up by edit distance and only
change the glyph count where they differ. "tommorrow" has an extra m, so `m m`
becomes one `m` (a ligature) and the other seven letters stay one to one.
"tomorow" is missing an r, so its `r` becomes `r r` (a multiple substitution).
The other option was to collapse the whole word into one placeholder glyph and
expand that into the correction. It handles any pair, but then the browser only
knows the word as one lump, and the caret inside it lands wherever an even
split of the width puts it. I didn't want that for a letter swap.

## A long list

Up to 1,000 pairs, every word was two rules: one to correct it, and one in
front of it saying "unless more word follows", so that "teh" is left alone in
"tehran". And every letter of a corrected word was swapped for its underlined
copy, one instruction per letter. At 5,000 pairs that font took two and a half
minutes to build and shaped text nine times slower than Inter.

Both are the same thing said thousands of times, so now each is said once.

- Before the word rules run, the last letter of every word in the text is
  swapped for an end-of-word copy of itself. A rule for "teh" ends in that
  copy of "h", and can't match inside "tehran". Whatever no rule used is put
  back afterwards. These glyphs are never drawn.
- A rule only changes the letters that differ, and underlines the first one.
  One more rule says a letter after an underlined letter gets underlined. A
  lookup runs left to right and sees what it has already done, so the line
  runs to the end of the word by itself.

The rules are also split into one subtable per stretch of the alphabet, which
keeps each under the 64KB that an offset inside it can reach.

| 5,000 pairs | build | WOFF2 | whole text at once | one word at a time |
|---|---|---|---|---|
| two rules a word, every letter swapped | 113s | 330,972 bytes | 3.65 µs/word | 5.65 µs/word |
| end-of-word glyphs, the underline spreads | 5s | 218,632 bytes | 1.28 µs/word | 1.73 µs/word |

The first row is the same list before the last 18 pairs changed.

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

`uv run data/make_list.py` writes it, and the order it goes in is the order of
how much I trust each part. Licenses decide where pairs can come from, and
`data/SOURCES.md` has the details.

| | pairs |
|---|---|
| Apache OpenOffice's autocorrect list, and three of mine | 660 |
| contractions with the apostrophe left out ("doesnt") | 18 |
| typos fixed on GitHub | 2,868 |
| the same slip in a word's other endings ("occurence", so "occurences") | 201 |
| simple slips of the 100 most common words | 1,251 |
| put in by hand, in `data/include.csv` ("dont", "arent") | 2 |

OpenOffice's list is Apache 2.0. It's what a word processor has been quietly
fixing for twenty years, and it has no frequencies in it.

Everything else is generated. The lists that are chosen by how often people
make each mistake are Wikipedia's and the ones built on it, which are
share-alike, and the GitHub Typo Corpus, which is "fix typo" commits from
permissively licensed repositories but has no license of its own. So the
script writes the candidates itself: every string one or two slips away from
a dictionary word, where a slip is two letters swapped, one dropped, one
doubled, or one replaced by a neighbour on the keyboard. The corpus is only
used to count how many repositories fixed each one. It is split in half by
repository first, and the other half is left to measure on.

The corpus is code projects, where people write "parameter" far more than
"receive". So a count is multiplied by how common the word is on Wikipedia
next to how common it is in the corpus, to the power of a quarter. On a part
of the corpus set aside for trying things, that cost 1.3 points of the GitHub
typos caught at 5,000 pairs and gained 2.4 points on Wikipedia's list of
ordinary misspellings.

**Simple slips.** "goverment" was on the list and "governent" wasn't, because
nobody on GitHub writes about government, and that feels arbitrary when you
type it. So for the 100 most common words of five letters or more on
Wikipedia, every simple slip goes in: each letter dropped, each letter
doubled, each pair of neighbours swapped. They go in after the typos fixed in
three repositories or more and before the ones fixed in one or two.
`uv run bench/consistency.py` counts how many such slips are corrected:

| most common words | 1,000-pair list | this list |
|---|---|---|
| 100 | 3% | 84% |
| 200 | 2% | 43% |
| 500 | 2% | 19% |

It stops at 100 words because 5,000 pairs is all there is. On the part of the
corpus set aside for trying things, the list with these in it caught 35.3% of
GitHub typos and the list without them 37.5%.

**What gets dropped.** 1,871 candidates, each in `data/dropped.csv` with the
reason:

| dropped because the typo | OpenOffice, contractions | generated |
|---|---|---|
| is an English word, in SCOWL up to size 80 ("themself", "cant", "form" for "from") | 18 | 901 |
| is the start of a word ("whic", "defaul", "tilte" on the way to "tilted") | 10 | 309 |
| could as easily be another word ("wierd": weird or wired) | 6 | 269 |
| is a word in Spanish, French, German, Italian, Portuguese or Dutch ("anual") | 13 | 179 |
| is its word with the first letter missing ("eople") | | 86 |
| is spelled that way on Wikipedia too often to be a typo ("imposible") | | 40 |
| I took out by hand, in `data/exclude.csv` ("woh" is Hindi, "tham" Vietnamese) | 7 | 33 |

Three of these are new with the long list.

The first-letter rule is there because edited text writes "[p]eople" and
"(s)he", and a font that knows "eople" turns the first into "[p]people".

The Wikipedia rule uses the 215 million words of Wikipedia I've already read
with the font. A real typo of a word Wikipedia uses 300,000 times might get
past its editors ten times. A spelling it has more than once for every 30,000
times it has the word is a word from somewhere.

The start-of-a-word rule matters more than it looks. With "whic" on the list,
everyone who types "which" would see it corrected one letter early, flash, and
settle. For generated typos it now looks at rarer words too. One typed word in
408,000 still does this (`uv run bench/half_typed.py`), mostly "Warrenton" and
"adnate".

One filter gives way to evidence. "compatability" could be computability by
the rule above, and 71 repositories fixed it to compatibility and none to
anything else. A typo fixed in ten repositories or more, nine in ten of them
to the same word, is kept whatever else it could be, and its correction can
come from the larger dictionary. I picked ten on the part of the corpus for
trying things: of the typos that passed there with half the data, the other
part fixed them the same way 145 times and another way twice. It adds 17
pairs, "succesfull", "throught" and "extention" among them.

**Capitals.** Each pair can be built in lowercase, Capitalised and ALL CAPS.
With thousands of pairs most capitalised typos turn out to be somebody's
surname. The first 5,000-pair list changed 600 capitalised words in 215
million words of Wikipedia: Schama, Borken, Publix. So:

- Typos of four letters or fewer are only built in lowercase. Short
  capitalised strings are names somewhere (Seh, Liev, Otu, Nwe) and short
  all-caps ones are acronyms or radio callsigns (EHR, FWE, WHTA). So "teh" is
  fixed and "Teh", a surname, is not, which also means a "Teh" at the start of
  a sentence stays wrong.
- A capitalised form is skipped if it is a name in SCOWL, the US census
  surnames or a first-name list, or if Wikipedia spells it that way even once
  in those 215 million words.
- A generated pair also needs a reason to believe anyone types it with a
  capital: someone in the corpus did, or the typo was fixed in three
  repositories. The simple slips have neither, so "Governent" at the start of
  a sentence stays as typed.

That leaves 10,022 written forms: all 5,000 in lowercase, 2,536 Capitalised
and 2,486 in ALL CAPS.

## How wrong it gets

The risk with a font like this is not a missed typo. It's a correct word shown
as something else. So I ran English Wikipedia through the font and listed
every word it changes (`uv run bench/false_corrections.py`).

I read four shards, 215 million words, while writing the rules above, and the
list is filtered against what they spell. Then I ran a fifth that nothing was
tuned on, with this list and with the 1,000-pair one:

| fresh shard, 54.5M words | 1,000 pairs | 5,000 pairs |
|---|---|---|
| words the font changes | 44 | 115 |
| real typos in the article, fixed | 16 | 67 |
| wrong | 28 | 48 |
| wrong per million words | 0.51 | 0.88 |

I wanted zero and didn't get it, and the long list is worse per word of text.
It is better per correction: at 1,000 pairs most of what the font changed
here was wrong, and now most of it is right. The 48:

- 20 come from OpenOffice's pairs, which were on the list before: "teh" as
  Malay for tea six times, old spellings in quotations ("wief" three times,
  "haveing", "giveing", "freind"), names (Feilds, Hting, Geting), Dutch and
  Turkish.
- 4 are "dont" in French. I put "dont" on the list by hand knowing this. The
  other two times it was English with the apostrophe missing.
- 9 are capitalised forms of generated pairs: a bus company called Allways,
  a man called Devide, "Bez Brige" in Serbian, CUSTER'S CANYON shown as
  CLUSTER'S, a track called "Vecctor".
- 15 are generated pairs in lowercase: Dutch ("staet", twice), an epitaph's
  "wth" for with (twice), a real word no dictionary here has ("keywork"), old
  spellings ("limitted", "thair"), slang ("stylee", "aroound"), a typo quoted
  with [sic], a web address ("mising.org"), and typos that were for another
  word than the one shown ("formet" was formed, "coverting" was covering,
  "effection" was effect, twice).

Four capitalised forms were right (Visted, Registerd, Simarly, Strenght), so
on this shard capitals for generated pairs did more harm than good. I haven't
changed that rule since seeing it, because this shard is the one I'm not
supposed to tune on.

I did change two things after a first look at this shard. The start-of-a-word
rule was tightened, because flashes had gone from one word in 629,000 to one
in 53,000. And the rule that lets evidence override a rival came after. So the
numbers here are from the third run on this shard, not the first. The first
run had 117 changed and the same 48 wrong.

Three-letter typos are still on the list, all from OpenOffice. "teh" alone is
6 of the 48.

## How much it catches

`uv run bench/coverage.py` has two tests. The first is the half of the GitHub
Typo Corpus that no word was ranked on: line pairs that differ in one word,
where the fix is a dictionary word and the original isn't, 34,196 typos. The
second is the misspellings Wikipedia's editors keep a list of, which is
ordinary writing and has no counts. I looked at half of that list while
deciding how to rank, so the other half, 2,131 entries, is used here.

The file is in the order pairs were chosen, so its first 2,000 rows are the
list as it would be at 2,000.

| pairs | written forms | GitHub typos shown as the fix | best possible | shown as another word | Wikipedia's list |
|---|---|---|---|---|---|
| the 1,000-pair list before this one | 2,796 | 18.1% | 36.8% | 37 | 10.1% |
| 1,000 | 2,760 | 19.1% | 36.7% | 40 | 10.5% |
| 2,000 | 5,600 | 29.2% | 44.1% | 59 | 15.0% |
| 3,000 | 7,856 | 33.7% | 47.1% | 75 | 16.8% |
| 4,000 | 8,868 | 34.0% | 48.0% | 79 | 17.0% |
| 5,000 | 10,022 | 36.6% | 49.2% | 86 | 18.4% |

"Best possible" is a list with as many written forms, picked by count from
the other half of the corpus with no filter at all. The flat stretch from
3,000 to 4,000 is the simple slips of common words, which GitHub doesn't
have much use for.

Like the false corrections, these are from a second look: the override for
agreed typos came after the first, which read 35.8% and 18.3% at 5,000.

`uv run bench/missed.py` sorts every one-word typo fix in the corpus by why
the font does or doesn't catch it. On the half the words were chosen from:

| | |
|---|---|
| the typo is a word itself: "form" for "from", "it's" for "its" | 31.9% |
| caught | 25.5% |
| one slip of a dictionary word, further down the ranking than 5,000 | 17.5% |
| the fix is not a dictionary word: names, identifiers | 12.9% |
| two slips of a dictionary word, further down | 3.3% |
| dropped by a filter | 4.4% |
| three letters or fewer | 1.8% |
| three slips or more, or another word altogether ("seeked" to "sought") | 1.1% |
| fixed to different words by different people | 0.9% |
| the rest: mixed case, a capitalised form the list skips | 0.7% |

A list can't do anything about the first, the fourth or the last three,
which is 47% of all fixes. A typo that is a word needs the sentence to tell,
and a font sees one word. The 20% that are slips of dictionary words further
down are what a longer list would reach: they are nearly all fixed in a
single repository.

The most common typos it still leaves alone, on the held-out half:
"programatically" (Wikipedia has it twice, and hardly ever has the word),
"usefull" (the start of "usefully"), "reponse" and "ressources" (French),
"ot" and "th" (too short), "successfull" (the start of "successfully"),
"trys" (two slips and four letters), "defaut" (French), "agains" (the start
of "against").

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

That's 198 checks per browser. What they found about how it feels:

- A correction appears on the last letter of the word, not on the space after
  it. Letters visibly swap places under the caret.
- Inflections are on the list when people get them wrong often enough, or
  when the same slip is on the list with another ending. "recieve",
  "recieves" and "recieved" all are. Where one isn't, the correction
  disappears as you type the ending.
- "doesnt" shows "doesn't". The apostrophe isn't in the text, so the caret
  never stops beside it.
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
| Chrome | 17.1ms, 32.5ms | 16.9ms, 31.6ms |
| Firefox | 8.0ms, 17.0ms | 12.0ms, 16.0ms |
| WebKit | 25.0ms, 32.0ms | 25.0ms, 33.0ms |

Firefox is the one that pays, about four milliseconds a key.

Playwright's WebKit is not Safari, so I also opened a page of typos in Safari
in the iOS Simulator (iPhone 17, iOS 26.2), which shapes text with Apple's own
engine. Everything was corrected and underlined as in the others. That was
looking at one screenshot, not the checks above.

## Size and speed

`uv run bench/speed.py`, on an Apple M4 with HarfBuzz 15.0.0, shaping 1,520
words of English, median of 15 runs. WOFF2 for both fonts comes from the same
compressor. The machine was busy with other work, and the timings move by
about 15% from one run to the next.

| | WOFF2 | whole text at once | one word at a time |
|---|---|---|---|
| Inter Regular | 140,944 bytes | 0.39 µs/word | 0.72 µs/word |
| the 1,000-pair list and its layout | 186,732 bytes | 1.69 µs/word | 2.14 µs/word |
| Self Spellcheck, 5,000 pairs | 218,632 bytes | 1.28 µs/word | 1.73 µs/word |

The list costs 78KB and takes five seconds to build. Shaping is two and a
half to three times slower than Inter, which is still under two microseconds
a word, and the typing numbers above are where that would show if it
mattered. It is faster than the 1,000-pair font was, because of the layout in
"A long list".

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
- A typo with a capital is often left alone when the same typo in lowercase
  is fixed. "The list" says why.
- Some corrections are American: "reconize" shows "recognize", "rumers" shows
  "rumors".
- The underline is part of the glyph, so it's the text colour and can't be
  styled.
- Not tested: retail Safari and Firefox on a Mac, Windows, Linux, a real
  phone, input methods, and editors other than a `textarea` and plain page
  text.

## Layout

```
data/    the list, the script that makes it, what it dropped and kept by hand, sources
vendor/  Inter 4.1 Regular, its license, where it came from
font/    rules, word boundaries, added glyphs, merge into Inter, build
test/    harfbuzz shaping tests, font file tests, browser checks, checks of the exported demo
bench/   false corrections, coverage, misses by cause, consistency, half-typed words,
         speed, typing latency
demo/    the page, its share image, the scripts that serve and export it
```

## Putting the demo somewhere

```sh
uv run demo/export.py https://example.com/self-spellcheck/
```

writes `site/`: the page, the two fonts, the share image, and the license and
notice files that have to go wherever the fonts go. Seven files, 421KB, of
which the fonts are 360KB. Every path in the page is relative, so the folder
works at the root of a domain or under a path, on anything that serves files.
The page asks for nothing outside the folder.

The address is only for the share image, which link previews want as a full
URL. Without one it is left relative, which some previews won't follow.

`node test/site.mjs` opens the folder under `/self-spellcheck/` and at the
root in Chrome, Firefox and WebKit, and at the screen sizes of an iPhone 15, a
Pixel 7 and a 320-pixel phone. Those three are emulated in a desktop browser:
the size, pixel ratio, touch and user agent, and no phone keyboard. I also
opened it in Safari in the iOS Simulator (iPhone 17, iOS 26.2) and looked.

On a phone the field asks the keyboard not to autocorrect, capitalise or
spellcheck, so that the typos reach the font. Whether a given keyboard
listens is up to the keyboard, and I haven't typed on a real phone, iOS or
Android.

The page has no link to this repository, because it is private. There is a
comment in `demo/index.html` where the link goes.

## Running it yourself

```sh
uv run font/build.py          # writes build/
uv run pytest -n 4            # 24,274 tests, about 30 seconds
npm install
npx playwright-core install firefox webkit   # chrome is the one you have
uv run demo/export.py         # writes site/, which the browser checks open
node test/browsers.mjs        # the three browsers side by side, about two minutes
node test/site.mjs
node demo/share.mjs           # redraws demo/share.png

uv run data/fetch.py          # ~1.1GB into sources/
uv run data/make_list.py      # rewrites data/misspellings.csv, about a minute
uv run bench/false_corrections.py
uv run bench/coverage.py
uv run bench/missed.py
uv run bench/consistency.py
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

657 pairs of the word list are derived from Apache OpenOffice, under the
Apache License 2.0. The rest is generated here and ranked with counts from
the GitHub Typo Corpus (Hagiwara and Mita, 2019); `data/SOURCES.md` has my
reading of its terms. `build/` gets `OFL.txt`, `APACHE-2.0.txt` and `NOTICE.txt`, and all three
should go wherever the font goes.
