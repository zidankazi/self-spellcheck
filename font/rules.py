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
END = ".spellend"  # a letter that is the last one of its word, while the rules run
SUBTABLE = 30000  # bytes of rules, roughly, before starting another subtable


def read_words(path):
    # every written form of every pair, as (typed, shown)
    with open(path, newline="") as f:
        rows = [(row["misspelling"], row["correction"], row["skip"].split()) for row in csv.DictReader(f)]
    wrongs = [wrong for wrong, _, _ in rows]
    for wrong, right, _ in rows:
        # a correction can have an apostrophe in it: "doesnt" is shown as "doesn't"
        for word in (wrong, right.replace("'", "")):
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
        # a ligature is tried wherever its lookup is called, longest first.
        # "er" to "r" can't share a lookup with "ere" to "e": called on the
        # "er" of "hundereds" it would take the "e" after it too.
        longer = lambda a, b: a != b and a[: len(b)] == b
        for i, mapping in enumerate(self.maps):
            if any(longer(source, other) or longer(other, source) for other in mapping):
                continue
            if mapping.setdefault(source, target) == target:
                return f"spell_{self.kind}_{i}"
        self.maps.append({source: target})
        return f"spell_{self.kind}_{len(self.maps) - 1}"

    def code(self):
        for i, mapping in enumerate(self.maps):
            subs = "".join(f"  sub {' '.join(s)} by {' '.join(t)};\n" for s, t in mapping.items())
            yield f"lookup spell_{self.kind}_{i} {{\n{subs}}} spell_{self.kind}_{i};\n"


def feature_code(words, glyph, word_glyphs, letter_glyphs, apostrophes, underline=True):
    # returns the feature file text, the underlined glyphs it refers to and
    # the end-of-word glyphs, both as {copy: original}. `glyph` maps a
    # character to its glyph name.
    copies, ends = {}, {}
    lookups = {kind: Lookups(kind) for kind in ("single", "ligature", "multiple")}
    letters = sorted({glyph[c] for word in sum(words, ()) for c in word if c.isalpha()})

    def shown_glyph(char):
        if not underline:
            return glyph[char]
        copies[glyph[char] + SUFFIX] = glyph[char]
        return glyph[char] + SUFFIX

    def rule(wrong, right):
        typed = [glyph[c] for c in wrong]
        ends[typed[-1] + END] = typed[-1]
        typed[-1] += END
        marked = []
        for was, shown in align(wrong, right):
            source, typed = tuple(typed[: len(was)]), typed[len(was) :]
            target = tuple(shown_glyph(c) for c in shown)
            kind = "ligature" if len(source) > 1 else "multiple" if len(target) > 1 else "single"
            # only what changes is substituted. underlined, the first letter
            # is too, and the line spreads from it to the rest of the word.
            changed = was != shown or (underline and not marked)
            call = " lookup " + lookups[kind].place(source, target) if changed else ""
            marked += [f"{source[0]}'{call}"] + [f"{g}'" for g in source[1:]]
        return f"  sub {' '.join(marked)};  # {wrong} -> {right}\n"

    # a rule has to match a whole word, and the test for "the word ends
    # here" is the same for every word. so it is made once, up front: the
    # last letter of every word in the text becomes its end-of-word glyph,
    # and each rule simply ends in one. whatever no rule used is put back.
    #
    # one subtable per stretch of the alphabet keeps each under the 64kb an
    # offset can reach. the first holds what applies to them all.
    words = sorted(words, key=lambda word: [glyph[c] for c in word[0]])
    starts = sorted({glyph[wrong[0]] for wrong, _ in words})
    rules, size = "", 0
    for wrong, right in words:
        if size > SUBTABLE and glyph[wrong[0]] != previous:
            rules, size = rules + "  subtable;\n", 0
        rules, size, previous = rules + rule(wrong, right), size + 4 * len(wrong) + 8, glyph[wrong[0]]
    word_lookup = (
        "lookup spell_words {\n"
        "  ignore sub @SPELL_WORD @SPELL_START';\n"  # mid-word: nothing starts here
        "  ignore sub @SPELL_LETTER @SPELL_APOSTROPHE @SPELL_START';\n"  # l'teh, o'teh
        f"  ignore sub @SPELL_WORD [{glyph['.']} {glyph['/']}] @SPELL_START';\n"  # www.adn.com, /pathway/hsa/
        f"  subtable;\n{rules}"
        "} spell_words;\n"
    )
    mark_ends = (
        "lookup spell_mark_ends {\n"
        "  ignore sub @SPELL_LAST' @SPELL_WORD;\n"  # more word follows
        "  sub @SPELL_LAST' by @SPELL_END;\n"
        "} spell_mark_ends;\n"
    )
    unmark_ends = "lookup spell_unmark_ends {\n  sub @SPELL_END by @SPELL_LAST;\n} spell_unmark_ends;\n"
    # a letter after an underlined one gets underlined. the lookup runs left
    # to right and sees what it has already done, so one pass does the word.
    if underline:
        copies |= {name + SUFFIX: name for name in letters}
    spread = (
        "lookup spell_underline_rest {\n"
        f"  sub @SPELL_COPY [{' '.join(letters + sorted(ends))}]' by [{' '.join(g + SUFFIX for g in letters + sorted(ends.values()))}];\n"
        "} spell_underline_rest;\n"
    ) if underline else ""

    # substitutes nothing. a rule that matches marks its glyphs "unsafe to
    # break". chrome keeps earlier shaping up to the last safe point when text
    # is edited, so without this a half-typed "reciev" keeps its stale glyphs
    # and the final "e" never shows the correction.
    keep_whole = "lookup spell_keep_words_whole {\n  ignore sub @SPELL_WORD' @SPELL_WORD;\n} spell_keep_words_whole;\n"

    order = ["spell_mark_ends", "spell_words", *(["spell_underline_rest"] if underline else []), "spell_unmark_ends", "spell_keep_words_whole"]
    return "\n".join([
        "# generated from data/misspellings.csv by font/build.py\n",
        "languagesystem DFLT dflt;",
        "languagesystem latn dflt;\n",
        f"@SPELL_WORD = [{' '.join(word_glyphs + sorted(copies) + sorted(ends))}];",
        f"@SPELL_LETTER = [{' '.join(letter_glyphs + sorted(copies) + sorted(ends))}];",
        f"@SPELL_APOSTROPHE = [{' '.join(apostrophes)}];",
        f"@SPELL_START = [{' '.join(starts)}];",
        f"@SPELL_LAST = [{' '.join(sorted(ends.values()))}];",
        f"@SPELL_END = [{' '.join(sorted(ends))}];",
        *([f"@SPELL_COPY = [{' '.join(sorted(copies))}];"] if underline else []),
        "",
        *(code for kind in lookups.values() for code in kind.code()),
        mark_ends,
        word_lookup,
        spread,
        unmark_ends,
        keep_whole,
        "feature calt {\n" + "".join(f"  lookup {name};\n" for name in order) + "} calt;\n",
    ]), copies, ends
