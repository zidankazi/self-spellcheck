# uv run data/make_list.py
# writes data/misspellings.csv, and every pair it drops and why to
# data/dropped.csv. needs sources/ (uv run data/fetch.py).
#
# the pairs come from two places. openoffice's autocorrect list goes in
# first. then, up to 5,000 pairs, the typos developers fix on github. those
# are not copied from anywhere: a candidate is any string one or two slips
# away from an english word, and the github typo corpus only says how many
# repositories fixed it. data/SOURCES.md has the reasoning.
#
# the corpus is code projects, where "parameter" is written far more than
# "receive". so a count is weighed by how common the word is on wikipedia
# next to how common it is in the corpus, and everyday words move up.
#
# the file is in the order pairs were chosen, best first after openoffice's,
# so the first 2,000 rows are the list as it would be at 2,000.
#
# a pair is dropped when the typo is a word in its own right, in english or
# in one of six other languages, when it is the start of a word ("whic"
# would flash a correction every time someone types "which"), when it could
# be a typo for something else too, or when wikipedia writes it often enough
# that it must be a name or a word from somewhere. data/include.csv has the
# few pairs that go in anyway.
#
# a pair is written in lowercase, Capitalised and ALL CAPS. a capitalised
# form is skipped when it is a name or an abbreviation ("Feild" is a
# surname), or when wikipedia spells it that way even once: with thousands of
# pairs, most capitalised typos are somebody's surname ("Schama", "Borken").
# a generated pair also needs a reason to believe people type it with a
# capital: someone did, or the typo was fixed in three repositories.
#
# typos of four letters or fewer only keep their lowercase form. short
# capitalised strings are names somewhere (Seh, Liev, Otu, Nwe) and short
# all-caps ones are acronyms or radio callsigns (EHR, FWE, WHTA).

import csv
import re
from collections import Counter, defaultdict
import tarfile
import unicodedata
import zipfile
from pathlib import Path

from corpus import SOURCES, word_counts
from typos import typos, written

DATA = Path(__file__).resolve().parent
ROWS = "qwertyuiop", "asdfghjkl", "zxcvbnm"
VOWELS = "aeiou"

# from the prototype, and not in openoffice's list
MINE = [("seperate", "separate"), ("tommorow", "tomorrow"), ("tommorrow", "tomorrow")]
SIZE = 5000
EVERYDAY = 100  # how many common words get all their simple slips
SETTLED = 3  # repositories that fixed a typo, for it to go in ahead of those
# the shards of wikipedia i have read with the font. what they spell is not a typo.
READ = ["wiki-dev", "wiki-dev2", "wiki-heldout", "wiki-heldout2"]
# the same slip turns up in a word's other endings: "occurence", "occurences"
ENDINGS = ["", "s", "es", "d", "ed", "ing", "ly", "r", "er", "ers", "al", "ally", "ion", "ions", "ment", "ments", "y", "ies", "e"]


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
        for c in "abcdefghijklmnopqrstuvwxyz'":  # a typo has no apostrophe, a word can: "doesnt"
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


def cuts(word):
    # the word with up to two letters taken out. two words within two slips
    # of each other always share one of these, which makes them quick to find.
    one = {word[:i] + word[i + 1 :] for i in range(len(word))}
    return {word} | one | {w[:i] + w[i + 1 :] for w in one for i in range(len(w))}


def agreed(rights):
    # fixed in ten repositories or more, nine in ten of them to the same word
    (_, repos), *_ = rights.most_common()
    return repos >= 10 and repos * 10 >= sum(rights.values()) * 9


def github_pairs(fixes, known, words, counts):
    # (score, typo, correction), for every typo fixed in the half of the
    # corpus set aside for choosing. the correction has to be a dictionary
    # word, which keeps identifiers and project names out.
    github = written("chosen")
    per_million = lambda count, total: count / sum(total.values()) * 1e6
    pairs = []
    for typo, rights in fixes.items():
        (right, repos), *others = rights.most_common()
        # four letters or more: on wikipedia most of the wrong corrections
        # came from three-letter typos, and "amd", "usd" and "tp" would be
        # more of the same. and not fixed to something else a fifth as often.
        if len(typo) < 4 or (others and others[0][1] * 5 >= repos):
            continue
        # a rarer word will do when people agree on it: "programmatically"
        if right not in known and not (right in words and agreed(rights)):
            continue
        one_slip = right in slips(typo)
        # two slips ("succesfull", "extention") need a longer word and a second repository
        if not one_slip and (len(typo) < 6 or repos < 2 or not slips(typo).keys() & slips(right).keys()):
            continue
        everyday = (per_million(counts[right], counts) + 1) / (per_million(github[right], github) + 100)
        pairs.append((repos * everyday**0.25, typo, right))
    return pairs


def endings(typo, right, score, typed, counts):
    # the pair with its ending changed, scored down by how much rarer that
    # word is, and then to a quarter: nobody was seen typing it
    same = 0
    while same < min(len(typo), len(right)) and typo[-1 - same] == right[-1 - same]:
        same += 1
    for cut in range(min(same, 3) + 1):
        wrong_stem, stem = typo[: len(typo) - cut], right[: len(right) - cut]
        if len(stem) < 4:
            break
        for ending in ENDINGS:
            if stem + ending in typed and stem + ending != right:
                yield score * min(counts[stem + ending] / (counts[right] + 1), 1) / 4, wrong_stem + ending, stem + ending


def simple_slips(word):
    # a letter dropped, two neighbours swapped, a letter typed twice
    for i in range(len(word)):
        yield word[:i] + word[i + 1 :]
        yield word[:i] + word[i] + word[i:]
        if i + 1 < len(word) and word[i] != word[i + 1]:
            yield word[:i] + word[i + 1] + word[i] + word[i + 2 :]


def main(size=SIZE, everyday=EVERYDAY, settled=SETTLED, read=READ, out=DATA):
    words = {w for w in scowl("-words", 80) if w.islower()}
    # corrections come from a smaller dictionary, and can be contractions
    contractions = {w for w in scowl("-contractions", 60) if w.islower()}
    known = {w for w in scowl("-words", 70) if w.islower()} | contractions
    words |= contractions
    names = {w.lower() for w in scowl("-upper", 95) | scowl("-proper-names", 95)} | foreign(lowercase=False)
    names |= {w.lower() for w in (SOURCES / "first-names.txt").read_text().split()}
    with open(SOURCES / "surnames.csv") as f:
        names |= {row["name"].lower() for row in csv.DictReader(f)}
    abbreviations = {w.lower() for w in scowl("-abbreviations", 95)} | foreign(lowercase=False)
    elsewhere = foreign(lowercase=True)

    counts = word_counts("wiki-dev")
    # only words people actually type: once per million words of wikipedia.
    # "tehr" is a goat, and not a reason to lose "teh".
    typed = [word for word in sorted(words, key=lambda w: (-len(w), w)) if counts[word] >= 50]
    starts = {word[:n]: word for word in typed for n in range(2, len(word))}
    # a generated typo has less going for it, and gives way to rarer words:
    # "tilte" would flash on the way to "tilted", "beig" on the way to "beige"
    rarer = {word[:n]: word for word in sorted(words, key=lambda w: (-len(w), w)) if counts[word] >= 5 for n in range(2, len(word))}
    # every spelling in the wikipedia i have read, as written
    seen = Counter()
    for shard in read:
        seen.update(word_counts(shard))
    close = defaultdict(set)
    for word in words:
        if counts[word] >= 5:
            for cut in cuts(word):
                close[cut].add(word)

    with open(DATA / "exclude.csv") as f:
        excluded = {row["form"]: row["reason"] for row in csv.DictReader(f)}
    with open(DATA / "include.csv") as f:
        included = [(row["misspelling"], row["correction"]) for row in csv.DictReader(f)]

    fixes, capitals = defaultdict(Counter), Counter()
    for (typo, fixed), repos in typos("chosen").items():
        fixes[typo.lower()][fixed.lower()] += len(repos)
        capitals[typo] += len(repos)
    generated = ("github", "ending", "slip")

    def why_not(typo, right, source):
        # a rival is another word the typo could stand for: reached by a slip
        # no stranger than the listed correction needs, and at least a
        # twentieth as common
        near = slips(typo)
        # a generated pair two slips apart has every word within two slips for a rival
        if right not in near and source in generated:
            near = {word: 5 for cut in cuts(typo) for word in close.get(cut, ()) if near.keys() & slips(word).keys()} | near
        rivals = sorted(
            word for word, rank in near.items()
            if word in words and word != right and rank <= near.get(right, 5) and counts[word] * 20 >= counts[right]
        )
        if typo in words:
            return "is a word"
        if right not in words:
            return "correction is not a word"
        if typo in starts or source in generated and typo in rarer:
            return f"is the start of {starts.get(typo) or rarer[typo]}"
        # "[p]eople" and "(s)he" are how edited text writes a changed letter
        if right.endswith(typo) and source in generated:
            return "is the end of its word"
        if typo in elsewhere or typo.removesuffix("s") in elsewhere:  # "ressources" is a french plural
            return "is a word in another language"
        # "compatability" could be computability, and seventy-one
        # repositories fixed it to compatibility and none to anything else
        if rivals and not (source == "github" and agreed(fixes[typo])):
            return "could also be " + " ".join(rivals)
        # openoffice's are a word processor's list and stay. a generated one
        # that wikipedia spells this way is a name or a word from somewhere:
        # "imposible" is spanish, "publick" is how it was spelled in 1700.
        # a real typo of a word wikipedia uses 300,000 times might get past
        # its editors ten times. one it has twice as often as that is a word.
        if source in generated and seen[typo] >= 2 and seen[typo] * 30000 >= seen[right]:
            return f"wikipedia has it {seen[typo]} times"
        return excluded.get(typo)

    def skipped(typo, source):
        def skip(form, listed):
            believed = source not in generated or capitals[form] or sum(fixes[typo].values()) >= 3
            return len(typo) <= 4 or typo in listed or form in excluded or seen[form] or not believed
        title, upper = skip(typo.capitalize(), names), skip(typo.upper(), abbreviations)
        return " ".join(name for name, skip in (("title", title), ("upper", upper)) if skip)

    first = [(typo, right, "openoffice") for typo, right in sorted(openoffice_pairs())]
    first += [(typo, right, "mine") for typo, right in MINE]
    # every contraction wikipedia uses, with its apostrophe left out
    first += [(word.replace("'", ""), word, "contraction") for word in sorted(contractions) if counts[word] >= 50]
    scored = github_pairs(fixes, known, words, counts)
    score_of = {typo: score for score, typo, _ in scored}
    ranked = [(score, typo, right, "github") for score, typo, right in scored]
    # a pair openoffice has and nobody on github fixed counts as fixed twice
    for typo, right, source in [(typo, right, "github") for _, typo, right in scored] + first:
        for score, wrong, word in endings(typo, right, score_of.get(typo, 2), set(typed), counts):
            ranked.append((score, wrong, word, "ending"))
    ranked.sort(key=lambda r: (-r[0], r[1], r[3]))
    # the simple slips of the most common words go in before anything fixed
    # in only a repository or two: if "goverment" is corrected, "governent"
    # should be, and nobody on github writes about government
    common = sorted((w for w in known if len(w) >= 5 and w.isalpha()), key=lambda w: (-counts[w], w))[:everyday]
    simple = [(typo, word, "slip") for word in common for typo in dict.fromkeys(simple_slips(word))]
    often = [(typo, right, source) for score, typo, right, source in ranked if sum(fixes[typo].values()) >= settled or source == "ending" and score >= 1]
    rest = [(typo, right, source) for _, typo, right, source in ranked]
    candidates = first + often + simple + rest

    kept, dropped, seen_typos = [(typo, right, skipped(typo, "included"), "included") for typo, right in included], [], {typo for typo, _ in included}
    for typo, right, source in candidates:
        if typo in seen_typos or len(kept) >= size:
            continue
        seen_typos.add(typo)
        reason = why_not(typo, right, source)
        if reason:
            dropped.append((typo, right, source, reason))
        else:
            kept.append((typo, right, skipped(typo, source), source))

    for name, header, rows in (
        ("misspellings.csv", "misspelling,correction,skip,source", kept),
        ("dropped.csv", "misspelling,correction,source,why", sorted(dropped)),
    ):
        with open(out / name, "w", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(header.split(","))
            writer.writerows(rows)
    by_source = Counter(source for *_, source in kept)
    print(f"{len(kept)} pairs kept ({', '.join(f'{n} {s}' for s, n in by_source.items())}), {len(dropped)} dropped")


if __name__ == "__main__":
    main()
