# the way back: from the last letter of a word the machine has a verdict on,
# to the place where the slip is.
#
# the machine only knows which word was meant once the word has ended. so the
# correction walks from the end towards the start, one letter at a time,
# along that word's path in the trie. each letter it passes becomes a marker
# for its node. when the next letter on the left is not the one the path
# expects, that is where the slip is, and how the letters there read says
# which slip it was. everything left of the slip is as typed.
#
# by now every letter of the word is underlined, and in lowercase apart from
# the first: "g", "G" in an UPPERCASE word, "G^" in a Titlecase one. what a
# letter becomes is written as a tuple here and named in lookups.py:
#   ("node", n)         the letter of trie node n, standing on that node
#   ("gone",)           a letter typed twice, the copy that is not shown
#   ("pair", c, d)      c, with the left-out letter d after it
#   ("swap", c, d)      shown as c, and the letter to its left is shown as d

ORDER = ["twice", "right", "swapped", "left out"]
TITLE = "^"


def path(trie, node):
    # the letters from a node back to the first one, each as the set of ways
    # it can be written
    sets = []
    while node:
        sets.append({trie.letter[node]})
        node = trie.parent[node]
    (first,) = sets[-1]
    sets[-1] = {first, first.upper(), first.upper() + TITLE}
    return sets


def readings(trie, node):
    # what the letters to the left of a node's letter can be, nearest first,
    # for each thing that might have happened there: (name, letters,
    # {letter: what it becomes}).
    here, *up = path(trie, node)
    (letter,) = here
    found = [("twice", [here] + up, {letter: ("gone",)})]
    if len(up) == 1:  # the first letter is next. it stays as it is
        first = trie.letter[trie.parent[node]]
        found += [("twice", [{first}, {first, first.upper()}], {first: ("gone",)})]
        return found + [("right", up, {})]
    (parent,) = up[0]
    found += [("right", up, {parent: ("node", trie.parent[node])})]
    if len(up) > 2:
        (before,) = up[1]
        found += [("swapped", [up[1], up[0]] + up[2:], {before: ("swap", parent, before)})]
    found += [("left out", up[1:], {before: ("pair", before, parent) for before in sorted(up[1])})]

    # reading on is tried first. a reading that starts with the same letter
    # is only ever reached when reading on runs out of word before it does.
    def reachable(name, letters, _):
        runs_out = len(letters) < len(up) and all(a & b for a, b in zip(letters, up))
        return name == "right" or not letters[0] & up[0] or runs_out

    return [reading for reading in found if reachable(*reading)]


def context(reading, others):
    # how many letters a rule has to look at to be sure of its reading
    name, letters, _ = reading
    need = 1
    for _, other, _ in others:
        differ = next((i for i, (a, b) in enumerate(zip(letters, other)) if not a & b), None)
        if differ is None and len(other) < len(letters):
            need = max(need, len(other) + 1)  # the other reading runs out of word first
        elif differ is not None and name != "right":
            need = max(need, differ + 1)
    return need


def rules(trie):
    # [(letters on the left, nearest first, {letter: what it becomes}, nodes on the right)]
    # in the order they have to be tried. rules that differ only in the node
    # on the right are one rule.
    grouped = {}
    for node in range(1, len(trie.letter)):
        if trie.depth[node] < 2:
            continue
        found = readings(trie, node)
        for i, (name, letters, becomes) in enumerate(found):
            if becomes:
                need = context(found[i], found[:i] + found[i + 1 :])
                before = tuple(tuple(sorted(s)) for s in letters[1:need])
                key = (ORDER.index(name), before, tuple(sorted(becomes.items())))
                grouped.setdefault(key, []).append(node)
    return [(before, dict(becomes), nodes) for (_, before, becomes), nodes in sorted(grouped.items())]
