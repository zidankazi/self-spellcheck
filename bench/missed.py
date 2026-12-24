# uv run bench/missed.py [held-out]
# what the list misses and why, on the half of the github typo corpus words
# were chosen from (or the other half). every one-word typo fix is counted
# once per repository, including the ones no list could fix.
# needs sources/ (uv run data/fetch.py).

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "font"), str(ROOT / "data")]
from make_list import scowl, slips
from rules import forms
from typos import typos

english = scowl("-words", 80) | scowl("-contractions", 60)
with open(ROOT / "data/misspellings.csv") as f:
    rows = list(csv.DictReader(f))
shown = dict(form for row in rows for form in forms(row["misspelling"], row["correction"], row["skip"].split()))
listed = {row["misspelling"] for row in rows}
with open(ROOT / "data/dropped.csv") as f:
    dropped = {row["misspelling"]: row["why"] for row in csv.DictReader(f)}

found = typos("held-out" if "held-out" in sys.argv else "chosen")
fixes = defaultdict(Counter)
for (typed, fixed), repos in found.items():
    fixes[typed.lower()][fixed.lower()] += len(repos)


def cause(typed, fixed):
    typo, right = typed.lower(), fixed.lower()
    if shown.get(typed) == fixed:
        return "caught"
    if typed in shown:
        return "on the list, and the commit chose another word"
    if right not in english:
        return "the fix is not a dictionary word: names, identifiers"
    if typo in english:
        return "the typo is a word itself: form for from, it's for its"
    if typo in listed:
        return "a capitalised form the list skips"
    if not (typed.islower() or typed.istitle() or typed.isupper()):
        return "mixed case"
    if len(typo) <= 3:
        return "three letters or fewer"
    if typo in dropped:
        kinds = {"is the start": "the start of a word", "is a word": "a word in another language", "could also be": "could be another word", "wikipedia has": "wikipedia spells it"}
        return "dropped: " + next((kind for start, kind in kinds.items() if dropped[typo].startswith(start)), "by hand")
    ranked = fixes[typo].most_common(2)
    if len(ranked) > 1 and ranked[1][1] * 5 >= ranked[0][1]:
        return "fixed to different words by different people"
    if right in slips(typo):
        return "one slip of a dictionary word, below the cut"
    if slips(typo).keys() & slips(right).keys():
        return "two slips of a dictionary word, below the cut"
    return "three slips or more, or another word altogether"


groups, examples = Counter(), defaultdict(Counter)
for (typed, fixed), repos in found.items():
    if typed.lower() != fixed.lower():
        groups[cause(typed, fixed)] += len(repos)
        examples[cause(typed, fixed)][f"{typed} {fixed}"] += len(repos)
total = sum(groups.values())
print(f"{total:,} one-word typo fixes\n")
for name, count in groups.most_common():
    print(f"{count / total:6.1%}  {name}")
    print("        " + ", ".join(pair for pair, _ in examples[name].most_common(8)))
