# uv run bench/half_typed.py
# correct words that briefly show a correction while being typed, because
# their first letters are a typo on the list (as "teh" is in "tehran").
# counted on the held-out wikipedia shard. needs sources/ (uv run data/fetch.py).

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "font"), str(ROOT / "data")]
from corpus import word_counts
from make_list import scowl
from rules import read_words

typed = {wrong for wrong, _ in read_words(ROOT / "data/misspellings.csv")}
known = {w.lower() for kind in ("-words", "-upper", "-proper-names") for w in scowl(kind, 80)}
counts = word_counts("wiki-heldout3")
total = sum(counts.values())

flashes = []
for word, count in counts.items():
    if word.isascii() and word.isalpha() and word.lower() in known:
        starts = [word[:n] for n in range(2, len(word)) if word[:n] in typed]
        if starts:
            flashes.append((count, word, starts[0]))

hits = sum(count for count, _, _ in flashes)
print(f"{len(flashes)} words flash, {hits:,} of {total:,} words typed, 1 in {total // max(hits, 1):,}\n")
for count, word, start in sorted(flashes, reverse=True):
    print(f"{count:6}  {word}  (after {start})")
