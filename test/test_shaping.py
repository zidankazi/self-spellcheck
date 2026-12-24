"""Shaping tests: what HarfBuzz displays for a given typed string.

The main tool is one comparison. A string containing misspellings, shaped
with Self Spellcheck, must give the same glyphs, advances and offsets as the
correctly spelled string shaped with stock Inter (apart from the corrected
letters being their underlined variants). That covers the substitution, the
kerning inside and around a corrected word, and Inter's own features.
"""

from __future__ import annotations

import pytest

from spellfont.rules import CASES, VARIANT_SUFFIX, apply_case

from conftest import plain, without_clusters

WORDS = [
    ("teh", "the"),
    ("recieve", "receive"),
    ("seperate", "separate"),
    ("definately", "definitely"),
    ("tommorow", "tomorrow"),
    ("tommorrow", "tomorrow"),
    ("tomorow", "tomorrow"),
]
CASED = [(apply_case(w, c), apply_case(r, c)) for w, r in WORDS for c in CASES]


def test_word_list_is_the_one_under_test(pairs):
    assert pairs == WORDS


@pytest.mark.parametrize("wrong,right", CASED)
def test_word_is_displayed_corrected(ours, stock, wrong, right):
    shaped = ours.shape(wrong)
    assert all(g.name.endswith(VARIANT_SUFFIX) for g in shaped), "every letter underlined"
    assert without_clusters(plain(shaped)) == without_clusters(stock.shape(right))


@pytest.mark.parametrize("wrong,right", [p for p in CASED if len(p[0]) == len(p[1])])
def test_same_length_words_keep_one_glyph_per_character(ours, wrong, right):
    assert [g.cluster for g in ours.shape(wrong)] == list(range(len(wrong)))


@pytest.mark.parametrize(
    "typed,clusters",
    [
        # 9 characters, 8 glyphs: "mm" shares one "m", the rest are 1:1.
        ("tommorrow", [0, 1, 2, 4, 5, 6, 7, 8]),
        # 7 characters, 8 glyphs: the single "r" shows as "rr".
        ("tomorow", [0, 1, 2, 3, 4, 4, 5, 6]),
    ],
)
def test_length_changing_words_only_merge_at_the_edit(ours, typed, clusters):
    assert [g.cluster for g in ours.shape(typed)] == clusters


@pytest.mark.parametrize("wrong,right", CASED)
def test_underline_can_be_switched_off(ours_plain, stock, wrong, right):
    assert without_clusters(ours_plain.shape(wrong)) == without_clusters(stock.shape(right))


# --- whole words only -------------------------------------------------------

UNCHANGED = [
    # longer words that merely contain a misspelling
    "tehran", "Tehran", "TEHRAN", "xteh", "Xteh", "XTEH", "tehs", "ateh", "tehteh",
    "recieved", "recieves", "unseperated", "seperately", "tommorows",
    # mixed case is not one of the three supported casings
    "tEh", "teH", "TEh", "tEH", "TeH", "rEcieve", "RECIEVe",
    # digits and underscore continue a word (identifiers, codes)
    "teh2", "2teh", "teh_", "_teh", "teh_x", "x_teh", "teh1teh",
    # accented and non-Latin letters continue a word
    "tehé", "éteh", "tehñ", "ßteh", "tehλ", "λteh", "tehя", "яteh",
    # ... including when the accent is typed as a combining mark
    "teh\u0301", "e\u0301teh", "teh\u0308",
    # letter + apostrophe before the match: one longer word (l'..., o'...)
    "l'teh", "l\u2019teh", "o'teh", "L'TEH",
    # correctly spelled words
    "the", "The", "THE", "receive", "separate", "definitely", "tomorrow",
    "Tomorrow", "TOMORROW", "then", "tea", "he", "eh",
]


@pytest.mark.parametrize("text", UNCHANGED)
def test_not_a_whole_word_match_is_left_alone(ours, stock, text):
    assert ours.shape(text) == stock.shape(text)


CORRECTED_IN_CONTEXT = [
    # the font may be handed a word with or without its neighbouring spaces
    ("teh", "the"), (" teh", " the"), ("teh ", "the "), (" teh ", " the "),
    ("teh teh", "the the"), ("teh\tteh", "the\tthe"),
    # punctuation and symbols are boundaries
    ("teh.", "the."), ("teh,", "the,"), ("teh!", "the!"), ("teh?", "the?"),
    ("teh:", "the:"), ("teh;", "the;"), ("(teh)", "(the)"), ("[teh]", "[the]"),
    ('"teh"', '"the"'), ("\u201cteh\u201d", "\u201cthe\u201d"), ("teh/teh", "the/the"),
    ("\u2026teh", "\u2026the"), ("teh\u2014teh", "the\u2014the"), ("teh&teh", "the&the"),
    ("*teh*", "*the*"), ("teh=teh", "the=the"),
    # hyphen: the parts of a compound are words
    ("teh-teh", "the-the"), ("well-teh", "well-the"), ("teh-", "the-"), ("-teh", "-the"),
    ("seperate-but-equal", "separate-but-equal"),
    # apostrophe after the word, or as a quote mark before it, is a boundary
    ("teh's", "the's"), ("teh\u2019s", "the\u2019s"), ("tommorow's", "tomorrow's"),
    ("'teh'", "'the'"), ("\u2018teh\u2019", "\u2018the\u2019"), ("teh'", "the'"),
    ("'teh", "'the"), (" 'teh", " 'the"),
    # a digit or symbol that is not part of the word
    ("teh 2", "the 2"), ("2 teh", "2 the"), ("$teh", "$the"),
    # uppercase next to Inter's case-sensitive punctuation
    ("(TEH)", "(THE)"), ("TEH-TEH", "THE-THE"), ("[TEH]", "[THE]"), ("TEH:", "THE:"),
    ("A-TEH", "A-THE"), ("@TEH", "@THE"), ("Teh-", "The-"),
    # sentences
    ("I will recieve teh package tommorow.", "I will receive the package tomorrow."),
    ("Teh files are definately seperate.", "The files are definitely separate."),
    ("TEH QUICK FOX. Recieve it!", "THE QUICK FOX. Receive it!"),
    ("Its teh Tehran office, definately.", "Its the Tehran office, definitely."),
]


@pytest.mark.parametrize("typed,displayed", CORRECTED_IN_CONTEXT)
def test_corrected_in_context_matches_stock_inter(ours, stock, typed, displayed):
    assert plain(ours.shape(typed)) == stock.shape(displayed)


@pytest.mark.parametrize("typed,displayed", CORRECTED_IN_CONTEXT)
def test_only_corrected_words_are_underlined(ours, typed, displayed):
    shaped = ours.shape(typed)
    for index, char in enumerate(typed):
        glyphs = [g for g in shaped if g.cluster == index]
        if not glyphs:
            continue
        in_word = _is_inside_changed_word(typed, displayed, index)
        assert all(g.name.endswith(VARIANT_SUFFIX) == in_word for g in glyphs), (index, char)


def _is_inside_changed_word(typed: str, displayed: str, index: int) -> bool:
    """True if typed[index] belongs to a word that differs in `displayed`."""
    if not typed[index].isalpha():
        return False
    start = index
    while start and typed[start - 1].isalpha():
        start -= 1
    end = index
    while end < len(typed) and typed[end].isalpha():
        end += 1
    return typed[start:end] != displayed[start:end]


def test_typing_tehran_letter_by_letter(ours):
    """A word is corrected as soon as it stands alone, then un-corrected.

    This is inherent: after "teh" the font cannot know an "r" is coming.
    """
    displayed = []
    for length in range(1, len("tehran") + 1):
        names = [n.removesuffix(VARIANT_SUFFIX) for n in ours.names("tehran"[:length])]
        displayed.append("".join(names))
    assert displayed == ["t", "te", "the", "tehr", "tehra", "tehran"]
    assert all(n.endswith(VARIANT_SUFFIX) for n in ours.names("teh"))
    assert not any(n.endswith(VARIANT_SUFFIX) for n in ours.names("tehr"))


# --- ordinary text is stock Inter ---------------------------------------------

ORDINARY = [
    "The quick brown fox jumps over the lazy dog.",
    "Sphinx of black quartz, judge my vow!",
    "AVATAR To: Wolf (Type) T. Yes, P. J. F.A.Q. \u201cWay\u201d",
    "3 x 4 = 12, 10:30, 1/2, 2x speed, 0xFF, 1,000.50 -> => <- <-> --> ==>",
    "(A-B) [C:D] {E@F} a-b c@d H\u2013I \u00bfQu\u00e9? \u00a1HOLA!",
    "na\u00efve caf\u00e9 fa\u00e7ade \u00c5ngstr\u00f6m \u0141\u00f3d\u017a \u0130stanbul fi fl ffi",
    "e\u0301 a\u0308 o\u0302\u0301 i\u0301 j\u0301 A\u030a",
    "\u0421\u044a\u0435\u0448\u044c \u0436\u0435 \u0435\u0449\u0451 \u044d\u0442\u0438\u0445 \u043c\u044f\u0433\u043a\u0438\u0445",
    "\u039e\u03b5\u03c3\u03ba\u03b5\u03c0\u03ac\u03b6\u03c9 \u03c4\u03b7\u03bd \u03c8\u03c5\u03c7\u03bf\u03c6\u03b8\u03cc\u03c1\u03b1",
    "the receive separate definitely tomorrow THE Receive",
    "other there ether tether theme them hte reciept",
    "x_teh teh_x tehran's Tehran. recieved, unseperate",
]
FEATURE_SETS = [
    {},
    {"kern": False},
    {"calt": False},
    {"liga": False, "calt": False, "kern": False},
    {"ss01": True},
    {"ss02": True},
    {"cv11": True, "cv05": True},
    {"tnum": True, "zero": True},
    {"case": True},
    {"frac": True},
    {"dlig": True},
    {"sups": True},
]


@pytest.mark.parametrize("features", FEATURE_SETS, ids=lambda f: ",".join(f) or "default")
@pytest.mark.parametrize("text", ORDINARY)
def test_ordinary_text_shapes_like_stock_inter(ours, stock, text, features):
    assert ours.shape(text, features) == stock.shape(text, features)


def test_every_character_alone_shapes_like_stock_inter(ours, stock, stock_bytes):
    from fontTools.ttLib import TTFont
    import io

    cmap = TTFont(io.BytesIO(stock_bytes)).getBestCmap()
    for codepoint in cmap:
        char = chr(codepoint)
        assert ours.shape(char) == stock.shape(char), hex(codepoint)
        assert ours.shape(f"a{char}b") == stock.shape(f"a{char}b"), hex(codepoint)


def test_turning_calt_off_turns_correction_off(ours, stock):
    assert ours.shape("teh recieve", {"calt": False}) == stock.shape("teh recieve", {"calt": False})


@pytest.mark.parametrize("features", [{"kern": False}, {"tnum": True}, {"case": True}, {"ss02": True}])
def test_correction_survives_unrelated_features(ours, stock, features):
    typed, displayed = "(TEH) teh 10:30 recieve", "(THE) the 10:30 receive"
    assert plain(ours.shape(typed, features)) == stock.shape(displayed, features)


# --- hints for engines that re-use earlier shaping -------------------------------


def _unsafe_to_break(shaper, text):
    import uharfbuzz as hb

    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(shaper.font, buffer, {})
    return [bool(info.flags & hb.GlyphFlags.UNSAFE_TO_BREAK) for info in buffer.glyph_infos]


@pytest.mark.parametrize("text", ["reciev", "recive", "tomoro", "xy", "tehran", "teh"])
def test_a_word_is_never_safe_to_break_inside(ours, text):
    """Chrome keeps earlier shaping up to a safe-to-break point when text is
    edited. If a half-typed misspelling were breakable, its stale glyphs
    would be kept and the correction would not appear on the last key."""
    assert _unsafe_to_break(ours, text) == [False] + [True] * (len(ours.shape(text)) - 1)


def test_separate_words_can_still_be_shaped_separately(ours):
    flags = _unsafe_to_break(ours, "on teh")
    assert flags[2] is False and flags[3] is False  # the space, and the "t" after it
