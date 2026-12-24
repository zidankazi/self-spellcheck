import pytest

from rules import Lookups, align, forms, read_words


def test_same_length_words_align_letter_by_letter():
    assert align("teh", "the") == [("t", "t"), ("e", "h"), ("h", "e")]
    assert align("aywa", "away") == [("a", "a"), ("y", "w"), ("w", "a"), ("a", "y")]


def test_a_doubled_letter_merges_with_its_twin():
    assert align("tommorrow", "tomorrow")[2] == ("mm", "m")
    assert align("untill", "until")[-1] == ("ll", "l")


def test_a_dropped_double_letter_comes_from_its_twin():
    assert align("tomorow", "tomorrow")[4] == ("r", "rr")


def test_other_gaps_join_the_letter_before():
    assert align("wich", "which")[0] == ("w", "wh")
    assert align("alot", "lot")[0] == ("al", "l")  # nothing before it


def test_a_pair_has_three_written_forms_unless_it_skips_one():
    assert forms("teh", "the") == [("teh", "the"), ("Teh", "The"), ("TEH", "THE")]
    assert forms("teh", "the", ["title"]) == [("teh", "the"), ("TEH", "THE")]


@pytest.mark.parametrize(
    "rows,message",
    [
        ("teh,the,\nteh,ten,\n", "more than once"),
        ("the,the,\n", "equals its correction"),
        ("Teh,the,\n", "lowercase a-z"),
        ("teh,the,\nthe,teh,\n", "itself a misspelling"),
    ],
)
def test_bad_word_lists_are_rejected(tmp_path, rows, message):
    path = tmp_path / "words.csv"
    path.write_text("misspelling,correction,skip\n" + rows)
    with pytest.raises(ValueError, match=message):
        read_words(path)


def test_a_ligature_never_shares_a_lookup_with_a_longer_one_it_starts():
    lookups = Lookups("ligature")
    assert lookups.place(("e", "r"), ("r",)) == "spell_ligature_0"
    assert lookups.place(("m", "m"), ("m",)) == "spell_ligature_0"
    assert lookups.place(("e", "r", "e"), ("e",)) == "spell_ligature_1"
