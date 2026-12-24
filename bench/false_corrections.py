# uv run bench/false_corrections.py [wiki-dev|wiki-heldout]
# runs every distinct word of a wikipedia shard through the font and lists the
# ones it changes. wikipedia is edited text, so nearly all of them are words
# the font should have left alone. needs sources/ (uv run data/fetch.py).
#
# wiki-dev and wiki-dev2 are the shards i read while making the rules in
# data/make_list.py and the rows in data/exclude.csv. wiki-heldout is the one
# to quote: nothing was tuned on it.

import io
import logging
import sys
from pathlib import Path

import uharfbuzz as hb

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "font"), str(ROOT / "data")]
from build import build_font
from corpus import word_counts
from rules import SUFFIX, read_words

logging.disable(logging.WARNING)  # fonttools is chatty about offsets
shard = sys.argv[1] if len(sys.argv) > 1 else "wiki-heldout"
counts = word_counts(shard)

stream = io.BytesIO()
ttfont = build_font(read_words(ROOT / "data/misspellings.csv"))[0]
ttfont.save(stream)
font = hb.Font(hb.Face(stream.getvalue()))
char = {glyph: chr(codepoint) for codepoint, glyph in ttfont.getBestCmap().items()}


def shown(word):
    buffer = hb.Buffer()
    buffer.add_str(word)
    buffer.guess_segment_properties()
    hb.shape(font, buffer, {})
    names = [font.glyph_to_string(info.codepoint) for info in buffer.glyph_infos]
    if any(name.endswith(SUFFIX) for name in names):
        return "".join(char[name.removesuffix(SUFFIX)] for name in names)


changed = [(count, word, shown(word)) for word, count in counts.items() if word.isascii()]
changed = sorted((c for c in changed if c[2]), reverse=True)
total = sum(counts.values())
hits = sum(count for count, _, _ in changed)
print(f"{shard}: {total:,} words, {len(counts):,} distinct")
print(f"changed: {len(changed)} distinct words, {hits:,} occurrences, 1 in {total // max(hits, 1):,}\n")
for count, word, becomes in changed:
    print(f"{count:6}  {word} -> {becomes}")
