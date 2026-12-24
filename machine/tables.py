# gsub subtables, built directly.
#
# main writes feature code and lets fonttools compile it. here the tables are
# made by hand, because which format a rule ends up in decides how the shaper
# finds it: by looking the glyph up, or by trying rules one after another.

from fontTools.otlLib import builder
from fontTools.ttLib.tables import otTables as ot

lookup = builder.buildLookup
single = builder.buildSingleSubstSubtable  # {glyph: glyph}
multiple = builder.buildMultipleSubstSubtable  # {glyph: [glyphs]}
ligature = builder.buildLigatureSubstSubtable  # {(glyphs): glyph}


def record(position, lookup_index):
    r = ot.SubstLookupRecord()
    r.SequenceIndex, r.LookupListIndex = position, lookup_index
    return r


def pairs(rules, ids):
    # {first glyph: [(second glyph, lookup to run on the second)]}.
    # format 1 keeps the rules in a list per first glyph, so the shaper finds
    # a glyph's rules by looking it up, however many glyphs have rules.
    table = ot.ContextSubst()
    table.Format = 1
    firsts = sorted(rules, key=ids.__getitem__)
    table.Coverage = builder.buildCoverage(firsts, ids)
    table.SubRuleSet = []
    for first in firsts:
        rule_set = ot.SubRuleSet()
        rule_set.SubRule = []
        for second, lookup_index in rules[first]:
            rule = ot.SubRule()
            rule.Input, rule.GlyphCount = [second], 2
            rule.SubstLookupRecord, rule.SubstCount = [record(1, lookup_index)], 1
            rule_set.SubRule.append(rule)
        rule_set.SubRuleCount = len(rule_set.SubRule)
        table.SubRuleSet.append(rule_set)
    table.SubRuleSetCount = len(firsts)
    return table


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
    table = ot.ReverseChainSingleSubst()
    table.Format = 1
    table.Coverage = builder.buildCoverage(mapping, ids)
    table.Substitute = [mapping[g] for g in table.Coverage.glyphs]
    table.BacktrackCoverage = [builder.buildCoverage(g, ids) for g in before]
    table.LookAheadCoverage = [builder.buildCoverage(g, ids) for g in after]
    table.GlyphCount, table.BacktrackGlyphCount = len(mapping), len(before)
    table.LookAheadGlyphCount = len(after)
    return table
