# uv run bench/consistency.py [list.csv]
# if one simple slip of a common word is corrected, are the others? for the
# most common words of five letters or more on wikipedia: the share of their
# simple slips (a letter dropped, two swapped, one typed twice) that the list
# has. slips that are words themselves don't count. needs sources/.

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "data"))
from corpus import word_counts
from make_list import scowl, simple_slips

with open(ROOT / (sys.argv[1] if len(sys.argv) > 1 else "data/misspellings.csv")) as f:
    listed = {row["misspelling"]: row["correction"] for row in csv.DictReader(f)}
words = {w for w in scowl("-words", 80) if w.islower()}
counts = word_counts("wiki-dev")
common = sorted((w for w in scowl("-words", 70) if w.islower() and w.isalpha() and len(w) >= 5), key=lambda w: (-counts[w], w))

for top in (100, 200, 500, 1000):
    slips = [(slip, word) for word in common[:top] for slip in set(simple_slips(word)) if slip not in words]
    fixed = sum(listed.get(slip) == word for slip, word in slips)
    print(f"the {top:,} most common words: {fixed:,} of {len(slips):,} simple slips corrected, {fixed / len(slips):.0%}")
