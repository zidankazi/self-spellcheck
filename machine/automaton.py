# the words as a map, and a machine that follows typed letters through it.
#
# the map is a word graph: a trie in which words that end the same way share
# their endings. a fix is made where the slip is, so the machine doesn't need
# to remember which word it is in, only what can still follow.
#
# while a word is typed there can be several places on the map it might be:
# exactly where its letters lead, or one slip away from there. the machine's
# state is the set of those places. states that behave the same from then on
# are merged.
#
# the machine reads letters without their case. a word is lowercase,
# Titlecase or UPPERCASE as a whole, which its first two letters say, so the
# three share every state but the first.

from collections import defaultdict

EXACT, SLIPPED, SWAPPING, CAPITAL = range(4)
TARGET, KNOWN, NAME = 1, 2, 4  # what a string that ends on a node is
WAYS = "lower", "title", "upper"


class Graph:
    # built from {string: TARGET, KNOWN or NAME}. a target is a word to
    # correct to. the others are strings that stay as typed, always or when
    # written with a capital: they are in the map so that the machine can
    # tell it has read one.
    def __init__(self, strings):
        trie = {}
        for string, kind in strings.items():
            node = trie
            for letter in string:
                node = node.setdefault(letter, {})
            node[""] = node.get("", 0) | kind
        self.kids, self.ends, same = [], [], {}

        def shared(node):
            kids = tuple(sorted((letter, shared(kid)) for letter, kid in node.items() if letter))
            key = (kids, node.get("", 0))
            if key not in same:
                same[key] = len(self.kids)
                self.kids.append(dict(kids))
                self.ends.append(node.get("", 0))
            return same[key]

        self.root = shared(trie)

    def moves(self, places, typed):
        # {letter: where typing it leads}, from places reached by typing
        # `typed`. a place is a node and how it was reached: EXACT with no
        # slip yet, SLIPPED with the slip used, or (SWAPPING, node, letter)
        # half way through a swap, where the node is the one the pair ends on
        # and the letter is the one still owed. CAPITAL is the capital of a
        # Titlecase word, which can't be typed twice.
        out = defaultdict(set)
        for how, node, *owed in places:
            if how == SWAPPING:
                out[owed[0]].add((SLIPPED, node))
                continue
            for letter, kid in self.kids[node].items():
                out[letter].add((SLIPPED if how == SLIPPED else EXACT, kid))
            if how == SLIPPED:
                continue
            if how == EXACT:
                out[typed].add((SLIPPED, node))  # typed twice
            for skipped, kid in self.kids[node].items():
                for letter, far in self.kids[kid].items():
                    out[letter].add((SLIPPED, far))  # left out
                    if letter != skipped:
                        out[letter].add((SWAPPING, far, skipped))  # swapped
        return out

    def verdict(self, places):
        # None when a word that ends here stays as typed. otherwise the node
        # its last letter stands on, and whether it stays after all when it
        # has a capital. two words that fit can't be told apart here: a slip
        # that fits two is in the map as KNOWN.
        exact = [self.ends[node] for how, node, *_ in places if how in (EXACT, CAPITAL)]
        fits = sorted(node for how, node, *_ in places if how == SLIPPED and self.ends[node] & TARGET)
        if fits and not any(kind & (TARGET | KNOWN) for kind in exact):
            return fits[0], any(kind & NAME for kind in exact)

    def back(self, places, typed, start):
        # the way back from the end of a word to the slip. once the word has
        # a verdict, the position to the right of this one stands on a node,
        # and a place here leads to it by a step, or by a slip. for each
        # (node, letter typed there) on the right: what this position becomes.
        #   ("on", node)     no slip here: it stands on that node
        #   ("swap", c)      shown as c, and the letter on its right as this one
        #   ("gone",)        typed twice: this copy is not shown
        #   ("pair", c)      this letter, with the left-out c after it
        table = {}
        for how, node, *_ in places:
            if how == SLIPPED:
                for letter, kid in self.kids[node].items():
                    table[kid, letter] = ("on", node)
        for how, node, *owed in places:
            if how == SWAPPING:
                table.setdefault((node, owed[0]), ("swap", owed[0]))
        for how, node, *_ in places:
            if how == EXACT:
                table.setdefault((node, typed), ("gone",))
        for how, node, *_ in places:
            if how in (EXACT, CAPITAL):
                for skipped, kid in self.kids[node].items():
                    for letter, far in self.kids[kid].items():
                        table.setdefault((far, letter), ("pair", skipped))
        return table


class State:
    # `start` is the way the word is written, on the state of a first letter
    def __init__(self, letter, start, verdict, moves, back):
        self.letter, self.start, self.verdict, self.moves, self.back = letter, start, verdict, moves, back


def machine(graph):
    # returns the states and {(way, first letter): state}. a state remembers
    # the letter that led to it: typing it again is a slip, and its glyph has
    # to turn back into that letter.
    made, states, same = {}, [], {}

    def state(places, letter, start=None):
        key = (frozenset(places), letter, start)
        if key not in made:
            # the map has no loops, so a state is never asked for while it is being made
            moves = {c: state(to, c) for c, to in sorted(graph.moves(places, letter).items())}
            moves = {c: to for c, to in moves.items() if to is not None}
            made[key] = merged(letter, start, graph.verdict(places), moves, graph.back(places, letter, start))
        return made[key]

    def merged(letter, start, verdict, moves, back):
        if not moves and not verdict:
            return None  # nothing can come of it
        key = (letter, start, verdict, tuple(moves.items()), frozenset(back.items()))
        if key not in same:
            same[key] = len(states)
            states.append(State(letter, start, verdict, moves, back))
        return same[key]

    starts = {}
    for way in WAYS:
        for letter, node in sorted(graph.kids[graph.root].items()):
            first = state([(CAPITAL if way == "title" else EXACT, node)], letter, way)
            if first is not None:
                starts[way, letter] = first
    return states, starts
