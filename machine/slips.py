# what counts as a typo here, written the slow obvious way.
#
# a slip is one of three things done to a correct word: a letter left out, a
# letter typed twice, or two neighbouring letters swapped. the first letter is
# always right, and leaving out the last letter is not a slip, because every
# word looks like that one key before it is finished.
#
# nothing in the font is built from this file. it is what the font is checked
# against.


def forms(word):
    # the three ways a word is written
    return [word, word.capitalize(), word.upper()]


def slips(word):
    found = set()
    for i in range(1, len(word) - 1):
        found.add(word[:i] + word[i + 1 :])  # left out
        if word[i] != word[i + 1]:
            found.add(word[:i] + word[i + 1] + word[i] + word[i + 2 :])  # swapped
    for i in range(len(word)):
        found.add(word[: i + 1] + word[i:])  # typed twice
    # "GGovernment" is two capitals and then lowercase, which is not a way
    # words are written, so it is left alone like any other mixed case
    return {typed for typed in found if typed in forms(typed.lower())} - {word}


def fits(words):
    # {typed: the written words it is one slip away from}
    found = {}
    for word in words:
        for form in forms(word):
            for typed in slips(form):
                found.setdefault(typed, set()).add(form)
    return found


def corrections(words, protected):
    # {typed: shown}, for everything the font should change. `protected` says
    # whether a typed string has to stay as it is.
    written = {form for word in words for form in forms(word)}
    return {
        typed: min(shown)
        for typed, shown in fits(words).items()
        if len(shown) == 1 and typed not in written and not protected(typed)
    }
