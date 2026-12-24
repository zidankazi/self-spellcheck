# the way back, as tables for one right-to-left lookup.
#
# the machine only knows that a word has one slip in it once the word has
# ended. the lookup then runs from the last letter towards the first. each
# position it passes is given a glyph that says which node of the map it
# stands on, and the state to its left looks that up in automaton.py's
# `back` to see what it becomes itself. where that is not another node, the
# slip has been found and the walk is over.
#
# no glyphs are added for standing on a node. by now a state glyph is only
# needed left of where the walk has got to, so the walk borrows state glyphs
# for the right. it must never borrow one that could really be there.

from collections import defaultdict

TITLE = "^"  # "G^" is the capital of a Titlecase word, "G" of an UPPERCASE one


def shape(state):
    # a first letter as it was typed
    return {None: state.letter, "lower": state.letter, "title": state.letter.upper() + TITLE, "upper": state.letter.upper()}[state.start]


def stand_ins(states):
    # {(node, the letter typed there): the state whose glyph stands for it}.
    # a state that looks for a node on its right can't have that node played
    # by a state that may really follow it. numbers past the last state are
    # glyphs that had to be added after all.
    barred = defaultdict(set)
    for state in states:
        for key in state.back:
            barred[key].update(state.moves.values())
        for (kind, *node) in set(state.back.values()):
            if kind == "on":
                barred[node[0], state.letter]
        if state.verdict:
            barred[state.verdict[0], state.letter]
    free, stands = list(range(len(states) - 1, -1, -1)), {}
    for key in sorted(barred):
        skipped = []
        while free and free[-1] in barred[key]:
            skipped.append(free.pop())
        stands[key] = free.pop() if free else len(states) + len(stands)
        free.extend(reversed(skipped))
    return stands


def becomes(state, what, stands):
    # automaton.py's `back`, as the glyph a state turns into
    kind, *rest = what
    if kind == "on":
        return ("state", stands[rest[0], state.letter])
    if kind == "swap":
        return ("swap", rest[0], state.letter)
    if kind == "pair":
        return ("pair", shape(state), rest[0])
    return ("double", shape(state)) if state.start else ("gone",)


def tables(states, stands):
    # [({state: what it becomes}, the stand-ins on its right)]. a table has
    # one answer per state. two rules can share a table when neither could
    # fire on what the other is looking for: a state must not find, among the
    # stand-ins of its table, one it has a different answer for, or one that
    # is really the state that follows it.
    played = {state: key for key, state in stands.items()}
    found = []
    for index, state in enumerate(states):
        answers = defaultdict(set)
        for key, what in state.back.items():
            answers[becomes(state, what, stands)].add(key)
        real = {played[to] for to in state.moves.values() if to in played}
        for answer, keys in sorted(answers.items()):
            avoid = real.union(*(other for a, other in answers.items() if a != answer))
            for mapping, right, barred in found:
                if index not in mapping and barred.isdisjoint(keys) and right.isdisjoint(avoid):
                    break
            else:
                mapping, right, barred = {}, set(), set()
                found.append((mapping, right, barred))
            mapping[index] = answer
            right |= keys
            barred |= avoid
    return [(mapping, sorted(stands[key] for key in right)) for mapping, right, _ in found]
