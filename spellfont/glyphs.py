"""Underlined copies of letters, positioned exactly like the originals.

A corrected word is displayed with glyphs named `<letter>.spell`. Each is a
composite of the original letter (so its outline and hinting are reused) and
one shared bar glyph stretched to the letter's advance width. The copies are
then added wherever the original appears in GPOS and GDEF, so kerning and
mark attachment inside a corrected word match stock Inter.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass

from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import _g_l_y_f

BAR_GLYPH = "_spell.bar"
BAR_UNIT = 4096  # bar glyph width; always scaled down, so the scale fits F2Dot14


@dataclass(frozen=True)
class Underline:
    """Underline geometry in font units (Inter has 2048 units per em)."""

    top: int = -210
    thickness: int = 100
    overlap: int = 12  # how far the bar reaches past each side of the letter


def add_underlined_variants(font: TTFont, variants: dict[str, str], style: Underline) -> None:
    """Add `variants` (new glyph name -> base glyph name) to the font."""
    glyf, hmtx = font["glyf"], font["hmtx"]
    order = font.getGlyphOrder()

    pen = TTGlyphPen(None)
    bottom = style.top - style.thickness
    pen.moveTo((0, bottom))  # clockwise, like every other outer contour
    pen.lineTo((0, style.top))
    pen.lineTo((BAR_UNIT, style.top))
    pen.lineTo((BAR_UNIT, bottom))
    pen.closePath()
    _add_glyph(font, BAR_GLYPH, pen.glyph(), BAR_UNIT)

    glyph_set = font.getGlyphSet()
    for name in sorted(variants, key=lambda n: order.index(variants[n])):
        base = variants[name]
        advance = hmtx[base][0]
        stretch = (advance + 2 * style.overlap) / BAR_UNIT
        pen = TTGlyphPen(glyph_set)
        pen.addComponent(base, (1, 0, 0, 1, 0, 0))
        pen.addComponent(BAR_GLYPH, (stretch, 0, 0, 1, -style.overlap, 0))
        glyph = pen.glyph()
        glyph.components[0].flags |= _g_l_y_f.USE_MY_METRICS | _g_l_y_f.OVERLAP_COMPOUND
        _add_glyph(font, name, glyph, advance)

    _clone_in_gdef(font, variants)
    _clone_in_gpos(font, variants)


def _add_glyph(font: TTFont, name: str, glyph, advance: int) -> None:
    if name in font.getGlyphOrder():
        raise ValueError(f"glyph {name!r} already exists")
    glyf = font["glyf"]
    glyf[name] = glyph
    order = font.getGlyphOrder()
    if name not in order:
        order.append(name)
    font.setGlyphOrder(order)  # also drops the cached name -> ID map
    glyph.recalcBounds(glyf)
    font["hmtx"][name] = (advance, getattr(glyph, "xMin", 0))


def _clone_in_gdef(font: TTFont, variants: dict[str, str]) -> None:
    if "GDEF" not in font:
        return
    class_def = font["GDEF"].table.GlyphClassDef
    if class_def is None:
        return
    for name, base in variants.items():
        if base in class_def.classDefs:
            class_def.classDefs[name] = class_def.classDefs[base]


def _clone_in_gpos(font: TTFont, variants: dict[str, str]) -> None:
    """Give each variant every positioning rule its base glyph has.

    New glyphs have the highest glyph IDs, so appending them (in glyph
    order) keeps Coverage tables and the arrays indexed by them sorted.
    """
    if "GPOS" not in font:
        return
    order = font.getGlyphOrder()
    clones = sorted(variants.items(), key=lambda item: order.index(item[0]))

    for lookup in font["GPOS"].table.LookupList.Lookup:
        for subtable in lookup.SubTable:
            subtable = getattr(subtable, "ExtSubTable", subtable)
            kind = type(subtable).__name__

            if kind == "SinglePos":
                glyphs = subtable.Coverage.glyphs
                for name, base in clones:
                    if base in glyphs:
                        if subtable.Format == 2:
                            subtable.Value.append(copy.deepcopy(subtable.Value[glyphs.index(base)]))
                        glyphs.append(name)

            elif kind == "PairPos" and subtable.Format == 1:
                for pair_set in subtable.PairSet:
                    records = pair_set.PairValueRecord
                    by_second = {record.SecondGlyph: record for record in records}
                    for name, base in clones:
                        if base in by_second:
                            record = copy.deepcopy(by_second[base])
                            record.SecondGlyph = name
                            records.append(record)
                glyphs = subtable.Coverage.glyphs
                for name, base in clones:
                    if base in glyphs:
                        subtable.PairSet.append(copy.deepcopy(subtable.PairSet[glyphs.index(base)]))
                        glyphs.append(name)

            elif kind == "PairPos" and subtable.Format == 2:
                glyphs = subtable.Coverage.glyphs
                for name, base in clones:
                    if base in glyphs:
                        glyphs.append(name)
                    for class_def in (subtable.ClassDef1, subtable.ClassDef2):
                        if base in class_def.classDefs:
                            class_def.classDefs[name] = class_def.classDefs[base]

            elif kind == "MarkBasePos":
                glyphs = subtable.BaseCoverage.glyphs
                records = subtable.BaseArray.BaseRecord
                for name, base in clones:
                    if base in glyphs:
                        records.append(copy.deepcopy(records[glyphs.index(base)]))
                        glyphs.append(name)

            elif kind in ("MarkMarkPos", "CursivePos", "MarkLigPos"):
                coverages = [
                    getattr(subtable, attr).glyphs
                    for attr in ("Mark1Coverage", "Mark2Coverage", "Coverage", "MarkCoverage", "LigatureCoverage")
                    if getattr(subtable, attr, None) is not None
                ]
                if any(base in glyphs for glyphs in coverages for base in variants.values()):
                    raise NotImplementedError(f"{kind} involves a letter that needs an underlined variant")

            else:
                raise NotImplementedError(f"GPOS subtable {kind} format {getattr(subtable, 'Format', '?')}")
