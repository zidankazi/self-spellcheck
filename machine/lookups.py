# the machine as gsub lookups.
#
# a glyph can only be told what came before it by the glyphs that came before
# it. so the state of the machine is kept in the letters themselves: after
# the machine has read a letter, the letter is a glyph that stands for the
# state the machine is now in. these glyphs are never drawn. before the
# lookups finish every one is a plain letter again, or an underlined one.
#
# the lookups run in this order, each over the whole text:
#   start      the first letter of every word becomes its state
#   step       a state and the letter after it: the letter becomes the next
#              state. a rule consumes both glyphs, so one pass moves every
#              word on by one letter, and the lookup is listed once for each
#              letter of the longest word
#   verdict    a state at the end of a word, that stands for one word typed
#              with one slip, becomes the last node of that word
#   underline  right to left: states before a verdict become underlined letters
#   restore    states that are left become plain letters
#   walk       right to left: walk.py
#   finish     nodes become underlined letters, a left-out letter comes back,
#              a letter typed twice joins the next one
#   whole      as on main: nothing is safe to break inside a word

from collections import defaultdict
from string import ascii_letters

from tables import backwards, chain, ligature, lookup, multiple, pairs, single
from walk import rules as walk_rules

LINE = ".spell"  # the underlined copy of a letter, as on main
SUBTABLE = 3000  # rules in one subtable, to stay inside what a 16-bit offset reaches


def state(index):
    return f"_s{index}"


class Plan:
    # the walk's rules with glyph names in them, what each verdict becomes,
    # and every glyph that has to be added to the font for the lookups
    def __init__(self, trie, states, glyph):
        self.glyph, self.marks = glyph, {}
        self.nodes = {self.name(("node", n)): self.line(trie.letter[n]) for n in range(len(trie.letter)) if trie.depth[n] >= 2}
        self.walk = [
            ([[self.line(c) for c in letters] for letters in before], {self.line(c): self.name(to) for c, to in becomes.items()}, [self.name(("node", n)) for n in nodes])
            for before, becomes, nodes in walk_rules(trie)
        ]
        self.verdicts = {}
        for index, s in enumerate(states):
            if s.verdict:
                how, node = s.verdict
                swap = ("swap", trie.letter[node], trie.letter[trie.parents[node][0]])
                self.verdicts[state(index)] = self.name(("node", node) if how == "match" else swap)
        self.glyphs = [state(i) for i in range(len(states))] + list(self.nodes) + sorted(self.marks)

    def line(self, letter):
        return self.glyph[letter] + LINE

    def name(self, token):
        kind, *rest = token
        if kind == "node":
            return f"_n{rest[0]}"
        name = "_" + kind + "".join("." + self.glyph[letter] for letter in rest)
        self.marks[name] = token
        return name


class Gsub:
    def __init__(self, font):
        self.lookups = font["GSUB"].table.LookupList.Lookup
        self.ids = font.getReverseGlyphMap()
        self.first = len(self.lookups)

    def add(self, *subtables):
        self.lookups.append(lookup(list(subtables)))
        return len(self.lookups) - 1


def steps(gsub, states, glyph):
    # the subtables of the step lookup. the letter's new glyph comes from a
    # small lookup the rule points at. a lookup has one answer per letter, so
    # the nth move on a letter goes in the nth of them.
    maps, rules = [], {}
    used = defaultdict(int)
    for index, s in enumerate(states):
        for letter, to in s.moves.items():
            if used[letter] == len(maps):
                maps.append({})
            maps[used[letter]][glyph[letter]] = state(to)
            rules.setdefault(state(index), []).append((glyph[letter], used[letter]))
            used[letter] += 1
    at = [gsub.add(single(mapping)) for mapping in maps]
    tables, some = [], {}
    for first, seconds in rules.items():
        some[first] = [(second, at[n]) for second, n in seconds]
        if sum(map(len, some.values())) >= SUBTABLE:
            tables.append(pairs(some, gsub.ids))
            some = {}
    return tables + ([pairs(some, gsub.ids)] if some else [])


def add_lookups(font, trie, states, starts, plan, word_glyphs, letter_glyphs, apostrophes):
    # appends the lookups to the font's gsub and returns the ones a feature
    # has to list. lookups run in the order they are in the font.
    gsub = Gsub(font)
    ids, glyph, line = gsub.ids, plan.glyph, plan.line
    lines = [line(c) for c in ascii_letters]
    every_state = {state(i): s.letter for i, s in enumerate(states)}

    first_map = gsub.add(single({glyph[c]: state(s) for c, s in starts.items() if s is not None}))
    verdict_map = gsub.add(single(plan.verdicts))
    step_tables = steps(gsub, states, glyph)

    firsts = [glyph[c] for c, s in starts.items() if s is not None]
    began = [state(s) for s in starts.values() if s is not None]
    listed = [gsub.add(
        chain([word_glyphs + began], firsts, [], ids),  # mid-word: nothing starts here
        chain([apostrophes, letter_glyphs + began], firsts, [], ids),  # l'teh, o'teh
        chain([[glyph["."], glyph["/"]], word_glyphs + began], firsts, [], ids),  # www.adn.com, /pathway/hsa/
        chain([], firsts, [], ids, first_map),
    )]
    listed += [gsub.add(*step_tables) for _ in range(max(trie.depth))]
    listed += [gsub.add(
        chain([], list(plan.verdicts), [word_glyphs + list(every_state)], ids),  # more word follows
        chain([], list(plan.verdicts), [], ids, verdict_map),
    )]
    ends = lines + sorted(set(plan.verdicts.values()))
    listed += [gsub.add(backwards([], {s: line(c) for s, c in every_state.items()}, [ends], ids))]
    listed += [gsub.add(single({s: glyph[c] for s, c in every_state.items()}))]

    marks = lambda kind: [(name, letters) for name, (k, *letters) in plan.marks.items() if k == kind]
    swaps = defaultdict(list)  # the letter the left neighbour is shown as -> the marks that say so
    for name, (_, left) in marks("swap"):
        swaps[left].append(name)
    listed += [gsub.add(
        *(backwards(before, becomes, [nodes], ids) for before, becomes, nodes in plan.walk),
        *(backwards([], {l: line(left) for l in lines}, [names], ids) for left, names in swaps.items()),
    )]
    listed += [gsub.add(single(plan.nodes | {name: line(shown) for name, (shown, _) in marks("swap")}))]
    listed += [gsub.add(multiple({name: [line(c) for c in pair] for name, pair in marks("pair")}))]
    listed += [gsub.add(ligature({("_gone", l): l for l in lines}))]
    # substitutes nothing. a rule that matches marks its glyphs "unsafe to
    # break", and chrome keeps earlier shaping up to the last safe point when
    # text is edited (main, commit 330625e).
    listed += [gsub.add(chain([], word_glyphs + lines, [word_glyphs + lines], ids))]
    return listed
