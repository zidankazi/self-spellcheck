# gsub subtables, built directly.
#
# main writes feature code and lets fonttools compile it. here the tables are
# made by hand, because which format a rule ends up in decides how the shaper
# finds it: by looking the glyph up, or by trying rules one after another.

from fontTools.otlLib import builder
from fontTools.ttLib.tables import otTables as ot

ligature = builder.buildLigatureSubstSubtable  # {(glyphs): glyph}


def lookup(subtables):
    # every lookup is an extension lookup, with 32-bit offsets to its
    # subtables. fonttools would get there by itself, one overflow and one
    # recompile at a time, which takes minutes for a thousand words.
    return builder.buildLookup(subtables, extension=True, table="GSUB")


def parts(mapping, size):
    # a subtable reaches its own pieces with 16-bit offsets, so a long
    # mapping is cut into several subtables of one lookup
    items = list(mapping.items())
    return [dict(items[i : i + size]) for i in range(0, len(items), size)]


def single(mapping):  # {glyph: glyph}
    return [builder.buildSingleSubstSubtable(part) for part in parts(mapping, 20000)]


def multiple(mapping):  # {glyph: [glyphs]}
    return [builder.buildMultipleSubstSubtable(part) for part in parts(mapping, 4000)]


def record(position, lookup_index):
    r = ot.SubstLookupRecord()
    r.SequenceIndex, r.LookupListIndex = position, lookup_index
    return r


def pairs(rules, classes, ids):
    # {first glyph: [(class of the second glyph, lookups to run on the second)]}
    # where `classes` is the glyphs of each class, counted from 1.
    #
    # format 2 keeps a list of rules per class of first glyph. every first
    # glyph gets a class to itself, so the shaper finds a glyph's rules by
    # looking the glyph up, however many glyphs have rules.
    table = ot.ContextSubst()
    table.Format = 2
    table.Coverage = builder.buildCoverage(list(rules), ids)
    table.ClassDef = ot.ClassDef()
    table.ClassDef.classDefs = {glyph: n for n, glyphs in enumerate(classes, 1) for glyph in glyphs}
    table.SubClassSet = [None] * (len(classes) + 1)
    for first, seconds in rules.items():
        table.ClassDef.classDefs[first] = len(table.SubClassSet)
        rule_set = ot.SubClassSet()
        rule_set.SubClassRule = []
        for second, lookups in seconds:
            rule = ot.SubClassRule()
            rule.Class, rule.GlyphCount = [second], 2
            rule.SubstLookupRecord, rule.SubstCount = [record(1, index) for index in lookups], len(lookups)
            rule_set.SubClassRule.append(rule)
        rule_set.SubClassRuleCount = len(rule_set.SubClassRule)
        table.SubClassSet.append(rule_set)
    table.SubClassSetCount = len(table.SubClassSet)
    return table


def runs(firsts, rest, longest, lookup_index, ids):
    # a glyph of `firsts` and the glyphs of `rest` after it, up to `longest` of
    # them: the lookup is run at every position but the last, in order, each
    # seeing what the one before it did. the longest run is tried first.
    table = ot.ContextSubst()
    table.Format = 2
    table.Coverage = builder.buildCoverage(firsts, ids)
    table.ClassDef = ot.ClassDef()
    table.ClassDef.classDefs = dict.fromkeys(rest, 1) | dict.fromkeys(firsts, 2)
    rule_set = ot.SubClassSet()
    rule_set.SubClassRule = []
    for length in range(longest, 0, -1):
        rule = ot.SubClassRule()
        rule.Class, rule.GlyphCount = [1] * length, length + 1
        rule.SubstLookupRecord, rule.SubstCount = [record(i, lookup_index) for i in range(length)], length
        rule_set.SubClassRule.append(rule)
    rule_set.SubClassRuleCount = longest
    table.SubClassSet, table.SubClassSetCount = [None, None, rule_set], 3
    return table


def after_each(rules, classes, ids):
    # the same rules the other way round, for comparison: {first glyph:
    # [(class of the second glyph, lookup)]} keyed on the second glyph, with
    # the first as its context. one pass does a whole word, but the rules for
    # a second glyph are a list the shaper has to try one by one. returns one
    # subtable per class.
    tables = []
    for n, glyphs in enumerate(classes, 1):
        table = ot.ChainContextSubst()
        table.Format = 2
        table.Coverage = builder.buildCoverage(glyphs, ids)
        table.InputClassDef, table.BacktrackClassDef, table.LookAheadClassDef = ot.ClassDef(), ot.ClassDef(), ot.ClassDef()
        table.InputClassDef.classDefs = dict.fromkeys(glyphs, 1)
        table.BacktrackClassDef.classDefs, table.LookAheadClassDef.classDefs = {}, {}
        rule_set = ot.ChainSubClassSet()
        rule_set.ChainSubClassRule = []
        for first, seconds in rules.items():
            for second, lookups in seconds:
                if second == n:
                    rule = ot.ChainSubClassRule()
                    rule.Backtrack = [table.BacktrackClassDef.classDefs.setdefault(first, len(table.BacktrackClassDef.classDefs) + 1)]
                    rule.Input, rule.LookAhead = [], []
                    rule.BacktrackGlyphCount, rule.InputGlyphCount, rule.LookAheadGlyphCount = 1, 1, 0
                    rule.SubstLookupRecord, rule.SubstCount = [record(0, index) for index in lookups], len(lookups)
                    rule_set.ChainSubClassRule.append(rule)
        rule_set.ChainSubClassRuleCount = len(rule_set.ChainSubClassRule)
        table.ChainSubClassSet, table.ChainSubClassSetCount = [None, rule_set], 2
        tables.append(table)
    return tables


def chain(before, glyphs, after, ids, lookup_index=None):
    # one rule: `glyphs` with `before` on the left (nearest first) and `after`
    # on the right. without a lookup it changes nothing, and stops later
    # rules of the same lookup from applying here.
    table = ot.ChainContextSubst()
    table.Format = 3
    table.BacktrackCoverage = [builder.buildCoverage(g, ids) for g in before]
    table.InputCoverage = [builder.buildCoverage(glyphs, ids)]
    table.LookAheadCoverage = [builder.buildCoverage(g, ids) for g in after]
    table.SubstLookupRecord = [] if lookup_index is None else [record(0, lookup_index)]
    table.BacktrackGlyphCount, table.InputGlyphCount = len(before), 1
    table.LookAheadGlyphCount, table.SubstCount = len(after), len(table.SubstLookupRecord)
    return table


def backwards(before, mapping, after, ids):
    # the one gsub rule that runs from the end of the text to the start:
    # {glyph: glyph} with `before` on the left (nearest first) and `after` on
    # the right, which has already been through this lookup.
    if len(mapping) > 20000:
        return [table for part in parts(mapping, 20000) for table in backwards(before, part, after, ids)]
    return [backwards_table(before, mapping, after, ids)]


def backwards_table(before, mapping, after, ids):
    table = ot.ReverseChainSingleSubst()
    table.Format = 1
    table.Coverage = builder.buildCoverage(mapping, ids)
    table.Substitute = [mapping[g] for g in table.Coverage.glyphs]
    table.BacktrackCoverage = [builder.buildCoverage(g, ids) for g in before]
    table.LookAheadCoverage = [builder.buildCoverage(g, ids) for g in after]
    table.GlyphCount, table.BacktrackGlyphCount = len(mapping), len(before)
    table.LookAheadGlyphCount = len(after)
    return table
