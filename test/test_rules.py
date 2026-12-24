import pytest

from rules import align, cased, read_pairs


def test_same_length_words_align_letter_by_letter():
    assert align("teh", "the") == [("t", "t"), ("e", "h"), ("h", "e")]


def test_a_doubled_letter_merges_with_its_twin():
    assert align("tommorrow", "tomorrow")[2] == ("mm", "m")
    assert align("untill", "until")[-1] == ("ll", "l")


def test_a_dropped_double_letter_comes_from_its_twin():
    assert align("tomorow", "tomorrow")[4] == ("r", "rr")


def test_other_gaps_join_the_letter_before():
    assert align("wich", "which")[0] == ("w", "wh")
    assert align("alot", "lot")[0] == ("al", "l")  # nothing before it


def test_longer_misspellings_come_first():
    words = [wrong for wrong, _ in cased([("teh", "the"), ("tehre", "there")])]
    assert words.index("tehre") < words.index("teh")


@pytest.mark.parametrize(
    "rows,message",
    [
        ("teh,the\nteh,ten\n", "more than once"),
        ("the,the\n", "equals its correction"),
        ("Teh,the\n", "lowercase a-z"),
        ("teh,the\nthe,teh\n", "itself a misspelling"),
    ],
)
def test_bad_word_lists_are_rejected(tmp_path, rows, message):
    path = tmp_path / "words.csv"
    path.write_text("misspelling,correction\n" + rows)
    with pytest.raises(ValueError, match=message):
        read_pairs(path)
