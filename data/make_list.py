# uv run data/make_list.py
# openoffice's autocorrect list -> data/misspellings.csv, with every pair it
# drops and why in data/dropped.csv. needs sources/ (uv run data/fetch.py).
#
# a pair is dropped when the typo is a word in its own right, in english or
# in one of six other languages, when it is the start of a word ("whic"
# would flash a correction every time someone types "which"), or when it
# could be a typo for something else too. one of its three written forms is skipped when that form is a
# name or an abbreviation: "Feild" is a surname, "bve" is nothing.
#
# typos of four letters or fewer only keep their lowercase form. short
# capitalised strings are names somewhere (Seh, Liev, Otu, Nwe) and short
# all-caps ones are acronyms or radio callsigns (EHR, FWE, WHTA).

import csv
import re
import tarfile
import unicodedata
import zipfile
from pathlib import Path

from corpus import SOURCES, word_counts

DATA = Path(__file__).resolve().parent
ROWS = "qwertyuiop", "asdfghjkl", "zxcvbnm"
VOWELS = "aeiou"

# the five words the prototype started with, and its two length-changing ones
PROTOTYPE = [("seperate", "separate"), ("tommorow", "tomorrow"), ("tommorrow", "tomorrow")]


def openoffice_pairs():
    with zipfile.ZipFile(SOURCES / "acor_en-US.dat") as z:
        xml = z.read("DocumentList.xml").decode()
    pairs = re.findall(r'abbreviated-name="([^"]*)" block-list:name="([^"]*)"', xml)
    plain = lambda word: word.isascii() and word.isalpha() and word.islower()
    return [(typo, right) for typo, right in pairs if plain(typo) and plain(right)]


def scowl(kind, largest):
    # words from every spelling tradition (american, british, variants...) up
    # to a size. sizes above 80 list misspellings like "wierd" as words.
    words = set()
    with tarfile.open(SOURCES / "scowl-2020.12.07.tar.gz") as tar:
        for member in tar:
            name, _, size = member.name.rpartition(".")
            if "/final/" in name and name.endswith(kind) and int(size) <= largest:
                words.update(tar.extractfile(member).read().decode("latin-1").split("\n"))
    return words


def slips(typo):
    # every string one slip away from the typo, with how ordinary the slip is.
    # 0 two letters swapped, 1 a double letter typed once or a single one
    # twice, 2 a letter dropped, 3 the wrong vowel, 4 the key next door,
    # 5 a stray extra letter.
    found = {}
    def add(word, rank):
        found[word] = min(rank, found.get(word, rank))
    for i in range(len(typo) + 1):
        head, tail = typo[:i], typo[i:]
        for c in "abcdefghijklmnopqrstuvwxyz":
            add(head + c + tail, 1 if c in head[-1:] + tail[:1] else 2)
        if tail:
            add(head + tail[1:], 1 if tail[0] in head[-1:] + tail[1:2] else 5)
            for c in neighbours(tail[0]):
                add(head + c + tail[1:], 3 if c in VOWELS and tail[0] in VOWELS else 4)
        if len(tail) > 1:
            add(head + tail[1] + tail[0] + tail[2:], 0)
    return found


def neighbours(key):
    near = set(VOWELS) if key in VOWELS else set()
    for r, row in enumerate(ROWS):
        if key in row:
            k = row.index(key)
            for other in ROWS[max(r - 1, 0) : r + 2]:
                near.update(other[max(k - 1, 0) : k + 2])
    return near - {key}


def foreign(lowercase):
    # dictionary headwords in spanish, french, german, italian, portuguese
    # and dutch: the ordinary words, or the names and abbreviations. accents
    # are dropped, because english text often drops them ("La Ocasion").
    stems = set()
    for path in SOURCES.glob("hunspell-*.dic"):
        for line in open(path, encoding="utf-8", errors="replace"):
            stem = unicodedata.normalize("NFD", line.split("/")[0].strip())
            stems.add("".join(c for c in stem if not unicodedata.combining(c)))
    return {s for s in stems if s.islower()} if lowercase else {s.lower() for s in stems if not s.islower()}


def main():
    words = {w for w in scowl("-words", 80) if w.islower()}
    names = {w.lower() for w in scowl("-upper", 95) | scowl("-proper-names", 95)} | foreign(lowercase=False)
    names |= {w.lower() for w in (SOURCES / "first-names.txt").read_text().split()}
    with open(SOURCES / "surnames.csv") as f:
        names |= {row["name"].lower() for row in csv.DictReader(f)}
    abbreviations = {w.lower() for w in scowl("-abbreviations", 95)} | foreign(lowercase=False)
    elsewhere = foreign(lowercase=True)

    counts = word_counts("wiki-dev")
    # only words people actually type: once per million words of wikipedia.
    # "tehr" is a goat, and not a reason to lose "teh".
    typed = [word for word in sorted(words, key=len, reverse=True) if counts[word] >= 50]
    starts = {word[:n]: word for word in typed for n in range(2, len(word))}

    with open(DATA / "exclude.csv") as f:
        excluded = {row["form"]: row["reason"] for row in csv.DictReader(f)}

    kept, dropped = [], []
    for typo, right in sorted(set(openoffice_pairs() + PROTOTYPE)):
        # a rival is another word the typo could stand for: reached by a slip
        # no stranger than the listed correction needs, and at least a
        # twentieth as common
        near = slips(typo)
        rivals = sorted(
            word for word, rank in near.items()
            if word in words and word != right and rank <= near.get(right, 5) and counts[word] * 20 >= counts[right]
        )
        if typo in words:
            dropped.append((typo, right, "is a word"))
        elif right not in words:
            dropped.append((typo, right, "correction is not a word"))
        elif typo in starts:
            dropped.append((typo, right, f"is the start of {starts[typo]}"))
        elif typo in elsewhere:
            dropped.append((typo, right, "is a word in another language"))
        elif rivals:
            dropped.append((typo, right, "could also be " + " ".join(rivals)))
        elif typo in excluded:
            dropped.append((typo, right, excluded[typo]))
        else:
            short = len(typo) <= 4
            skip = []
            if short or typo in names or typo.capitalize() in excluded:
                skip.append("title")
            if short or typo in abbreviations or typo.upper() in excluded:
                skip.append("upper")
            kept.append((typo, right, " ".join(skip)))

    for name, header, rows in (("misspellings.csv", "misspelling,correction,skip", kept), ("dropped.csv", "misspelling,correction,why", dropped)):
        with open(DATA / name, "w", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(header.split(","))
            writer.writerows(rows)
    print(f"{len(kept)} pairs kept, {len(dropped)} dropped")


if __name__ == "__main__":
    main()
