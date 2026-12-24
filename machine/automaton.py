# the words as a map, and a machine that follows typed letters through it.
#
# the map is a trie of the words in their three written forms. while a word
# is typed there can be several places on the map it might be: exactly where
# its letters lead, or one slip away from there. the machine's state is the
# set of those places. states that behave the same from then on are merged.

from collections import defaultdict


class Trie:
    # node 0 is the root. a lowercase word and its Titlecase form share every
    # node below the first letter, so a node can have two parents.
    def __init__(self, words):
        self.letter, self.kids, self.parents, self.depth = [""], [{}], [[]], [0]
        self.ends = set()
        for word in words:
            self.ends |= {self.path(word), self.path(word.upper())}
        self.starts = defaultdict(list)  # a first letter -> the nodes it can mean
        for letter, node in list(self.kids[0].items()):
            self.starts[letter].append(node)
            if letter.islower():
                capital = self.add(0, letter.upper(), self.kids[node])
                self.starts[letter.upper()].append(capital)
                for kid in self.kids[node].values():
                    self.parents[kid].append(capital)

    def add(self, parent, letter, kids):
        self.letter.append(letter)
        self.kids.append(kids)
        self.parents.append([parent])
        self.depth.append(self.depth[parent] + 1)
        return len(self.letter) - 1

    def path(self, word):
        node = 0
        for letter in word:
            if letter not in self.kids[node]:
                self.kids[node][letter] = self.add(node, letter, {})
            node = self.kids[node][letter]
        return node

    def moves(self, places):
        # {letter: where typing it leads}. a place is (0, node) with no slip
        # yet, (1, node) with the slip used, or (2, node, letter) half way
        # through a swap: the node is where the pair ends, the letter is the
        # one still owed.
        out = defaultdict(set)
        for place in places:
            if place[0] == 2:
                out[place[2]].add((1, place[1]))
                continue
            slipped, node = place
            for letter, kid in self.kids[node].items():
                out[letter].add((slipped, kid))
            if slipped:
                continue
            out[self.letter[node]].add((1, node))  # typed twice
            for skipped, kid in self.kids[node].items():
                for letter, far in self.kids[kid].items():
                    out[letter].add((1, far))  # left out
                    if letter != skipped:
                        out[letter].add((2, far, skipped))  # swapped
        return out

    def verdict(self, places, letter):
        # what a word that ends here is shown as: ("match", node) when its
        # last letter is the right one, ("swap", node) when the last two are
        # swapped, None when it stays as typed. one word has to fit, and only
        # with a slip.
        if any(not slipped and node in self.ends for slipped, node, *_ in places):
            return None
        fits = {node for slipped, node, *_ in places if slipped == 1 and node in self.ends}
        if len(fits) == 1:
            return ("match" if letter == self.letter[min(fits)] else "swap", min(fits))


class State:
    def __init__(self, letter, verdict, moves):
        self.letter, self.verdict, self.moves = letter, verdict, moves


def protected_trie(protected):
    root = {}
    for typed in protected:
        node = root
        for letter in typed:
            node = node.setdefault(letter, {})
        node[""] = True
    return root


def machine(trie, protected):
    # returns the states and {first letter: state}. a state remembers the
    # letter that led to it, since its glyph has to turn back into that letter.
    # a protected string never gets a verdict: the machine follows it through
    # its own small trie alongside.
    made = {}

    def state(places, guard, letter):
        key = (frozenset(places), id(guard), letter)
        if key not in made:
            made[key] = None  # the map has no loops, so this is never read
            moves = {c: state(to, (guard or {}).get(c), c) for c, to in sorted(trie.moves(places).items())}
            moves = {c: to for c, to in moves.items() if to is not None}
            verdict = None if guard and "" in guard else trie.verdict(places, letter)
            made[key] = merged(letter, verdict, moves)
        return made[key]

    states, same = [], {}

    def merged(letter, verdict, moves):
        if not moves and not verdict:
            return None  # nothing can come of it
        key = (letter, verdict, tuple(moves.items()))
        if key not in same:
            same[key] = len(states)
            states.append(State(letter, verdict, moves))
        return same[key]

    guard = protected_trie(protected)
    starts = {c: state([(0, node) for node in nodes], guard.get(c), c) for c, nodes in sorted(trie.starts.items())}
    return states, starts, len(made)
