# uv run bench/coverage.py [list.csv]
# how many real typos the list catches, at 1,000 pairs, 2,000 and so on.
# needs sources/ (uv run data/fetch.py).
#
# two test sets. the first is the half of the github typo corpus that no
# word was chosen from (data/typos.py splits it by repository). a typo is
# counted once for every repository that fixed it, and only if the fix is an
# english word and the original is not. it is developers writing docs and
# comments, so it leans technical.
#
# the second is wikipedia's list of common misspellings, which is ordinary
# writing and has no counts: every entry weighs the same. i looked at one
# half of it while deciding how to rank, so the other half is used here.

import csv
import hashlib
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "font"), str(ROOT / "data")]
from corpus import SOURCES
from make_list import scowl
from rules import forms
from typos import typos

english = scowl("-words", 80) | scowl("-contractions", 60)


def real(found):
    return Counter({
        (typed, fixed): len(repos) for (typed, fixed), repos in found.items()
        if typed.lower() != fixed.lower() and fixed.lower() in english and typed.lower() not in english
    })


def wikipedia_list():
    # {misspelling: its corrections}, single lowercase words from the unseen half
    entries = {}
    for line in open(SOURCES / "wikipedia-misspellings.txt"):
        typo, arrow, rights = line.strip().partition("->")
        if arrow and typo.isalpha() and typo.islower() and hashlib.sha1(typo.encode()).digest()[0] % 2:
            entries[typo] = [right.strip() for right in rights.split(",")]
    return entries


held_out, chosen = real(typos("held-out")), real(typos("chosen"))
ordinary = wikipedia_list()
total = sum(held_out.values())
print(f"{total:,} typo fixes in the held-out repositories, {len(held_out):,} distinct")
print(f"{len(ordinary):,} misspellings from wikipedia's list\n")

with open(ROOT / (sys.argv[1] if len(sys.argv) > 1 else "data/misspellings.csv")) as f:
    rows = list(csv.DictReader(f))
print("pairs   forms   github  best possible  another word  wikipedia's list")
for size in [*range(1000, len(rows), 1000), len(rows)]:
    shown = dict(form for row in rows[:size] for form in forms(row["misspelling"], row["correction"], row["skip"].split()))
    caught = sum(count for (typed, fixed), count in held_out.items() if shown.get(typed) == fixed)
    wrong = sum(count for (typed, fixed), count in held_out.items() if typed in shown and shown[typed] != fixed)
    # what any list with this many forms could reach, picked by count from the other half
    best = sum(held_out[pair] for pair, _ in chosen.most_common(len(shown)))
    listed = sum(shown.get(typo) in rights for typo, rights in ordinary.items())
    print(f"{size:5,}  {len(shown):6,}  {caught / total:6.1%}  {best / total:13.1%}  {wrong:12}  {listed / len(ordinary):16.1%}")

print("\nmost common typos the font leaves alone:")
missed = Counter({pair: count for pair, count in held_out.items() if pair[0] not in shown})
for (typed, fixed), count in missed.most_common(40):
    print(f"{count:5}  {typed} -> {fixed}")

print("\nshown as a different word than the commit chose:")
for (typed, fixed), count in held_out.most_common():
    if typed in shown and shown[typed] != fixed:
        print(f"{count:5}  {typed} -> {fixed}, font shows {shown[typed]}")
