# the spelling machine, in harfbuzz.
#
# machine/slips.py says in a few lines of python what the font should show
# for any typed string. the font is built a different way, from an automaton,
# and every test here compares the two: text shaped with the machine font
# must give the same glyphs, advances and offsets as what slips.py says is
# shown, shaped with stock inter.

import io
from pathlib import Path

import pytest
from fontTools.ttLib import TTFont

from conftest import compiled
from lookups import FIRST, LINE
from make import ROOT, build_font
from slips import corrections, fits, forms, slips
from vocabulary import read

WORDS, KNOWN, NAMES = read()
SHOWN = corrections(WORDS, KNOWN, NAMES)
NEAR = fits(WORDS)
LETTERS = sorted({word[0] for word in WORDS})
SOME = WORDS[::25]  # for the checks that shape thousands of strings per word
LICENSE = (ROOT / "vendor/inter-4.1/LICENSE.txt").read_text()


def drawn(glyphs):
    # what is drawn and where, with underlined letters as their originals
    return [(g.name.removesuffix(LINE).removesuffix(FIRST), g.advance, g.x_offset, g.y_offset) for g in glyphs]


def underlined(glyphs):
    return [g.name.endswith(LINE) for g in glyphs]


def check(machine, inter, typed):
    shaped = machine.shape(typed)
    assert drawn(shaped) == drawn(inter.shape(SHOWN.get(typed, typed))), typed
    assert underlined(shaped) == [typed in SHOWN] * len(shaped), typed


# --- every slip, and nothing else -----------------------------------------------


def starting(letter):
    return [word for word in WORDS if word[0] == letter]


@pytest.mark.parametrize("letter", LETTERS)
def test_every_slip_of_a_word_is_shown_as_slips_py_says(machine, inter, letter):
    # the word itself, in its three forms, and all 60 or so slips of each:
    # corrected, protected, or one slip from two words
    for word in starting(letter):
        for form in forms(word):
            for typed in {form} | slips(form):
                check(machine, inter, typed)


def test_every_slip_is_one_of_the_three_outcomes():
    two_fit = {typed for typed, shown in NEAR.items() if len(shown) > 1}
    assert len(SHOWN) == 242957
    assert set(NEAR) <= set(SHOWN) | two_fit | set(WORDS) | KNOWN
    assert not (KNOWN | set(WORDS)) & {typed.lower() for typed in SHOWN}
    assert not {typed.lower() for typed in SHOWN if typed[0].isupper()} & NAMES


@pytest.mark.parametrize("word", SOME)
def test_two_slips_are_left_alone(machine, inter, word):
    # unless they happen to be one slip from another word
    for once in slips(word):
        for typed in slips(once):
            check(machine, inter, typed)


@pytest.mark.parametrize("letter", LETTERS)
def test_a_wrong_or_stray_letter_is_left_alone(machine, inter, letter):
    for word in starting(letter):
        for i in range(1, len(word)):
            check(machine, inter, word[:i] + "q" + word[i + 1 :])
            check(machine, inter, word[:i] + "q" + word[i:])


@pytest.mark.parametrize("letter", LETTERS)
def test_nothing_shows_while_a_word_is_being_typed(machine, inter, letter):
    # no correction flashes up before the last key
    for word in starting(letter):
        for form in forms(word):
            for n in range(1, len(form)):
                assert drawn(machine.shape(form[:n])) == drawn(inter.shape(form[:n])), form[:n]


def test_ordinary_english_is_stock_inter(machine, inter):
    # the open font license: 4,000 characters nobody wrote for this
    assert not [word for word in LICENSE.split() if word.strip('.,()":;') in SHOWN]
    assert machine.shape(LICENSE) == inter.shape(LICENSE)
    for line in LICENSE.split("\n\n"):
        assert machine.shape(line) == inter.shape(line)
    for word in LICENSE.split():
        assert machine.shape(word) == inter.shape(word)


# --- the task's examples --------------------------------------------------------


@pytest.mark.parametrize(
    "typed,shown",
    [
        ("goverment", "government"), ("governent", "government"), ("govenment", "government"),
        ("govrenment", "government"), ("governmnet", "government"), ("governmentt", "government"),
        ("Goverment", "Government"), ("GOVERMENT", "GOVERNMENT"), ("gvernment", "government"),
        ("becuase", "because"), ("diferent", "different"), ("definitly", "definitely"),
        ("tomorow", "tomorrow"), ("tommorrow", "tomorrow"), ("seprate", "separate"), ("thier", "their"),
        ("fixse", "fixes"), ("typng", "typing"), ("mistkes", "mistakes"), ("feild", "field"), ("goverments", "governments"),
    ],
)
def test_a_slip_is_shown_as_the_word(machine, inter, typed, shown):
    assert SHOWN[typed] == shown
    check(machine, inter, typed)


@pytest.mark.parametrize(
    "typed,because",
    [
        # real words, one slip from a word the font knows
        ("sate", "state"), ("fund", "found"), ("tree", "three"),
        # other languages
        ("ordre", "order"),
        # the start of a word: "busines" is on the way to "business"
        ("busines", "business"), ("finall", "final"), ("generall", "general"),
    ],
)
def test_a_real_word_one_slip_from_a_known_word_stays(machine, inter, typed, because):
    assert typed in KNOWN and because in NEAR[typed]
    check(machine, inter, typed)


@pytest.mark.parametrize("typed,because", [("Feild", "Field"), ("FEILD", "FIELD"), ("Agan", "Again"), ("Thier", "Their")])
def test_a_name_stays_when_it_has_a_capital(machine, inter, typed, because):
    # "feild" and "thier" are corrected
    assert typed.lower() in NAMES and typed.lower() in SHOWN and typed not in SHOWN
    check(machine, inter, typed)


@pytest.mark.parametrize(
    "typed,either",
    [("wold", {"world", "would"}), ("aong", {"along", "among"}), ("becme", {"became", "become"}), ("thse", {"these", "those"}), ("Thre", {"There", "Three"})],
)
def test_a_slip_that_fits_two_words_stays(machine, inter, typed, either):
    assert {word.lower() for word in either} <= NEAR[typed.lower()] and typed.lower() not in KNOWN
    check(machine, inter, typed)


# --- whole words only, as on main -----------------------------------------------

UNCHANGED = [
    # longer words that merely contain a slip
    "xgoverment", "govermental", "ungoverment", "govermentgoverment",
    # mixed case is not one of the three written forms
    "gOverment", "goVerment", "govermenT", "GOverment", "GOVERMENt", "GoVERMENT", "GGoverment", "gGoverment",
    # digits, underscore and hyphen continue a word
    "goverment2", "2goverment", "goverment_", "_goverment", "goverment-", "-goverment", "self-goverment", "goverment\u2010x",
    # accented and non-latin letters continue a word
    "goverment\u00e9", "\u00e9goverment", "goverment\u03bb", "\u03bbgoverment", "goverment\u044f", "goverment\u0301", "e\u0301goverment",
    # letter + apostrophe before: one longer word
    "l'goverment", "l\u2019goverment", "d'goverment",
    # a letter and a dot or slash before: a url or a path
    "www.goverment.com", "x.goverment", "path/goverment",
    # two slips, a wrong letter, a stray letter, the last letter missing
    "govermnet", "govirnment", "govvernmentt", "governmen", "goverrment",
]
CORRECTED = [
    (" goverment ", " government "), ("goverment goverment", "government government"), ("goverment.", "government."),
    ("(goverment)", "(government)"), ('"goverment"', '"government"'), ("goverment\u2014goverment", "government\u2014government"),
    ("goverment's", "government's"), ("'goverment'", "'government'"), ("(GOVERMENT)", "(GOVERNMENT)"),
    ("The goverment said thier report was diferent.", "The government said their report was different."),
    ("NASA and THE GOVERMENT", "NASA and THE GOVERNMENT"),
]


@pytest.mark.parametrize("text", UNCHANGED)
def test_only_whole_words_are_corrected(machine, inter, text):
    assert machine.shape(text) == inter.shape(text)


@pytest.mark.parametrize("typed,shown", CORRECTED)
def test_corrected_between_spaces_and_punctuation(machine, inter, typed, shown):
    assert drawn(machine.shape(typed)) == drawn(inter.shape(shown))


def test_only_the_slipped_word_is_underlined(machine):
    shaped = machine.shape("the goverment of")
    assert [g.cluster for g in shaped if g.name.endswith(LINE)] == [4, 5, 6, 7, 8, 8, 9, 10, 11, 12]


# --- carets and editing ---------------------------------------------------------


@pytest.mark.parametrize(
    "typed,clusters",
    [
        ("thier", [0, 1, 2, 3, 4]),  # swapped: one glyph per character
        ("goverment", [0, 1, 2, 3, 4, 4, 5, 6, 7, 8]),  # left out: the "r" shows as "rn"
        ("tommorrow", [0, 1, 2, 4, 5, 6, 7, 8]),  # typed twice: "mm" shares one "m"
        ("gvernment", [0, 0, 1, 2, 3, 4, 5, 6, 7, 8]),
        ("governmetn", [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]),
        ("governmentt", [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]),
    ],
)
def test_glyphs_only_merge_or_split_at_the_slip(machine, typed, clusters):
    assert [g.cluster for g in machine.shape(typed)] == clusters


@pytest.mark.parametrize("text", ["goverm", "goverment", "government", "governmentx", "xy", "NASA"])
def test_a_word_is_never_safe_to_break_inside(machine, text):
    # chrome keeps earlier shaping up to a safe-to-break point when text is
    # edited (main, commit 330625e)
    assert machine.unsafe_to_break(text) == [False] + [True] * (len(machine.shape(text)) - 1)


def test_separate_words_can_still_be_shaped_separately(machine):
    flags = machine.unsafe_to_break("on goverment")
    assert flags[2] is False and flags[3] is False


def test_turning_calt_off_turns_the_machine_off(machine, inter):
    assert machine.shape("goverment", {"calt": False}) == inter.shape("goverment", {"calt": False})


# --- the font file --------------------------------------------------------------


@pytest.fixture(scope="module")
def font(machine_font):
    return TTFont(io.BytesIO(compiled(machine_font)))


@pytest.fixture(scope="module")
def stock(inter_bytes):
    return TTFont(io.BytesIO(inter_bytes))


def test_build_is_reproducible(machine_font):
    assert compiled(build_font(WORDS, KNOWN, NAMES)) == compiled(machine_font)


def test_inter_glyphs_and_metrics_are_untouched(font, stock):
    assert font.getBestCmap() == stock.getBestCmap()
    assert font.getGlyphOrder()[: len(stock.getGlyphOrder())] == stock.getGlyphOrder()
    for glyph in stock.getGlyphOrder():
        assert font["glyf"][glyph] == stock["glyf"][glyph], glyph
        assert font["hmtx"][glyph] == stock["hmtx"][glyph], glyph


def test_added_glyphs_are_underlined_letters_or_empty(font, stock):
    added = font.getGlyphOrder()[len(stock.getGlyphOrder()) :]
    lines = [name for name in added if name.endswith(LINE)]
    assert len(lines) == 26 * 3  # a-z, A-Z, and A-Z for the first letter of a Titlecase word
    for name in added[1 + len(lines) :]:
        assert font["glyf"][name].numberOfContours == 0 and font["hmtx"][name] == (0, 0), name


def test_inter_features_keep_their_lookups(font, stock):
    def features(f):
        return [(r.FeatureTag, [i for i in r.Feature.LookupListIndex if i < 90]) for r in f["GSUB"].table.FeatureList.FeatureRecord]

    assert features(font) == features(stock)
