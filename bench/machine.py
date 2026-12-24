# uv run bench/machine.py [words...]
# the spelling machine against stock inter and the list on main: glyphs, file
# size, build time and harfbuzz shaping time. with numbers, also machines for
# that many words, to see how far the approach goes. those need sources/
# (uv run data/fetch.py).
#
# "a slip" is the time to shape one word the machine corrects, typed on its
# own, which is the slow path: the walk back only runs in such words.

import logging
import os
import sys
import time
from pathlib import Path

import uharfbuzz as hb

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "font"), str(ROOT / "machine")]
import build as on_main
from automaton import Trie, machine
from make import build_font
from rules import read_words
from slips import corrections
from timing import TEXT, WORDS, compiled, shape_time
from vocabulary import choose, dictionaries, read

logging.disable(logging.WARNING)  # fonttools is chatty about offsets


def report(label, build, slips=()):
    t0 = time.perf_counter()
    try:
        font = build()
    except ValueError as error:
        return print(f"\n{label}\n  does not build: {error}")
    ttf = compiled(font)
    seconds = time.perf_counter() - t0
    print(f"\n{label}")
    print(f"  glyphs                {len(font.getGlyphOrder()):,}")
    print(f"  build                 {seconds:.1f}s")
    print(f"  ttf                   {len(ttf):,} bytes")
    print(f"  woff2                 {len(compiled(font, 'woff2')):,} bytes")
    print(f"  whole text at once    {shape_time(ttf, [TEXT]):.2f} us/word")
    print(f"  one word at a time    {shape_time(ttf, WORDS):.2f} us/word")
    if slips:
        print(f"  a slip                {shape_time(ttf, slips, len(slips)):.2f} us/word")


def machine_report(label, words, protected, **layout):
    states, _ = machine(Trie(words), protected)
    slips = sorted(corrections(words, protected.__contains__))
    print(f"\n{label}: {len(slips):,} slips, {len(states):,} states, {sum(len(s.moves) for s in states):,} moves", end="")
    report("", lambda: build_font(words, protected, **layout), slips[:: max(len(slips) // 1000, 1)])


print(f"harfbuzz {hb.version_string()}, {len(WORDS):,} words, load {os.getloadavg()[0]:.1f}")
report("inter regular", on_main.load_inter)
report("the list on main, 1,000 pairs", lambda: on_main.build_font(read_words(ROOT / "data/misspellings.csv"))[0])
machine_report("the machine, 200 words", *read())
machine_report("the same, with the step rules listed by letter and tried one by one", *read(), one_pass=True)
if sys.argv[1:]:
    known = dictionaries()
    for count in map(int, sys.argv[1:]):
        words, protected = choose(count, *known)
        machine_report(f"the machine, {count:,} words", words, set(protected))
