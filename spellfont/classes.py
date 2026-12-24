"""Decide which glyphs continue a word.

The font can only look at neighbouring glyphs, so "whole word" is defined on
glyphs. A glyph is a word glyph when its character is a letter, a combining
mark, a digit or the underscore. Glyphs with no character of their own
(alternates reached through Inter's own substitutions, such as `a.1` or
`zero.slash`) inherit the class of the glyphs they replace.
"""

from __future__ import annotations

import unicodedata

from fontTools import agl
from fontTools.ttLib import TTFont

APOSTROPHES = (0x0027, 0x2019)


def _kind(codepoint: int) -> str | None:
    category = unicodedata.category(chr(codepoint))
    if category.startswith("L"):
        return "letter"
    if category.startswith("M"):
        return "mark"
    if category.startswith("N") or codepoint == 0x5F:
        return "digit"
    return None


def _substitutions(font: TTFont):
    """Yield (input glyphs, output glyphs) for every plain GSUB substitution."""
    if "GSUB" not in font:
        return
    for lookup in font["GSUB"].table.LookupList.Lookup:
        for subtable in lookup.SubTable:
            subtable = getattr(subtable, "ExtSubTable", subtable)
            kind = type(subtable).__name__
            if kind == "SingleSubst":
                for source, target in subtable.mapping.items():
                    yield (source,), (target,)
            elif kind == "AlternateSubst":
                for source, targets in subtable.alternates.items():
                    yield (source,), tuple(targets)
            elif kind == "MultipleSubst":
                for source, targets in subtable.mapping.items():
                    yield (source,), tuple(targets)
            elif kind == "LigatureSubst":
                for first, ligatures in subtable.ligatures.items():
                    for ligature in ligatures:
                        yield (first, *ligature.Component), (ligature.LigGlyph,)


def classify(font: TTFont) -> tuple[list[str], list[str], list[str]]:
    """Return (word glyphs, letter glyphs, apostrophe glyphs) in glyph order."""
    cmap = font.getBestCmap()
    kinds: dict[str, str | None] = {}
    for codepoint, glyph in sorted(cmap.items()):
        kinds.setdefault(glyph, _kind(codepoint))
    # A few glyphs serve two characters of different kinds (the closing
    # double quote is also U+02EE, a "letter"). The glyph's name says which
    # character it is primarily.
    for glyph in kinds:
        named = agl.toUnicode(glyph)
        if len(named) == 1 and cmap.get(ord(named)) == glyph:
            kinds[glyph] = _kind(ord(named))
    apostrophes = {cmap[c] for c in APOSTROPHES if c in cmap}

    # Glyphs with a character keep their class. Glyphs without one take the
    # class of what they are substituted for, repeated until nothing changes.
    substitutions = list(_substitutions(font))
    changed = True
    while changed:
        changed = False
        for sources, targets in substitutions:
            if any(source not in kinds for source in sources):
                continue
            source_kinds = {kinds[source] for source in sources}
            if None in source_kinds:
                inherited = None
            elif "letter" in source_kinds:
                inherited = "letter"
            else:
                inherited = sorted(source_kinds)[0]
            for target in targets:
                if target not in kinds:
                    kinds[target] = inherited
                    changed = True
            if len(sources) == 1 and sources[0] in apostrophes:
                for target in targets:
                    if target not in cmap.values() and target not in apostrophes:
                        apostrophes.add(target)
                        changed = True

    order = font.getGlyphOrder()
    word = [g for g in order if kinds.get(g) and g not in apostrophes]
    letter = [g for g in order if kinds.get(g) == "letter" and g not in apostrophes]
    return word, letter, [g for g in order if g in apostrophes]
