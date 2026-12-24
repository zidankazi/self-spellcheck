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
#   verdict    a state at the end of a word, that stands for a word typed
#              with one slip, becomes the node its last letter stands on,
#              with a mark after it
#   walk       right to left, from the verdict to the slip: walk.py
#   underline  everything left of the slip, then everything right of it,
#              becomes an underlined letter
#   restore    states that are left become plain letters, capitals in an
#              UPPERCASE word
#   finish     the two letters of a swap change places, a left-out letter
#              comes back, a letter typed twice joins the next one, the mark
#              goes
#   capitals   the underlined letters of an UPPERCASE word become capitals
#   whole      as on main: nothing is safe to break inside a word

from collections import defaultdict
from math import isqrt
from string import ascii_lowercase, ascii_uppercase

from tables import after_each, backwards, chain, ligature, lookup, multiple, pairs, runs, single
from walk import TITLE, shape, stand_ins
from walk import tables as walk_tables

LINE = ".spell"  # the underlined copy of a letter, as on main
FIRST = ".first"  # the capital of a Titlecase word. drawn like any capital
MIXED = ".mixed"  # a letter the machine can't read
END = "_end"
SUBTABLE = 2500  # rules in one subtable, to stay inside what a 16-bit offset reaches


class Plan:
    # the walk's tables with glyph names in them, what each verdict becomes,
    # and every glyph that has to be added to the font for the lookups
    def __init__(self, states, glyph):
        self.glyph, self.marks = glyph, {}
        stands = stand_ins(states)
        self.states = [f"_s{i}" for i in range(max([len(states), *(i + 1 for i in stands.values())]))]
        self.stands = {self.states[i]: self.line(letter) for (_, letter), i in stands.items()}
        self.walk = [
            ({self.states[i]: self.name(to) for i, to in mapping.items()}, [self.states[i] for i in right])
            for mapping, right in walk_tables(states, stands)
        ]
        self.verdicts = {name: [self.states[stands[s.verdict[0], s.letter]], END] for name, s in zip(self.states, states) if s.verdict}
        self.mixed = {glyph[c]: glyph[c] + MIXED for c in ascii_lowercase + ascii_uppercase}
        self.lines = {self.line(c): glyph[c[0]] for c in list(ascii_lowercase + ascii_uppercase) + [c + TITLE for c in ascii_uppercase]}
        # states a letter leads to get glyphs next to each other, in the
        # order `steps` counts them in. moving along a row is then adding a
        # number to a glyph id, and turning states back into letters is long
        # runs of one value.
        self.reached = defaultdict(dict)  # letter -> the states it leads to, numbered as met
        for s in states:
            for letter, to in s.moves.items():
                self.reached[letter].setdefault(to, len(self.reached[letter]))
        place = lambda i: (states[i].letter, self.reached[states[i].letter].get(i, len(states)))
        self.ordered = [self.states[i] for i in sorted(range(len(states)), key=place)]
        extra = self.states[len(states) :]
        self.empty = self.ordered + extra + sorted(self.marks) + [END] + list(self.mixed.values())

    def line(self, letter):
        return self.glyph[letter[0]] + FIRST * letter.endswith(TITLE) + LINE

    def name(self, token):
        kind, *rest = token
        if kind == "state":
            return self.states[rest[0]]
        name = "_" + kind + "".join("." + self.line(c).removesuffix(LINE) for c in rest)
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
    # the glyphs of a row are next to each other, so the second is one number
    # for the whole font: so many glyphs further on.
    glyph = plan.glyph
    letters = [[glyph[c], glyph[c.upper()]] for c in ascii_lowercase]
    reached = plan.reached
    width = isqrt(max(map(len, reached.values()))) + 1
    rows = defaultdict(dict)
    for letter, numbered in reached.items():
        names = [plan.states[to] for to in numbered]
        for n in range(0, len(names), width):
            rows[n // width] |= {glyph[letter]: names[n], glyph[letter.upper()]: names[n]}
    row_at = {n: gsub.add(single(mapping)) for n, mapping in rows.items()}
    along_at = {n: gsub.add(single(dict(zip(plan.ordered, plan.ordered[n:])))) for n in range(1, width)}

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


def add_lookups(font, states, starts, plan, longest, word_glyphs, letter_glyphs, apostrophes, one_pass=False):
    # appends the lookups to the font's gsub and returns the ones a feature
    # has to list. lookups run in the order they are in the font. `longest`
    # is the longest word. `one_pass` is the step lookup laid out the slow
    # way, to measure against.
    gsub = Gsub(font)
    ids, glyph, line = gsub.ids, plan.glyph, plan.line
    lower, upper = [glyph[c] for c in ascii_lowercase], [glyph[c] for c in ascii_uppercase]
    lower_lines, upper_lines = [line(c) for c in ascii_lowercase], [line(c) for c in ascii_uppercase]
    mixed = list(plan.mixed.values())
    word_glyphs, letter_glyphs = word_glyphs + mixed, letter_glyphs + mixed

    named = dict(zip(plan.states, states))
    first = {way: {glyph[shape(states[s])[0]]: plan.states[s] for (w, _), s in starts.items() if w == way} for way in ("lower", "title", "upper")}
    began = [plan.states[s] for s in starts.values()]
    capital_starts = [plan.states[s] for (way, _), s in starts.items() if way != "lower"]
    inner = [name for name, s in named.items() if not s.start]
    marks = lambda kind: [(name, letters) for name, (k, *letters) in plan.marks.items() if k == kind]
    every_mark = list(plan.marks)

    make_mixed = gsub.add(single(plan.mixed))
    first_map = gsub.add(single(first["lower"] | first["title"]))
    upper_map = gsub.add(single(first["upper"]))
    step_tables = steps(gsub, plan, states, one_pass)
    verdict_map = gsub.add(multiple(plan.verdicts))
    stand_map = gsub.add(single(plan.stands))
    capital_map = gsub.add(single({name: glyph[named[name].letter.upper()] for name in inner}))
    letter_map = gsub.add(single({name: glyph[shape(s)[0]] for name, s in named.items()}))
    capital_lines = gsub.add(single(dict(zip(lower_lines, upper_lines))))
    show = {c: gsub.add(single(dict.fromkeys(lower_lines, line(c)))) for c in sorted({right for _, (_, right) in marks("swap")})}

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
        listed += [gsub.add(runs(began, lower + upper, longest, step, ids))]
    # a slip that is a name stays when it has a capital. the capital is at
    # the start of the word, any number of letters back.
    names = [name for name in plan.verdicts if named[name].verdict[1]]
    listed += [gsub.add(
        chain([], list(plan.verdicts), [word_glyphs + plan.states], ids),  # more word follows
        *(chain([plan.states] * back + [capital_starts], names, [], ids) for back in range(longest + 1) if names),
        chain([], list(plan.verdicts), [], ids, verdict_map),
    )]
    listed += [gsub.add(*(backwards([], mapping, [right], ids) for mapping, right in plan.walk))]
    underlined = {name: line(shape(s)) for name, s in named.items()}
    listed += [gsub.add(backwards([], underlined, [list(plan.lines) + every_mark], ids))]
    listed += [gsub.add(chain([list(plan.lines) + every_mark], list(plan.stands), [], ids, stand_map))]
    listed += [gsub.add(chain([[plan.states[s] for (way, _), s in starts.items() if way == "upper"] + upper], inner, [], ids, capital_map))]
    listed += [gsub.add(chain([], list(named), [], ids, letter_map))]

    by_right = defaultdict(list)  # the letter the right neighbour is shown as -> the marks that say so
    for name, (_, right) in marks("swap"):
        by_right[right].append(name)
    listed += [gsub.add(*(chain([names], lower_lines, [], ids, show[right]) for right, names in by_right.items()))] if by_right else []
    listed += [gsub.add(single({name: line(shown) for name, (shown, _) in marks("swap")}))] if by_right else []
    listed += [gsub.add(multiple({name: [line(c) for c in pair] for name, pair in marks("pair")}))]
    twice = {(name, l): l for name, _ in marks("gone") for l in lower_lines}
    twice |= {(name, line(first.lower())): line(first) for name, (first,) in marks("double")}
    listed += [gsub.add(ligature(twice))]
    listed += [gsub.add(ligature({(l, END): l for l in lower_lines}))]
    listed += [gsub.add(chain([upper_lines], lower_lines, [], ids, capital_lines))]
    listed += [gsub.add(single({mixed: plain for plain, mixed in plan.mixed.items()}))]
    # substitutes nothing. a rule that matches marks its glyphs "unsafe to
    # break", and chrome keeps earlier shaping up to the last safe point when
    # text is edited (main, commit 330625e).
    everything = word_glyphs + list(plan.lines)
    listed += [gsub.add(chain([], everything, [everything], ids))]
    return listed
