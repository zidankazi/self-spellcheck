# which glyphs continue a word.
#
# the font only sees neighbouring glyphs, so "whole word" has to be decided on
# glyphs: letters, combining marks, digits, the underscore and the hyphen
# continue a word. apostrophes are returned separately because they do both
# (see rules.py).
#
# the hyphen is there because of what is attached to hyphens in real text:
# "Wu Lien-teh", "hsa-mir-3180", the suffix "-idae". none of those are typos.

import unicodedata

from fontTools import agl

APOSTROPHES = "'\u2019"


def kind(char):
    category = unicodedata.category(char)
    if char in APOSTROPHES:
        return "apostrophe"
    if category[0] == "L":
        return "letter"
    if category[0] in "MN" or char in "_-\u2010\u2011":
        return "other"
    return None


def classify(font):
    cmap = font.getBestCmap()
    kinds = {}
    for codepoint, glyph in sorted(cmap.items()):
        if unicodedata.category(chr(codepoint)) != "Co":  # inter gives its alternates private-use codes
            kinds.setdefault(glyph, kind(chr(codepoint)))
    # a few glyphs serve two characters: the closing double quote is also
    # U+02EE, a "letter". the glyph name says which one it really is.
    for glyph in kinds:
        named = agl.toUnicode(glyph)
        if len(named) == 1 and cmap.get(ord(named)) == glyph:
            kinds[glyph] = kind(named)

    # alternates with no character of their own (a.1, hyphen.case) are what
    # they replace
    swaps = [
        pair
        for lookup in font["GSUB"].table.LookupList.Lookup
        for subtable in lookup.SubTable
        for pair in getattr(getattr(subtable, "ExtSubTable", subtable), "mapping", {}).items()
        if isinstance(pair[1], str)
    ]
    for _ in range(3):  # alternates of alternates
        for source, target in swaps:
            if source in kinds:
                kinds.setdefault(target, kinds[source])

    order = font.getGlyphOrder()
    return (
        [g for g in order if kinds.get(g) in ("letter", "other")],
        [g for g in order if kinds.get(g) == "letter"],
        [g for g in order if kinds.get(g) == "apostrophe"],
    )
