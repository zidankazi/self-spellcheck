# uv run bench/machine_text.py [words...]
# the spelling machine on text it was not made from. needs sources/
# (uv run data/fetch.py) and build/ (uv run machine/make.py).
#
# typos: the same two sets bench/coverage.py measures the list on. the half
# of the github typo corpus no word was chosen from, counted once per
# repository that fixed it, and the unseen half of wikipedia's list of
# common misspellings. with numbers, also what machines of that many words
# would catch, from slips.py without building them.
#
# ordinary english: wiki-heldout3, as in bench/false_corrections.py. every
# word the font changes there, and every correct word that would flash a
# correction on the way to being typed, as in bench/half_typed.py. nothing
# in machine/ was tuned on that shard.

import csv
import hashlib
import re
import sys
from collections import Counter
from pathlib import Path

import uharfbuzz as hb

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "font"), str(ROOT / "data"), str(ROOT / "machine")]
from corpus import SOURCES, texts, word_counts
from lookups import LINE
from make_list import scowl
from rules import forms
from slips import corrections, fits
from typos import typos
from vocabulary import choose, dictionaries, read

english = scowl("-words", 80) | scowl("-contractions", 60)
words, known, names = read()
shown = corrections(words, known, names)
near = fits(words)


def held_out():
    return Counter({
        (typed, fixed): len(repos) for (typed, fixed), repos in typos("held-out").items()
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


def the_list():
    with open(ROOT / "data/misspellings.csv") as f:
        return dict(form for row in csv.DictReader(f) for form in forms(row["misspelling"], row["correction"], row["skip"].split()))


def why_missed(typed, fixed):
    typed, fixed = typed.lower(), fixed.lower()
    if len(fixed) < 5 or not fixed.isalpha():
        return "the word is shorter than five letters, or has an apostrophe"
    if fixed not in words:
        return "the word is not one of the font's"
    if fixed in near.get(typed, ()):
        return "one slip, left alone: fits two words, or is a word or a name"
    if len(typed) == len(fixed) and sum(a != b for a, b in zip(typed, fixed)) == 1:
        return "a wrong letter"
    if typed[1:] == fixed[1:] or typed[0] != fixed[0]:
        return "the first letter"
    if typed == fixed[:-1]:
        return "the last letter left out"
    if any(typed[:i] + typed[i + 1 :] == fixed for i in range(len(typed))):
        return "a stray letter"
    return "more than one slip"


def typo_report(github, ordinary):
    total = sum(github.values())
    listed = the_list()
    print(f"{total:,} typo fixes in the held-out repositories, {len(github):,} distinct")
    print(f"{len(ordinary):,} misspellings from wikipedia's list\n")
    print("                              github  another word  wikipedia's list")

    def row(label, table):
        caught = sum(count for (typed, fixed), count in github.items() if table.get(typed) == fixed)
        wrong = sum(count for (typed, fixed), count in github.items() if typed in table and table[typed] != fixed)
        ours = sum(table.get(typo) in rights for typo, rights in ordinary.items())
        print(f"{label:28}  {caught / total:6.1%}  {wrong:12}  {ours / len(ordinary):16.1%}")

    row(f"the machine, {len(words):,} words", shown)
    row(f"the list, {len(listed):,} forms", listed)
    row("both, the list first", shown | listed)
    if sys.argv[1:]:
        sources = dictionaries()
        for count in map(int, sys.argv[1:]):
            more, protected = choose(count, *sources)
            capital = {typed for typed, why in protected.items() if why.startswith(("is a name", "is short"))}
            row(f"a machine of {count:,} words", corrections(more, set(protected) - capital, capital))

    print("\nwhat the machine leaves alone in the github set, by cause:")
    causes, examples = Counter(), {}
    for (typed, fixed), count in github.most_common():
        if typed not in shown:
            cause = why_missed(typed, fixed)
            causes[cause] += count
            examples.setdefault(cause, []).append(f"{typed} -> {fixed}")
    for cause, count in causes.most_common():
        print(f"{count / total:6.1%}  {cause}: {', '.join(examples[cause][:6])}")

    print("\nshown as a different word than the commit chose:")
    for (typed, fixed), count in github.most_common():
        if typed in shown and shown[typed] != fixed:
            print(f"{count:5}  {typed} -> {fixed}, font shows {shown[typed]}")


def corrected(font, text, start, end):
    # shape the word with what surrounds it. the font decides, not this script.
    left = max(start - 12, 0)
    buffer = hb.Buffer()
    buffer.add_str(text[left : end + 12])
    buffer.guess_segment_properties()
    hb.shape(font, buffer, {})
    return any(
        font.glyph_to_string(info.codepoint).endswith(LINE)
        for info in buffer.glyph_infos
        if start - left <= info.cluster < end - left
    )


def english_report(shard):
    font = hb.Font(hb.Face((ROOT / "build/SpellingMachine-Regular.ttf").read_bytes()))
    total, changed, example = 0, Counter(), {}
    for text in texts(shard):
        for match in re.finditer(r"[A-Za-z]+", text):
            total += 1
            word = match.group()
            if word in shown and corrected(font, text, match.start(), match.end()):
                changed[word] += 1
                example.setdefault(word, text[max(match.start() - 45, 0) : match.end() + 35].replace("\n", " "))
    hits = sum(changed.values())
    print(f"\n{shard}: {total:,} words")
    print(f"changed: {hits} words, {len(changed)} distinct, 1 in {total // max(hits, 1):,}\n")
    for word, count in changed.most_common():
        print(f"{count:4}  {word} -> {shown[word]}  ...{example[word]}...")

    real = {w.lower() for kind in ("-words", "-upper", "-proper-names") for w in scowl(kind, 80)}
    counts = word_counts(shard)
    typed = sum(counts.values())
    flashes = []
    for word, count in counts.items():
        if word.isascii() and word.isalpha() and word.lower() in real:
            starts = [word[:n] for n in range(2, len(word)) if word[:n] in shown]
            if starts:
                flashes.append((count, word, starts[0]))
    hits = sum(count for count, _, _ in flashes)
    print(f"\n{len(flashes)} correct words flash, {hits:,} of {typed:,} words typed, 1 in {typed // max(hits, 1):,}\n")
    for count, word, start in sorted(flashes, reverse=True)[:60]:
        print(f"{count:6}  {word}  (after {start})")


typo_report(held_out(), wikipedia_list())
english_report("wiki-heldout3")
