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
    # {typed, in lowercase: the words it is one slip away from}
    found = {}
    for word in words:
        for typed in slips(word):
            found.setdefault(typed, set()).add(word)
    return found


def corrections(words, known, names):
    # {typed: shown}, for everything the font should change. a slip stays as
    # typed when two words fit it, when it is a word itself or otherwise
    # `known`, and, written with a capital, when it is one of `names`.
    near, written = fits(words), set(words)
    shown = {}
    for word in words:
        for form in forms(word):
            for typed in slips(form):
                lower = typed.lower()
                capital = typed != lower
                if len(near[lower]) == 1 and lower not in written and lower not in known and not (capital and lower in names):
                    shown[typed] = form
    return shown
