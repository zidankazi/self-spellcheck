# what harfbuzz displays for a typed string.
#
# almost every test is one comparison: text with misspellings, shaped with our
# font, must give the same glyphs, advances and offsets as the correctly
# spelled text shaped with inter inter. that covers the substitution, kerning
# in and around a corrected word, and inter's own features in one go.

import io

import pytest
from fontTools.ttLib import TTFont

from build import ROOT
from conftest import look, plain
from rules import SUFFIX, read_words

WORDS = read_words(ROOT / "data/misspellings.csv")
SAME_LENGTH = [(wrong, right) for wrong, right in WORDS if len(wrong) == len(right)]


@pytest.mark.parametrize("wrong,right", WORDS)
def test_word_is_displayed_corrected(ours, inter, wrong, right):
    shaped = ours.shape(wrong)
    assert all(g.name.endswith(SUFFIX) for g in shaped), "every letter underlined"
    assert look(shaped) == look(inter.shape(right))


@pytest.mark.parametrize("wrong,right", SAME_LENGTH)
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


@pytest.mark.parametrize("wrong,right", WORDS)
def test_underline_can_be_switched_off(no_underline, inter, wrong, right):
    shaped = no_underline.shape(wrong)
    assert [g.name for g in shaped] == [g.name for g in inter.shape(right)]
    assert look(shaped) == look(inter.shape(right))


# --- whole words only -------------------------------------------------------

UNCHANGED = [
    # longer words that merely contain a misspelling
    "tehran", "Tehran", "TEHRAN", "xteh", "Xteh", "XTEH", "tehs", "ateh", "tehteh",
    "recievable", "unseperated", "seperateness", "tommorows",
    # mixed case is not one of the three written forms
    "tEh", "teH", "TEh", "tEH", "TeH", "rEcieve", "RECIEVe",
    # digits, underscore and hyphen continue a word
    "teh2", "2teh", "teh_", "_teh", "teh_x", "x_teh", "teh1teh",
    "teh-", "-teh", "Lien-teh", "teh-teh", "well-teh", "seperate-but-equal", "RECIEVE-", "teh\u2010x",
    # accented and non-latin letters continue a word
    "teh\u00e9", "\u00e9teh", "teh\u00f1", "\u00dfteh", "teh\u03bb", "\u03bbteh", "teh\u044f", "\u044fteh",
    # ... including when the accent is typed as a combining mark
    "teh\u0301", "e\u0301teh", "teh\u0308", "Z\u0327ehr",
    # letter + apostrophe before the match: one longer word (l'..., o'...)
    "l'teh", "l\u2019teh", "o'teh", "d'independance",
    # a letter and a dot or slash before the match: a url or a path
    "www.adn.com", "global.ihs.com", "x.teh", "pathway/hsa/x", "10.1093/ehr/cei124",
    # written forms the list skips: short words only correct in lowercase,
    # longer ones skip a form that is a name
    "Teh", "TEH", "Seh", "EHR", "CNA", "WIHT", "Thier", "Feild", "Cotten", "Freind",
    # correctly spelled words
    "the", "The", "THE", "receive", "separate", "definitely", "tomorrow",
    "Tomorrow", "TOMORROW", "then", "tea", "he", "eh",
]


@pytest.mark.parametrize("text", UNCHANGED)
def test_not_a_whole_word_match_is_left_alone(ours, inter, text):
    assert ours.shape(text) == inter.shape(text)


CORRECTED_IN_CONTEXT = [
    # the font may be handed a word with or without its neighbouring spaces
    ("teh", "the"), (" teh", " the"), ("teh ", "the "), (" teh ", " the "),
    ("teh teh", "the the"), ("teh\tteh", "the\tthe"),
    # punctuation and symbols are boundaries
    ("teh.", "the."), ("teh,", "the,"), ("teh!", "the!"), ("teh?", "the?"),
    ("teh:", "the:"), ("teh;", "the;"), ("(teh)", "(the)"), ("[teh]", "[the]"),
    ('"teh"', '"the"'), ("\u201cteh\u201d", "\u201cthe\u201d"), ("teh/teh", "the/teh"),
    ("\u2026teh", "\u2026the"), ("teh\u2014teh", "the\u2014the"), ("teh\u2013teh", "the\u2013the"),
    ("teh&teh", "the&the"), ("*teh*", "*the*"), ("teh=teh", "the=the"),
    # apostrophe after the word, or as a quote mark before it, is a boundary
    ("teh's", "the's"), ("teh\u2019s", "the\u2019s"), ("tommorow's", "tomorrow's"),
    ("'teh'", "'the'"), ("\u2018teh\u2019", "\u2018the\u2019"), ("teh'", "the'"),
    ("'teh", "'the"), (" 'teh", " 'the"),
    # a digit or symbol that is not part of the word
    ("teh 2", "the 2"), ("2 teh", "2 the"), ("$teh", "$the"),
    # uppercase next to inter's case-sensitive punctuation
    ("(RECIEVE)", "(RECEIVE)"), ("[RECIEVE]", "[RECEIVE]"), ("RECIEVE:", "RECEIVE:"),
    ("A RECIEVE", "A RECEIVE"), ("@RECIEVE", "@RECEIVE"), ("Recieve\u2014", "Receive\u2014"),
    # sentences
    ("I will recieve teh package tommorow.", "I will receive the package tomorrow."),
    ("Seperate files are definately here.", "Separate files are definitely here."),
    ("RECIEVE TEH FOX. Recieve it!", "RECEIVE TEH FOX. Receive it!"),
    ("Its teh Tehran office, definately.", "Its the Tehran office, definitely."),
    ("Teh Hong Piow said teh EHR was thier idea.", "Teh Hong Piow said the EHR was their idea."),
]


@pytest.mark.parametrize("typed,displayed", CORRECTED_IN_CONTEXT)
def test_corrected_in_context_matches_inter(ours, inter, typed, displayed):
    assert plain(ours.shape(typed)) == inter.shape(displayed)


@pytest.mark.parametrize("typed,displayed", CORRECTED_IN_CONTEXT)
def test_only_corrected_words_are_underlined(ours, typed, displayed):
    shaped = ours.shape(typed)
    for index, char in enumerate(typed):
        glyphs = [g for g in shaped if g.cluster == index]
        if not glyphs:
            continue
        in_word = _is_inside_changed_word(typed, displayed, index)
        assert all(g.name.endswith(SUFFIX) == in_word for g in glyphs), (index, char)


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
    # corrected as soon as "teh" stands alone, undone by the next letter. the
    # font can't know an "r" is coming.
    shown = ["".join(g.name for g in plain(ours.shape("tehran"[:n]))) for n in range(1, 7)]
    assert shown == ["t", "te", "the", "tehr", "tehra", "tehran"]


# --- ordinary text is stock inter ---------------------------------------------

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
    "other there ether tether theme them tehn reciept",
    "x_teh teh_x tehran's Tehran. recievable, unseperate",
]
FEATURES = [
    {},
    {"kern": False},
    {"calt": False},
    {"ss01": True},
    {"ss02": True},
    {"cv11": True, "cv05": True},
    {"tnum": True, "zero": True},
    {"case": True},
    {"frac": True},
    {"dlig": True},
    {"sups": True},
]


@pytest.mark.parametrize("features", FEATURES, ids=lambda f: ",".join(f) or "default")
@pytest.mark.parametrize("text", ORDINARY)
def test_ordinary_text_shapes_like_inter(ours, inter, text, features):
    assert ours.shape(text, features) == inter.shape(text, features)


def test_every_character_shapes_like_inter(ours, inter, inter_bytes):
    for codepoint in TTFont(io.BytesIO(inter_bytes)).getBestCmap():
        char = chr(codepoint)
        assert ours.shape(char) == inter.shape(char), hex(codepoint)
        assert ours.shape(f"a{char}b") == inter.shape(f"a{char}b"), hex(codepoint)


def test_turning_calt_off_turns_correction_off(ours, inter):
    assert ours.shape("teh recieve", {"calt": False}) == inter.shape("teh recieve", {"calt": False})


@pytest.mark.parametrize("features", [{"kern": False}, {"tnum": True}, {"case": True}, {"ss02": True}])
def test_correction_survives_unrelated_features(ours, inter, features):
    typed, displayed = "(SEPERATE) teh 10:30 recieve", "(SEPARATE) the 10:30 receive"
    assert plain(ours.shape(typed, features)) == inter.shape(displayed, features)


# --- chrome re-uses earlier shaping up to a safe-to-break point ------------------


@pytest.mark.parametrize("text", ["reciev", "recive", "tomoro", "xy", "tehran", "teh"])
def test_a_word_is_never_safe_to_break_inside(ours, text):
    # otherwise chrome keeps the stale glyphs of a half-typed misspelling and
    # the last key doesn't show the correction
    assert ours.unsafe_to_break(text) == [False] + [True] * (len(ours.shape(text)) - 1)


def test_separate_words_can_still_be_shaped_separately(ours):
    assert ours.unsafe_to_break("on teh")[2:4] == [False, False]  # the space, and the "t" after it
