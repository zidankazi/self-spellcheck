"""Tests of the generator and of the font file it produces."""

from __future__ import annotations

import io

import pytest
from fontTools.ttLib import TTFont

from spellfont.build import build_font
from spellfont.glyphs import BAR_GLYPH, Underline
from spellfont.rules import VARIANT_SUFFIX, Slot, align, read_pairs


def _compiled(font) -> bytes:
    stream = io.BytesIO()
    font.save(stream)
    return stream.getvalue()


@pytest.fixture(scope="module")
def font(font_bytes) -> TTFont:
    return TTFont(io.BytesIO(font_bytes))


@pytest.fixture(scope="module")
def inter(stock_bytes) -> TTFont:
    return TTFont(io.BytesIO(stock_bytes))


def test_same_length_alignment_is_one_to_one():
    assert align("teh", "the") == (Slot("t", "t"), Slot("e", "h"), Slot("h", "e"))


def test_doubled_letter_merges_with_its_twin():
    slots = align("tommorrow", "tomorrow")
    assert [(s.typed, s.shown) for s in slots if s.typed != s.shown] == [("mm", "m")]
    assert "".join(s.typed for s in slots) == "tommorrow"
    assert "".join(s.shown for s in slots) == "tomorrow"


def test_dropped_double_letter_is_emitted_by_its_twin():
    slots = align("tomorow", "tomorrow")
    assert [(s.typed, s.shown) for s in slots if s.typed != s.shown] == [("r", "rr")]


def test_other_gaps_go_with_the_letter_before():
    assert [(s.typed, s.shown) for s in align("wich", "which")] == [("w", "wh"), ("i", "i"), ("c", "c"), ("h", "h")]
    assert [(s.typed, s.shown) for s in align("untill", "until")][-1] == ("ll", "l")
    assert [(s.typed, s.shown) for s in align("alot", "lot")][0] == ("al", "l")


@pytest.mark.parametrize(
    "rows,message",
    [
        ("teh,the\nteh,ten\n", "more than once"),
        ("the,the\n", "equals its correction"),
        ("Teh,the\n", "lowercase a-z"),
        ("te-h,the\n", "lowercase a-z"),
        ("teh,the\nthe,teh\n", "itself a misspelling"),
    ],
)
def test_bad_word_lists_are_rejected(tmp_path, rows, message):
    path = tmp_path / "words.csv"
    path.write_text("misspelling,correction\n" + rows)
    with pytest.raises(ValueError, match=message):
        read_pairs(path)


def test_build_is_reproducible(pairs, font_bytes):
    assert _compiled(build_font(pairs)[0]) == font_bytes


def test_family_is_named_self_spellcheck(font):
    name = font["name"]
    assert name.getDebugName(1) == "Self Spellcheck"
    assert name.getDebugName(4) == "Self Spellcheck Regular"
    assert name.getDebugName(6) == "SelfSpellcheck-Regular"
    for name_id in (1, 3, 4, 6):
        assert "Inter" not in name.getDebugName(name_id)
    assert "Based on Inter 4.1" in name.getDebugName(10)


def test_inter_copyright_and_license_are_kept(font, inter):
    for name_id in (0, 7, 13, 14):
        assert font["name"].getDebugName(name_id) == inter["name"].getDebugName(name_id)
    assert font["name"].getDebugName(0) == "Copyright 2016 The Inter Project Authors"
    assert "SIL Open Font License" in font["name"].getDebugName(13)


def test_inter_glyphs_and_character_map_are_untouched(font, inter):
    assert font.getBestCmap() == inter.getBestCmap()
    order = inter.getGlyphOrder()
    assert font.getGlyphOrder()[: len(order)] == order
    for glyph in order:
        assert font["glyf"][glyph] == inter["glyf"][glyph], glyph
        assert font["hmtx"][glyph] == inter["hmtx"][glyph], glyph
    for tag in ("fpgm", "prep", "cvt ", "gasp", "OS/2"):
        assert font.getTableData(tag) == inter.getTableData(tag), tag
    # Line metrics and extents are Inter's; only the glyph count grows.
    for field, value in vars(inter["hhea"]).items():
        if field != "numberOfHMetrics":
            assert getattr(font["hhea"], field) == value, field


def test_only_underlined_variants_are_added(font, inter):
    added = font.getGlyphOrder()[len(inter.getGlyphOrder()) :]
    assert added[0] == BAR_GLYPH
    assert all(name.endswith(VARIANT_SUFFIX) for name in added[1:])
    assert all(name.removesuffix(VARIANT_SUFFIX) in inter.getGlyphOrder() for name in added[1:])


def test_variant_is_the_letter_plus_a_bar_as_wide_as_its_advance(font):
    style = Underline()
    glyf = font["glyf"]
    for name in font.getGlyphOrder():
        if not name.endswith(VARIANT_SUFFIX):
            continue
        base = name.removesuffix(VARIANT_SUFFIX)
        glyph = glyf[name]
        assert [c.glyphName for c in glyph.components] == [base, BAR_GLYPH]
        advance = font["hmtx"][base][0]
        assert font["hmtx"][name][0] == advance
        assert glyph.xMin == pytest.approx(-style.overlap, abs=1)
        assert glyph.xMax == pytest.approx(advance + style.overlap, abs=1)
        assert glyph.yMin <= style.top - style.thickness


def test_underline_off_adds_no_glyphs(pairs, inter):
    plain_font, code = build_font(pairs, underline=False)
    assert code.variants == {}
    assert plain_font.getGlyphOrder() == inter.getGlyphOrder()


def test_inter_features_are_all_still_there(font, inter):
    def features(f):
        table = f["GSUB"].table
        return [
            (r.FeatureTag, [i for i in r.Feature.LookupListIndex if i < 90])
            for r in table.FeatureList.FeatureRecord
        ]

    assert len(inter["GSUB"].table.LookupList.Lookup) == 90
    assert features(font) == features(inter)
