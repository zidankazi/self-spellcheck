# uv run bench/false_corrections.py [shard]
# runs a shard of english wikipedia through the font and lists every word it
# changes, with the text around one of them. wikipedia is edited text, so
# most of these are words the font should have left alone. needs sources/
# (uv run data/fetch.py).
#
# wiki-dev, wiki-dev2, wiki-heldout and wiki-heldout2 are shards i read while
# making the rules in data/make_list.py and the rows in data/exclude.csv, and
# the list is filtered against what they spell. wiki-heldout3 is the one to
# quote: nothing was tuned on it.

import csv
import io
import logging
import re
import sys
from collections import Counter
from pathlib import Path

import uharfbuzz as hb

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "font"), str(ROOT / "data")]
from build import build_font
from corpus import texts
from rules import SUFFIX, read_words

logging.disable(logging.WARNING)  # fonttools is chatty about offsets
shard = sys.argv[1] if len(sys.argv) > 1 else "wiki-heldout3"

words = read_words(ROOT / "data/misspellings.csv")
shown = dict(words)
with open(ROOT / "data/misspellings.csv") as f:
    source = {row["misspelling"]: row["source"] for row in csv.DictReader(f)}
stream = io.BytesIO()
build_font(words)[0].save(stream)
font = hb.Font(hb.Face(stream.getvalue()))


def corrected(text, start, end):
    # shape the word with what surrounds it. the font decides, not this script.
    left = max(start - 12, 0)
    buffer = hb.Buffer()
    buffer.add_str(text[left : end + 12])
    buffer.guess_segment_properties()
    hb.shape(font, buffer, {})
    return any(
        font.glyph_to_string(info.codepoint).endswith(SUFFIX)
        for info in buffer.glyph_infos
        if start - left <= info.cluster < end - left
    )


total, changed, example = 0, Counter(), {}
for text in texts(shard):
    for match in re.finditer(r"[A-Za-z]+", text):
        total += 1
        word = match.group()
        if word in shown and corrected(text, match.start(), match.end()):
            changed[word] += 1
            example.setdefault(word, text[max(match.start() - 45, 0) : match.end() + 35].replace("\n", " "))

hits = sum(changed.values())
print(f"{shard}: {total:,} words")
print(f"changed: {hits} words, {len(changed)} distinct, 1 in {total // max(hits, 1):,}\n")
for word, count in changed.most_common():
    print(f"{count:4}  {word} -> {shown[word]}  ({source[word.lower()]})  ...{example[word]}...")
