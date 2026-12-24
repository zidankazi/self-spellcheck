# uv run bench/coverage.py
# how many real typos the list catches, on typos it was not chosen from.
# needs sources/ (uv run data/fetch.py).
#
# the test set is the github typo corpus: lines from "fix typo" commits,
# before and after. a typo here is a line pair that differs in exactly one
# word, where the fix is an english word and the original is not. it is
# developers writing docs and comments, so it leans technical.

import re
import sys
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "font"), str(ROOT / "data")]
from make_list import scowl
from rules import read_words

WORD = re.compile(r"[\w\u0300-\u036f'\u2019\u2010\u2011-]+")
english = {w for w in scowl("-words", 80)}
shown = dict(read_words(ROOT / "data/misspellings.csv"))

typos = Counter()
for batch in pq.ParquetFile(ROOT / "sources/github-typos.parquet").iter_batches(batch_size=5000):
    for before, after in zip(batch.column("text").to_pylist(), batch.column("correction").to_pylist()):
        a, b = WORD.findall(before), WORD.findall(after)
        changed = [(x, y) for x, y in zip(a, b) if x != y]
        if len(a) != len(b) or len(changed) != 1:
            continue
        typed, fixed = changed[0]
        plain = typed.isascii() and typed.isalpha() and fixed.isascii() and fixed.isalpha()
        if plain and typed.lower() != fixed.lower() and fixed.lower() in english and typed.lower() not in english:
            typos[typed, fixed] += 1

total = sum(typos.values())
caught = sum(count for (typed, fixed), count in typos.items() if shown.get(typed) == fixed)
wrong = sum(count for (typed, fixed), count in typos.items() if typed in shown and shown[typed] != fixed)
print(f"{total:,} typos, {len(typos):,} distinct")
print(f"shown as the fix        {caught:,}  ({caught / total:.1%})")
print(f"shown as something else {wrong:,}")
best = sum(count for _, count in typos.most_common(1000))
print(f"the 1,000 most common typos here would be {best:,}  ({best / total:.1%})")
print("\nmost common typos the font leaves alone:")
missed = Counter({pair: count for pair, count in typos.items() if pair[0] not in shown})
for (typed, fixed), count in missed.most_common(40):
    print(f"{count:5}  {typed} -> {fixed}")
print("\nshown as something else:")
for (typed, fixed), count in typos.most_common():
    if typed in shown and shown[typed] != fixed:
        print(f"{count:5}  {typed} -> {fixed}, font shows {shown[typed]}")
