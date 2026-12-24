# the words as a map, and a machine that follows typed letters through it.
#
# the map is a trie of the words in lowercase. while a word is typed there
# can be several places on the map it might be: exactly where its letters
# lead, or one slip away from there. the machine's state is the set of those
# places. states that behave the same from then on are merged.
#
# the machine reads letters without their case. a word is lowercase,
# Titlecase or UPPERCASE as a whole, which its first two letters say, so the
# three share every state but the first.

from collections import defaultdict

EXACT, SLIPPED, SWAPPING, CAPITAL = range(4)
WAYS = "lower", "title", "upper"


def way(typed):
    return "lower" if typed.islower() else "upper" if typed.isupper() else "title"


class Trie:
    # node 0 is the root
    def __init__(self, words):
        self.letter, self.kids, self.parent, self.depth = [""], [{}], [0], [0]
        self.ends = {self.add(word) for word in words}

    def add(self, word):
        node = 0
        for letter in word:
            if letter not in self.kids[node]:
                self.kids[node][letter] = len(self.letter)
                self.letter.append(letter)
                self.kids.append({})
                self.parent.append(node)
                self.depth.append(self.depth[node] + 1)
            node = self.kids[node][letter]
        return node

    def moves(self, places):
        # {letter: where typing it leads}. a place is a node and how it was
        # reached: EXACT with no slip yet, SLIPPED with the slip used,
        # SWAPPING half way through a swap, where the node is the one the pair
        # ends on and the letter still owed is its parent's. CAPITAL is the
        # capital of a Titlecase word, which can't be typed twice.
        out = defaultdict(set)
        for how, node in places:
            if how == SWAPPING:
                out[self.letter[self.parent[node]]].add((SLIPPED, node))
                continue
            for letter, kid in self.kids[node].items():
                out[letter].add((SLIPPED if how == SLIPPED else EXACT, kid))
            if how == SLIPPED:
                continue
            if how == EXACT:
                out[self.letter[node]].add((SLIPPED, node))  # typed twice
            for skipped, kid in self.kids[node].items():
                for letter, far in self.kids[kid].items():
                    out[letter].add((SLIPPED, far))  # left out
                    if letter != skipped:
                        out[letter].add((SWAPPING, far))  # swapped
        return out

    def verdict(self, places, letter):
        # what a word that ends here is shown as: ("match", node) when its
        # last letter is the right one, ("swap", node) when the last two are
        # swapped, None when it stays as typed. one word has to fit, and only
        # with a slip.
        if any(how in (EXACT, CAPITAL) and node in self.ends for how, node in places):
            return None
        fits = {node for how, node in places if how == SLIPPED and node in self.ends}
        if len(fits) == 1:
            return ("match" if letter == self.letter[min(fits)] else "swap", min(fits))


class State:
    # `start` is the way the word is written, on the state of a first letter
    def __init__(self, letter, start, verdict, moves):
        self.letter, self.start, self.verdict, self.moves = letter, start, verdict, moves


def protected_tries(protected):
    roots = {name: {} for name in WAYS}
    for typed in protected:
        node = roots[way(typed)]
        for letter in typed.lower():
            node = node.setdefault(letter, {})
        node[""] = True
    return roots


def machine(trie, protected):
    # returns the states and {(way, first letter): state}. a state remembers
    # the letter that led to it, since its glyph has to turn back into that
    # letter. a protected string never gets a verdict: the machine follows it
    # through its own small trie alongside.
    made, states, same = {}, [], {}

    def state(places, guard, letter, start=None):
        key = (frozenset(places), id(guard), letter, start)
        if key not in made:
            # the map has no loops, so a state is never asked for while it is being made
            moves = {c: state(to, (guard or {}).get(c), c) for c, to in sorted(trie.moves(places).items())}
            moves = {c: to for c, to in moves.items() if to is not None}
            verdict = None if guard and "" in guard else trie.verdict(places, letter)
            made[key] = merged(letter, start, verdict, moves)
        return made[key]

    def merged(letter, start, verdict, moves):
        if not moves and not verdict:
            return None  # nothing can come of it
        key = (letter, start, verdict, tuple(moves.items()))
        if key not in same:
            same[key] = len(states)
            states.append(State(letter, start, verdict, moves))
        return same[key]

    guards = protected_tries(protected)
    starts = {}
    for name in WAYS:
        for letter, node in sorted(trie.kids[0].items()):
            first = state([(CAPITAL if name == "title" else EXACT, node)], guards[name].get(letter), letter, name)
            if first is not None:
                starts[name, letter] = first
    return states, starts
