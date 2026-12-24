# the font file itself: what was added, and that inter is otherwise untouched

import io

import pytest
from fontTools.ttLib import TTFont

from build import build_font
from conftest import compiled
from rules import END, SUFFIX
from underline import BAR, OVERLAP, THICKNESS, TOP


@pytest.fixture(scope="module")
def font(font_bytes):
    return TTFont(io.BytesIO(font_bytes))


@pytest.fixture(scope="module")
def stock(inter_bytes):
    return TTFont(io.BytesIO(inter_bytes))


def test_build_is_reproducible(words, font_bytes):
    assert compiled(build_font(words)[0]) == font_bytes


def test_family_is_named_self_spellcheck(font):
    name = font["name"].getDebugName
    assert name(1) == "Self Spellcheck"
    assert name(6) == "SelfSpellcheck-Regular"
    assert not any("Inter" in name(i) for i in (1, 3, 4, 6))
    assert "Based on Inter 4.1" in name(10)


def test_inter_copyright_trademark_and_license_are_kept(font, stock):
    for name_id in (0, 7, 13, 14):
        assert font["name"].getDebugName(name_id) == stock["name"].getDebugName(name_id)
    assert font["name"].getDebugName(0) == "Copyright 2016 The Inter Project Authors"
    assert "SIL Open Font License" in font["name"].getDebugName(13)


def test_inter_glyphs_and_metrics_are_untouched(font, stock):
    assert font.getBestCmap() == stock.getBestCmap()
    for glyph in stock.getGlyphOrder():
        assert font["glyf"][glyph] == stock["glyf"][glyph], glyph
        assert font["hmtx"][glyph] == stock["hmtx"][glyph], glyph
    for tag in ("fpgm", "prep", "cvt ", "gasp"):
        assert font.getTableData(tag) == stock.getTableData(tag), tag
    # the glyph count grows, and so does the longest context a rule looks at
    for tag, grows in (("hhea", "numberOfHMetrics"), ("OS/2", "usMaxContext")):
        for field, value in vars(stock[tag]).items():
            if field == grows:
                assert getattr(font[tag], field) >= value
            elif field != "panose":
                assert getattr(font[tag], field) == value, field


def test_inter_features_keep_their_lookups(font, stock):
    def features(f):
        return [(r.FeatureTag, [i for i in r.Feature.LookupListIndex if i < 90]) for r in f["GSUB"].table.FeatureList.FeatureRecord]

    assert len(stock["GSUB"].table.LookupList.Lookup) == 90
    assert features(font) == features(stock)


def test_every_script_and_language_runs_the_new_lookups(font):
    gsub = font["GSUB"].table
    new = set(range(90, len(gsub.LookupList.Lookup)))
    for script in gsub.ScriptList.ScriptRecord:
        for system in [script.Script.DefaultLangSys] + [r.LangSys for r in script.Script.LangSysRecord]:
            reached = {i for f in system.FeatureIndex for i in gsub.FeatureList.FeatureRecord[f].Feature.LookupListIndex}
            assert reached & new, script.ScriptTag


def test_only_the_bar_underlined_copies_and_word_ends_are_added(font, stock):
    added = font.getGlyphOrder()[len(stock.getGlyphOrder()) :]
    assert added[0] == BAR
    assert all(name.removesuffix(SUFFIX).removesuffix(END) in stock.getGlyphOrder() for name in added[1:])


def test_a_word_end_is_the_letter_and_nothing_else(font):
    ends = [name for name in font.getGlyphOrder() if name.endswith(END)]
    assert "h.spellend" in ends and "H.spellend" in ends
    for name in ends:
        original = name.removesuffix(END)
        assert [c.glyphName for c in font["glyf"][name].components] == [original]
        assert font["hmtx"][name] == font["hmtx"][original]


def test_a_copy_is_the_letter_plus_a_bar_as_wide_as_its_advance(font):
    for name in font.getGlyphOrder():
        if not name.endswith(SUFFIX):
            continue
        original = name.removesuffix(SUFFIX)
        glyph = font["glyf"][name]
        advance = font["hmtx"][original][0]
        assert [c.glyphName for c in glyph.components] == [original, BAR]
        assert font["hmtx"][name][0] == advance
        assert glyph.xMin <= -OVERLAP + 1  # a j reaches further left on its own
        assert glyph.xMax >= advance + OVERLAP - 1
        assert glyph.yMin <= TOP - THICKNESS


def test_underline_off_adds_only_word_ends(words, stock):
    font, _ = build_font(words, underline=False)
    added = font.getGlyphOrder()[len(stock.getGlyphOrder()) :]
    assert added and all(name.endswith(END) for name in added)
