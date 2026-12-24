# uv run bench/coverage.py
# how many real typos the list catches. needs sources/ (uv run data/fetch.py).
#
# the test set is the half of the github typo corpus that no word was chosen
# from (data/typos.py splits it by repository). a typo is counted once for
# every repository that fixed it, and only if the fix is an english word and
# the original is not. it is developers writing docs and comments, so it
# leans technical.

import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "font"), str(ROOT / "data")]
from make_list import scowl
from rules import forms
from typos import typos

english = scowl("-words", 80)


def real(found):
    return Counter({
        (typed, fixed): len(repos) for (typed, fixed), repos in found.items()
        if typed.lower() != fixed.lower() and fixed.lower() in english and typed.lower() not in english
    })


held_out, chosen = real(typos("held-out")), real(typos("chosen"))
total = sum(held_out.values())
print(f"{total:,} typo fixes in the held-out repositories, {len(held_out):,} distinct\n")

with open(ROOT / "data/misspellings.csv") as f:
    rows = list(csv.DictReader(f))
for label, keep in (("openoffice pairs only", lambda row: row["source"] != "github"), ("the whole list", lambda row: True)):
    shown = dict(form for row in rows if keep(row) for form in forms(row["misspelling"], row["correction"], row["skip"].split()))
    caught = sum(count for (typed, fixed), count in held_out.items() if shown.get(typed) == fixed)
    wrong = sum(count for (typed, fixed), count in held_out.items() if typed in shown and shown[typed] != fixed)
    print(f"{label:22} {len(shown):5,} forms  shown as the fix {caught:6,} ({caught / total:.1%})  as something else {wrong}")

# what any list of this size could reach
for label, ranking in (("picked from the other half", chosen), ("picked from this half", held_out)):
    best = sum(held_out[pair] for pair, _ in ranking.most_common(len(shown)))
    print(f"the {len(shown):,} most common forms, {label}: {best / total:.1%}")

print("\nmost common typos the font leaves alone:")
missed = Counter({pair: count for pair, count in held_out.items() if pair[0] not in shown})
for (typed, fixed), count in missed.most_common(30):
    print(f"{count:5}  {typed} -> {fixed}")

print("\nshown as a different word than the commit chose:")
for (typed, fixed), count in held_out.most_common():
    if typed in shown and shown[typed] != fixed:
        print(f"{count:5}  {typed} -> {fixed}, font shows {shown[typed]}")
