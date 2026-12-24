# uv run machine/vocabulary.py
# writes machine/words.txt, the words the font knows, and machine/protected.csv,
# the slips of those words that have to stay as typed. needs sources/
# (uv run data/fetch.py).
#
# the words are the commonest ones of five letters or more on wikipedia that
# are also in scowl up to size 60, plus six the experiment was asked about.
#
# a slip is protected when it is a word in its own right ("though" for
# "through"), in english or in one of the six other languages main checks
# ("ordre"), or when it is the start of a word people type ("whic" would
# flash a correction on the way to "which"). written with a capital it is
# also protected when it is a name ("Feild") or four letters or fewer, which
# is the rule main has for acronyms and short names.

import csv
import sys
from pathlib import Path

from slips import corrections, fits

HERE = Path(__file__).resolve().parent
ASKED_FOR = ["government", "because", "different", "definitely", "tomorrow", "separate"]


def read():
    words = (HERE / "words.txt").read_text().split()
    with open(HERE / "protected.csv", newline="") as f:
        return words, {row["typed"] for row in csv.DictReader(f)}


def dictionaries():
    sys.path.insert(0, str(HERE.parent / "data"))
    from corpus import SOURCES, word_counts
    from make_list import foreign, scowl

    plain = lambda word: word.isascii() and word.isalpha() and word.islower()
    counts = word_counts("wiki-dev")
    english = {w for w in scowl("-words", 80) if plain(w)}
    common = sorted((w for w in scowl("-words", 60) if plain(w) and len(w) >= 5), key=lambda w: (-counts[w], w))
    starts = {w[:n]: w for w in sorted(english, key=len, reverse=True) if counts[w] >= 50 for n in range(2, len(w))}
    names = {w.lower() for w in scowl("-upper", 95) | scowl("-proper-names", 95)} | foreign(lowercase=False)
    names |= {w.lower() for w in (SOURCES / "first-names.txt").read_text().split()}
    with open(SOURCES / "surnames.csv") as f:
        names |= {row["name"].lower() for row in csv.DictReader(f)}
    return common, english, starts, names, foreign(lowercase=True)


def choose(count, common, english, starts, names, elsewhere):
    # the words, and {typed: why it is protected}
    words = [w for w in common if w not in ASKED_FOR][: count - len(ASKED_FOR)] + ASKED_FOR

    def why(typed):
        lower = typed.lower()
        if lower in english:
            return "is a word"
        if lower in starts:
            return f"is the start of {starts[lower]}"
        if lower in elsewhere or lower.removesuffix("s") in elsewhere:  # "membres" is a french plural
            return "is a word in another language"
        if typed != lower and lower in names:
            return "is a name"
        if typed != lower and len(typed) <= 4:
            return "is short and capitalised"

    one_word = [typed for typed, shown in fits(words).items() if len(shown) == 1]
    return sorted(words), {typed: why(typed) for typed in sorted(one_word) if why(typed)}


def main():
    words, protected = choose(200, *dictionaries())
    (HERE / "words.txt").write_text("\n".join(words) + "\n")
    with open(HERE / "protected.csv", "w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["typed", "why"])
        writer.writerows(protected.items())
    fixed = corrections(words, protected.__contains__)
    print(f"{len(words)} words, {len(fixed):,} slips corrected, {len(protected):,} protected")


if __name__ == "__main__":
    main()
