# the machine as gsub lookups.
#
# a glyph can only be told what came before it by the glyphs that came before
# it. so the state of the machine is kept in the letters themselves: after
# the machine has read a letter, the letter is a glyph that stands for the
# state the machine is now in. these glyphs are never drawn. before the
# lookups finish every one is a plain letter again, or an underlined one.
#
# the lookups run in this order, each over the whole text:
#   mixed      a letter whose case doesn't fit its word becomes a glyph the
#              machine can't read, so that it can read the rest without case
#   start      the first letter of every word becomes its state
#   run        a first letter's state and the letters after it: runs "step"
#              on each letter in turn
#   step       a state and the letter after it: the letter becomes the next
#              state. the rule consumes both glyphs, so on its own this lookup
#              would move a word on by one letter and stop. it is not listed
#              in the feature; "run" calls it once per letter
#   verdict    a state at the end of a word, that stands for one word typed
#              with one slip, becomes the last node of that word, with a mark
#              after it
#   underline  right to left: states before a verdict become underlined letters
#   restore    states that are left become plain letters, capitals in an
#              UPPERCASE word
#   walk       right to left: walk.py
#   finish     nodes become underlined letters, a left-out letter comes back,
#              a letter typed twice joins the next one, the mark goes
#   capitals   the underlined letters of an UPPERCASE word become capitals
#   whole      as on main: nothing is safe to break inside a word

from collections import defaultdict
from math import isqrt
from string import ascii_lowercase, ascii_uppercase

from tables import after_each, backwards, chain, ligature, lookup, multiple, pairs, runs, single
from walk import TITLE
from walk import rules as walk_rules

LINE = ".spell"  # the underlined copy of a letter, as on main
FIRST = ".first"  # the capital of a Titlecase word. drawn like any capital
MIXED = ".mixed"  # a letter the machine can't read
GONE, END = "_gone", "_end"
SUBTABLE = 2500  # rules in one subtable, to stay inside what a 16-bit offset reaches


class Plan:
    # the walk's rules with glyph names in them, what each verdict becomes,
    # and every glyph that has to be added to the font for the lookups
    def __init__(self, trie, states, starts, glyph):
        self.glyph, self.marks = glyph, {}
        self.states = [f"_s{i}" for i in range(len(states))]
        self.nodes = self.stand_ins(trie, states, starts)
        self.walk = [
            ([[self.line(c) for c in letters] for letters in before], {self.line(c): self.name(to) for c, to in becomes.items()}, [self.nodes[n] for n in nodes])
            for before, becomes, nodes in walk_rules(trie)
        ]
        self.verdicts = {}
        for name, s in zip(self.states, states):
            if s.verdict:
                how, node = s.verdict
                swap = ("swap", trie.letter[node], trie.letter[trie.parent[node]])
                self.verdicts[name] = [self.name(("node", node) if how == "match" else swap), END]
        self.mixed = {glyph[c]: glyph[c] + MIXED for c in ascii_lowercase + ascii_uppercase}
        self.lines = {self.line(c): glyph[c[0]] for c in list(ascii_lowercase + ascii_uppercase) + [c + TITLE for c in ascii_uppercase]}
        extra = sorted(set(self.nodes.values()) - set(self.states))
        self.empty = self.states + extra + sorted(self.marks) + [END] + list(self.mixed.values())

    def stand_ins(self, trie, states, starts):
        # the glyph that stands on each node during the walk. by then no
        # state is left in the text, so the state the machine is in after
        # typing a node's letters exactly can be used again.
        exact = {0: None}
        for node in range(1, len(trie.letter)):
            before = exact[trie.parent[node]]
            first = starts.get(("lower", trie.letter[node]))
            exact[node] = first if trie.depth[node] == 1 else before is not None and states[before].moves.get(trie.letter[node])
        return {n: f"_n{n}" if s in (None, False) else self.states[s] for n, s in exact.items() if trie.depth[n] >= 2}

    def line(self, letter):
        return self.glyph[letter[0]] + FIRST * letter.endswith(TITLE) + LINE

    def name(self, token):
        kind, *letters = token
        if kind == "node":
            return self.nodes[letters[0]]
        name = "_" + kind + "".join("." + self.line(c).removesuffix(LINE) for c in letters)
        self.marks[name] = token
        return name


class Gsub:
    def __init__(self, font):
        self.lookups = font["GSUB"].table.LookupList.Lookup
        self.ids = font.getReverseGlyphMap()

    def add(self, *subtables):
        # each is one subtable or a list of them
        self.lookups.append(lookup([t for s in subtables for t in (s if isinstance(s, list) else [s])]))
        return len(self.lookups) - 1


def steps(gsub, plan, states, one_pass):
    # the subtables of the step lookup. the letter's new glyph comes from
    # small lookups the rule points at. a lookup has one answer per letter,
    # and a letter can lead to thousands of states, which is more lookups
    # than a font holds. so the states a letter leads to are laid out in
    # rows, and the answer is found in two goes: one lookup turns the letter
    # into the first state of the right row, a second moves it along the row.
    glyph = plan.glyph
    letters = [[glyph[c], glyph[c.upper()]] for c in ascii_lowercase]
    reached = defaultdict(dict)  # letter -> the states it leads to, numbered as met
    for s in states:
        for letter, to in s.moves.items():
            reached[letter].setdefault(to, len(reached[letter]))
    width = isqrt(max(map(len, reached.values()))) + 1
    rows, along = defaultdict(dict), defaultdict(dict)
    for letter, numbered in reached.items():
        names = [plan.states[to] for to in numbered]
        for n, name in enumerate(names):
            first = names[n - n % width]
            rows[n // width] |= {glyph[letter]: first, glyph[letter.upper()]: first}
            if n % width:
                along[n % width][first] = name
    row_at = {n: gsub.add(single(mapping)) for n, mapping in rows.items()}
    along_at = {n: gsub.add(single(mapping)) for n, mapping in along.items()}

    def lookups(letter, to):
        row, place = divmod(reached[letter][to], width)
        return [row_at[row]] + ([along_at[place]] if place else [])

    rules = {
        name: [(ascii_lowercase.index(letter) + 1, lookups(letter, to)) for letter, to in s.moves.items()]
        for name, s in zip(plan.states, states) if s.moves
    }
    if one_pass:
        return after_each(rules, letters, gsub.ids)
    tables, some = [], {}
    for first, seconds in rules.items():
        some[first] = seconds
        if sum(map(len, some.values())) >= SUBTABLE:
            tables.append(pairs(some, letters, gsub.ids))
            some = {}
    return tables + ([pairs(some, letters, gsub.ids)] if some else [])


def add_lookups(font, trie, states, starts, plan, word_glyphs, letter_glyphs, apostrophes, one_pass=False):
    # appends the lookups to the font's gsub and returns the ones a feature
    # has to list. lookups run in the order they are in the font. `one_pass`
    # is the step lookup laid out the slow way, to measure against.
    gsub = Gsub(font)
    ids, glyph, line = gsub.ids, plan.glyph, plan.line
    lower, upper = [glyph[c] for c in ascii_lowercase], [glyph[c] for c in ascii_uppercase]
    lower_lines, upper_lines = [line(c) for c in ascii_lowercase], [line(c) for c in ascii_uppercase]
    mixed = list(plan.mixed.values())
    word_glyphs, letter_glyphs = word_glyphs + mixed, letter_glyphs + mixed

    capital = {"lower": str.lower, "title": lambda c: c.upper() + TITLE, "upper": str.upper}
    first = {name: {glyph[capital[name](c)[0]]: plan.states[s] for (way, c), s in starts.items() if way == name} for name in capital}
    began = [plan.states[s] for s in starts.values()]
    inner = {name: s.letter for name, s in zip(plan.states, states) if not s.start}
    as_typed = {plan.states[s]: capital[way](c) for (way, c), s in starts.items()}
    targets = sorted({to for to, _ in plan.verdicts.values()})
    marks = lambda kind: [(name, letters) for name, (k, *letters) in plan.marks.items() if k == kind]

    make_mixed = gsub.add(single(plan.mixed))
    first_map = gsub.add(single(first["lower"] | first["title"]))
    upper_map = gsub.add(single(first["upper"]))
    step_tables = steps(gsub, plan, states, one_pass)
    verdict_map = gsub.add(multiple(plan.verdicts))
    capital_map = gsub.add(single({name: glyph[c.upper()] for name, c in inner.items()}))
    letter_map = gsub.add(single({name: glyph[c] for name, c in inner.items()} | {name: glyph[c[0]] for name, c in as_typed.items()}))
    capital_lines = gsub.add(single(dict(zip(lower_lines, upper_lines))))

    firsts = sorted(first["lower"] | first["title"] | first["upper"])
    listed = [gsub.add(
        chain([lower], upper, [], ids, make_mixed),  # gOvernment
        chain([upper, lower + upper + mixed], lower, [], ids, make_mixed),  # GOVernment
    )]
    listed += [gsub.add(
        chain([word_glyphs + began], firsts, [], ids),  # mid-word: nothing starts here
        chain([apostrophes, letter_glyphs + began], firsts, [], ids),  # l'teh, o'teh
        chain([[glyph["."], glyph["/"]], word_glyphs + began], firsts, [], ids),  # www.adn.com, /pathway/hsa/
        chain([], [g for g in firsts if g in upper], [upper], ids, upper_map),  # GO
        chain([], firsts, [], ids, first_map),
    )]
    if one_pass:
        listed += [gsub.add(*step_tables)]
    else:
        step = gsub.add(*step_tables)
        listed += [gsub.add(runs(began, lower + upper, max(trie.depth), step, ids))]
    listed += [gsub.add(
        chain([], list(plan.verdicts), [word_glyphs + plan.states], ids),  # more word follows
        chain([], list(plan.verdicts), [], ids, verdict_map),
    )]
    underlined = {name: line(c) for name, c in (inner | as_typed).items()}
    listed += [gsub.add(
        backwards([], underlined, [list(plan.lines)], ids),
        backwards([], underlined, [targets, [END]], ids),
    )]
    listed += [gsub.add(chain([[plan.states[s] for (way, _), s in starts.items() if way == "upper"] + upper], list(inner), [], ids, capital_map))]
    listed += [gsub.add(
        chain([], [t for t in targets if t in underlined], [[END]], ids),  # the verdict stays
        chain([], list(underlined), [], ids, letter_map),
    )]

    swaps = defaultdict(list)  # the letter the left neighbour is shown as -> the marks that say so
    for name, (_, left) in marks("swap"):
        swaps[left].append(name)
    listed += [gsub.add(
        *(backwards(before, becomes, [nodes], ids) for before, becomes, nodes in plan.walk),
        *(backwards([], {l: line(left) for l in lower_lines}, [names], ids) for left, names in swaps.items()),
    )]
    nodes = {name: line(trie.letter[n]) for n, name in plan.nodes.items()}
    listed += [gsub.add(single(nodes | {name: line(shown) for name, (shown, _) in marks("swap")}))]
    listed += [gsub.add(multiple({name: [line(c) for c in pair] for name, pair in marks("pair")}))]
    listed += [gsub.add(ligature({(GONE, l): l for l in lower_lines}))]
    listed += [gsub.add(ligature({(l, END): l for l in lower_lines}))]
    listed += [gsub.add(chain([upper_lines], lower_lines, [], ids, capital_lines))]
    listed += [gsub.add(single({mixed: plain for plain, mixed in plan.mixed.items()}))]
    # substitutes nothing. a rule that matches marks its glyphs "unsafe to
    # break", and chrome keeps earlier shaping up to the last safe point when
    # text is edited (main, commit 330625e).
    everything = word_glyphs + list(plan.lines)
    listed += [gsub.add(chain([], everything, [everything], ids))]
    return listed
