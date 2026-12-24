# the glyphs the rules need: underlined copies of letters, for words the font
# has corrected, and end-of-word letters.
#
# each copy is a composite: the original letter (so its outline and hinting
# are reused) plus one shared bar stretched to the letter's advance width.

import copy

from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables import _g_l_y_f

# font units, 2048 to the em
TOP = -210
THICKNESS = 70
OVERLAP = 12  # the bar reaches this far past the letter so neighbours join up

BAR = "_spell.bar"
BAR_WIDTH = 4096  # only ever scaled down. a component scale has to stay under 2.


def add_glyph(font, name, glyph, advance):
    font["glyf"][name] = glyph
    font.setGlyphOrder(font.getGlyphOrder())  # drops the cached name -> id map
    glyph.recalcBounds(font["glyf"])
    font["hmtx"][name] = (advance, glyph.xMin)


def add_underlined(font, copies):
    pen = TTGlyphPen(None)
    pen.moveTo((0, TOP - THICKNESS))  # clockwise, like inter's outer contours
    pen.lineTo((0, TOP))
    pen.lineTo((BAR_WIDTH, TOP))
    pen.lineTo((BAR_WIDTH, TOP - THICKNESS))
    pen.closePath()
    add_glyph(font, BAR, pen.glyph(), BAR_WIDTH)

    order = font.getGlyphOrder()
    copies = dict(sorted(copies.items(), key=lambda item: order.index(item[1])))
    for name, original in copies.items():
        advance = font["hmtx"][original][0]
        pen = TTGlyphPen(font.getGlyphSet())
        pen.addComponent(original, (1, 0, 0, 1, 0, 0))
        pen.addComponent(BAR, ((advance + 2 * OVERLAP) / BAR_WIDTH, 0, 0, 1, -OVERLAP, 0))
        glyph = pen.glyph()
        glyph.components[0].flags |= _g_l_y_f.USE_MY_METRICS | _g_l_y_f.OVERLAP_COMPOUND
        add_glyph(font, name, glyph, advance)

    classes = font["GDEF"].table.GlyphClassDef.classDefs
    for name, original in copies.items():
        if original in classes:  # inter leaves a few letters, like j, unclassed
            classes[name] = classes[original]
    position_like_originals(font, copies)


def position_like_originals(font, copies):
    # give each copy every gpos rule its original has, so kerning and accent
    # placement in a corrected word match stock inter. the copies have the
    # highest glyph ids, so appending keeps coverage tables and the arrays
    # that run parallel to them sorted.
    for lookup in font["GPOS"].table.LookupList.Lookup:
        for subtable in lookup.SubTable:
            subtable = getattr(subtable, "ExtSubTable", subtable)
            kind = type(subtable).__name__

            if kind == "SinglePos":  # one shared value (format 1)
                covered = subtable.Coverage.glyphs
                covered += [name for name, original in copies.items() if original in covered]

            elif kind == "PairPos" and subtable.Format == 1:  # glyph pairs
                for pair_set in subtable.PairSet:
                    seconds = {record.SecondGlyph: record for record in pair_set.PairValueRecord}
                    for name, original in copies.items():
                        if original in seconds:
                            record = copy.deepcopy(seconds[original])
                            record.SecondGlyph = name
                            pair_set.PairValueRecord.append(record)
                firsts = subtable.Coverage.glyphs
                for name, original in copies.items():
                    if original in firsts:
                        subtable.PairSet.append(copy.deepcopy(subtable.PairSet[firsts.index(original)]))
                        firsts.append(name)

            elif kind == "PairPos":  # class pairs
                covered = subtable.Coverage.glyphs
                for name, original in copies.items():
                    if original in covered:
                        covered.append(name)
                    for classes in (subtable.ClassDef1.classDefs, subtable.ClassDef2.classDefs):
                        if original in classes:
                            classes[name] = classes[original]

            elif kind == "MarkBasePos":  # accents on a base letter
                bases = subtable.BaseCoverage.glyphs
                for name, original in copies.items():
                    if original in bases:
                        anchors = subtable.BaseArray.BaseRecord[bases.index(original)]
                        subtable.BaseArray.BaseRecord.append(copy.deepcopy(anchors))
                        bases.append(name)


def add_ends(font, ends):
    # the end-of-word glyphs. they only exist while the rules run and are
    # never drawn, so a bare copy of the letter is enough.
    classes = font["GDEF"].table.GlyphClassDef.classDefs
    for name, original in ends.items():
        pen = TTGlyphPen(font.getGlyphSet())
        pen.addComponent(original, (1, 0, 0, 1, 0, 0))
        glyph = pen.glyph()
        glyph.components[0].flags |= _g_l_y_f.USE_MY_METRICS
        add_glyph(font, name, glyph, font["hmtx"][original][0])
        if original in classes:
            classes[name] = classes[original]
