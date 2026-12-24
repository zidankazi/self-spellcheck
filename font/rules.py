# misspelling -> correction pairs to opentype feature code.
#
# gsub can't replace one sequence with another (`sub t e h by t h e` is not
# valid). so each word is one chaining rule that matches the whole misspelling
# and calls a small lookup at every position:
#   single    one glyph  -> one glyph    a wrong letter
#   ligature  two glyphs -> one glyph    an extra letter was typed
#   multiple  one glyph  -> two glyphs   a letter was left out

import csv

SUFFIX = ".spell"  # the underlined copy of a glyph


def read_words(path):
    # every written form of every pair, as (typed, shown)
    with open(path, newline="") as f:
        rows = [(row["misspelling"], row["correction"], row["skip"].split()) for row in csv.DictReader(f)]
    wrongs = [wrong for wrong, _, _ in rows]
    for wrong, right, _ in rows:
        for word in (wrong, right):
            if not (word.isascii() and word.isalpha() and word.islower()):
                raise ValueError(f"{word!r}: entries must be lowercase a-z")
        if wrong == right:
            raise ValueError(f"{wrong!r}: misspelling equals its correction")
        if wrongs.count(wrong) > 1:
            raise ValueError(f"{wrong!r}: listed more than once")
        if right in wrongs:
            raise ValueError(f"{right!r}: a correction is itself a misspelling")
    return [form for row in rows for form in forms(*row)]


def forms(wrong, right, skip=()):
    # lowercase, Titlecase, UPPERCASE. a pair can skip one: "Teh" is a
    # surname and "EHR" an abbreviation, though "teh" and "ehr" are nothing.
    cases = {"lower": str.lower, "title": str.capitalize, "upper": str.upper}
    return [(case(wrong), case(right)) for name, case in cases.items() if name not in skip]


def align(wrong, right):
    # edit-distance alignment, as (typed, shown) pieces. only the pieces that
    # differ in length change the glyph count, so everywhere else the caret
    # still has one glyph per typed character.
    if len(wrong) == len(right):
        return list(zip(wrong, right))  # letter for letter, even if "aywa" is a shorter edit away
    n, m = len(wrong), len(right)
    cost = [[i + j if not i or not j else 0 for j in range(m + 1)] for i in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            swap = cost[i - 1][j - 1] + (wrong[i - 1] != right[j - 1])
            cost[i][j] = min(swap, cost[i - 1][j] + 1, cost[i][j - 1] + 1)

    steps = []  # (typed, shown), "" where the other word has no letter
    i, j = n, m
    while i or j:
        if i and j and cost[i][j] == cost[i - 1][j - 1] + (wrong[i - 1] != right[j - 1]):
            steps.append((wrong[i - 1], right[j - 1]))
            i, j = i - 1, j - 1
        elif i and cost[i][j] == cost[i - 1][j] + 1:
            steps.append((wrong[i - 1], ""))
            i -= 1
        else:
            steps.append(("", right[j - 1]))
            j -= 1
    steps.reverse()

    # a letter with no partner joins a neighbour. a doubled or dropped letter
    # joins its twin ("mm" shown as "m", "r" shown as "rr"), so the merged
    # piece is one repeated letter. anything else joins the letter before it.
    pieces, typed_ahead, shown_ahead = [], "", ""
    for k, (typed, shown) in enumerate(steps):
        if typed and shown:
            pieces.append([typed_ahead + typed, shown_ahead + shown])
            typed_ahead = shown_ahead = ""
            continue
        letter = typed or shown
        twin_before = bool(pieces) and pieces[-1][0][-1] == letter == pieces[-1][1][-1]
        twin_after = k + 1 < len(steps) and steps[k + 1] == (letter, letter)
        if pieces and (twin_before or not twin_after):
            pieces[-1][0] += typed
            pieces[-1][1] += shown
        else:
            typed_ahead += typed
            shown_ahead += shown
    if typed_ahead or shown_ahead or any(len(t) > 1 and len(s) > 1 for t, s in pieces):
        raise ValueError(f"{wrong!r} -> {right!r}: needs a many-to-many piece, not built here")
    return [tuple(piece) for piece in pieces]


class Lookups:
    # a lookup holds one output per input, so `e -> h` (teh) and `e -> a`
    # (seperate) can't share one. each mapping goes in the first that fits.
    def __init__(self, kind):
        self.kind = kind
        self.maps = []

    def place(self, source, target):
        for i, mapping in enumerate(self.maps):
            if mapping.setdefault(source, target) == target:
                return f"spell_{self.kind}_{i}"
        self.maps.append({source: target})
        return f"spell_{self.kind}_{len(self.maps) - 1}"

    def code(self):
        for i, mapping in enumerate(self.maps):
            subs = "".join(f"  sub {' '.join(s)} by {' '.join(t)};\n" for s, t in mapping.items())
            yield f"lookup spell_{self.kind}_{i} {{\n{subs}}} spell_{self.kind}_{i};\n"


def feature_code(words, glyph, word_glyphs, letter_glyphs, apostrophes, underline=True):
    # returns the feature file text and the underlined glyphs it refers to,
    # as {copy: original}. `glyph` maps a character to its glyph name.
    copies = {}
    lookups = {kind: Lookups(kind) for kind in ("single", "ligature", "multiple")}

    def shown_glyph(char):
        if not underline:
            return glyph[char]
        copies[glyph[char] + SUFFIX] = glyph[char]
        return glyph[char] + SUFFIX

    def rule(wrong, right):
        marked = []
        for typed, shown in align(wrong, right):
            source = tuple(glyph[c] for c in typed)
            target = tuple(shown_glyph(c) for c in shown)
            kind = "ligature" if len(source) > 1 else "multiple" if len(target) > 1 else "single"
            call = "" if source == target else " lookup " + lookups[kind].place(source, target)
            marked += [f"{source[0]}'{call}"] + [f"{g}'" for g in source[1:]]
        whole = " ".join(f"{glyph[c]}'" for c in wrong)
        return (
            f"  # {wrong} -> {right}\n"
            f"  ignore sub {whole} @SPELL_WORD;\n"  # more word follows: not this word
            f"  sub {' '.join(marked)};\n"
        )

    # longest first. rules are tried in order, and every word has a "more
    # word follows: do nothing" rule that would swallow a longer misspelling
    # starting with the same letters.
    words = sorted(words, key=lambda word: (-len(word[0]), word[0]))
    starts = sorted({glyph[wrong[0]] for wrong, _ in words})
    word_lookup = (
        "lookup spell_words {\n"
        "  ignore sub @SPELL_WORD @SPELL_START';\n"  # mid-word: nothing starts here
        "  ignore sub @SPELL_LETTER @SPELL_APOSTROPHE @SPELL_START';\n"  # l'teh, o'teh
        f"  ignore sub @SPELL_WORD [{glyph['.']} {glyph['/']}] @SPELL_START';\n"  # www.adn.com, /pathway/hsa/
        f"{''.join(rule(wrong, right) for wrong, right in words)}"
        "} spell_words;\n"
    )

    # substitutes nothing. a rule that matches marks its glyphs "unsafe to
    # break". chrome keeps earlier shaping up to the last safe point when text
    # is edited, so without this a half-typed "reciev" keeps its stale glyphs
    # and the final "e" never shows the correction.
    keep_whole = "lookup spell_keep_words_whole {\n  ignore sub @SPELL_WORD' @SPELL_WORD;\n} spell_keep_words_whole;\n"

    return "\n".join([
        "# generated from data/misspellings.csv by font/build.py\n",
        "languagesystem DFLT dflt;",
        "languagesystem latn dflt;\n",
        f"@SPELL_WORD = [{' '.join(word_glyphs + sorted(copies))}];",
        f"@SPELL_LETTER = [{' '.join(letter_glyphs + sorted(copies))}];",
        f"@SPELL_APOSTROPHE = [{' '.join(apostrophes)}];",
        f"@SPELL_START = [{' '.join(starts)}];\n",
        *(code for kind in lookups.values() for code in kind.code()),
        word_lookup,
        keep_whole,
        "feature calt {\n  lookup spell_words;\n  lookup spell_keep_words_whole;\n} calt;\n",
    ]), copies
