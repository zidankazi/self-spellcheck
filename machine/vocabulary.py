# uv run machine/vocabulary.py [count]
# writes machine/words.txt, the words the font knows, and machine/protected.csv,
# the slips of those words that have to stay as typed. needs sources/
# (uv run data/fetch.py).
#
# the words are the ones people write most, of five letters or more, that
# are in scowl up to size 60. "most" is counted in three kinds of text and
# each kind weighs the same: wikipedia, what developers write in docs and
# comments (the half of the github typo corpus that words may be chosen
# from), and film subtitles, which is the nearest thing here to speech.
# wikipedia alone puts "typing" at 15,000 and "tomorrow" at 11,000.
#
# a slip is protected when it is a word in its own right ("though" for
# "through"), in english or in one of the six other languages main checks
# ("ordre"), or when it is the start of a word people type ("whic" would
# flash a correction on the way to "which"). written with a capital it is
# also protected when it is a name ("Feild") or four letters or fewer, which
# is the rule main has for acronyms and short names.

import csv
import sys
from collections import Counter
from pathlib import Path

from slips import corrections, fits

HERE = Path(__file__).resolve().parent
COUNT = 5000
CAPITAL_ONLY = "is a name", "is short and capitalised"


def read():
    # the words, the slips that always stay, and the ones that stay with a capital
    words = (HERE / "words.txt").read_text().split()
    with open(HERE / "protected.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    names = {row["typed"] for row in rows if row["why"] in CAPITAL_ONLY}
    return words, {row["typed"] for row in rows} - names, names


def dictionaries():
    sys.path.insert(0, str(HERE.parent / "data"))
    from corpus import SOURCES, word_counts
    from make_list import foreign, scowl
    from typos import written

    plain = lambda word: word.isascii() and word.isalpha() and word.islower()
    wikipedia = word_counts("wiki-dev")
    subtitles = Counter()
    for line in open(SOURCES / "subtitles-en-50k.txt", encoding="utf-8"):
        word, count = line.split()
        subtitles[word] = int(count)
    english = {w for w in scowl("-words", 80) if plain(w)}
    pool = [w for w in scowl("-words", 60) if plain(w) and len(w) >= 5]
    kinds = [(counts, sum(counts[w] for w in pool)) for counts in (wikipedia, written("chosen"), subtitles)]
    share = {w: sum(counts[w] / total for counts, total in kinds) for w in pool}
    common = sorted(pool, key=lambda w: (-share[w], w))
    starts = {w[:n]: w for w in sorted(english, key=len, reverse=True) if wikipedia[w] >= 50 for n in range(2, len(w))}
    names = {w.lower() for w in scowl("-upper", 95) | scowl("-proper-names", 95)} | foreign(lowercase=False)
    names |= {w.lower() for w in (SOURCES / "first-names.txt").read_text().split()}
    with open(SOURCES / "surnames.csv") as f:
        names |= {row["name"].lower() for row in csv.DictReader(f)}
    return common, english, starts, names, foreign(lowercase=True)


def choose(count, common, english, starts, names, elsewhere):
    # the words, and {slip: why it is protected}
    words = common[:count]
    # a word of the font is typed whatever wikipedia makes of it: "debugg"
    starts = {w[:n]: w for w in words for n in range(2, len(w))} | starts

    def why(typed):
        if typed in english:
            return "is a word"
        if typed in starts:
            return f"is the start of {starts[typed]}"
        if typed in elsewhere or typed.removesuffix("s") in elsewhere:  # "membres" is a french plural
            return "is a word in another language"
        if typed in names:
            return CAPITAL_ONLY[0]
        if len(typed) <= 4:
            return CAPITAL_ONLY[1]

    one_word = sorted(typed for typed, shown in fits(words).items() if len(shown) == 1 and typed not in words)
    return sorted(words), {typed: why(typed) for typed in one_word if why(typed)}


def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else COUNT
    words, protected = choose(count, *dictionaries())
    (HERE / "words.txt").write_text("\n".join(words) + "\n")
    with open(HERE / "protected.csv", "w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["typed", "why"])
        writer.writerows(protected.items())
    fixed = corrections(*read())
    print(f"{len(words):,} words, {len(fixed):,} slips corrected, {len(protected):,} protected")


if __name__ == "__main__":
    main()
