# uv run machine/make.py
# machine/words.txt + inter regular -> build/SpellingMachine-Regular.{ttf,woff2}
# also writes stock inter as woff2 for the demo, inter's license, and what
# slips.py says every slip is shown as, for the browser checks.

import json
import logging
import shutil
import sys
from pathlib import Path
from string import ascii_letters

from fontTools.ttLib.tables._g_l_y_f import Glyph

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "font"))
from boundaries import classify
from build import INTER, load_inter
from underline import add_underlined

from automaton import KNOWN, NAME, TARGET, Graph, machine
from lookups import Plan, add_lookups
from slips import corrections, fits
from vocabulary import read

sys.setrecursionlimit(10000)  # the machine is made a state at a time, as deep as a word is long


def add_empty(font, names):
    # glyphs with no outline and no width. they only exist between lookups.
    font["glyf"].glyphOrder += names
    font.setGlyphOrder(font["glyf"].glyphOrder)
    for name in names:
        font["glyf"].glyphs[name] = Glyph()
        font["hmtx"].metrics[name] = (0, 0)


def rename(font):
    names = {
        1: "Spelling Machine",
        3: "Spelling Machine prototype;SpellingMachine-Regular",
        4: "Spelling Machine Regular",
        6: "SpellingMachine-Regular",
        10: "Based on Inter 4.1 (https://github.com/rsms/inter). Displays a word typed with "
        "one slip as the word that was meant; the text itself is not changed.",
    }
    for name_id, value in names.items():
        font["name"].setName(value, name_id, 3, 1, 0x409)


def strings(words, known, names):
    # everything the map has in it. a slip that fits two words stays as
    # typed, like a slip that is a word.
    two = {typed for typed, fit in fits(words).items() if len(fit) > 1}
    return dict.fromkeys(names, NAME) | dict.fromkeys(known | two, KNOWN) | dict.fromkeys(words, TARGET)


def build_font(words, known, names, one_pass=False):
    font = load_inter()
    cmap = font.getBestCmap()
    glyph = {c: cmap[ord(c)] for c in ascii_letters + "./"}
    kinds = classify(font)
    states, starts = machine(Graph(strings(words, known, names)))
    plan = Plan(states, glyph)
    glyphs = len(font.getGlyphOrder()) + 1 + len(plan.lines) + len(plan.empty)
    if glyphs > 0xFFFF:
        raise ValueError(f"needs {glyphs:,} glyphs, and a font holds 65,535")

    add_underlined(font, plan.lines)
    add_empty(font, plan.empty)
    longest = max(map(len, words))
    ours = add_lookups(font, states, starts, plan, longest, *kinds, one_pass=one_pass)
    for record in font["GSUB"].table.FeatureList.FeatureRecord:
        if record.FeatureTag == "calt":  # one record, shared by every script and language
            record.Feature.LookupListIndex += ours
    font["OS/2"].usMaxContext = max(font["OS/2"].usMaxContext, longest + 2)
    rename(font)
    return font


def main():
    logging.disable(logging.WARNING)  # fonttools is chatty about offsets
    words, known, names = read()
    font = build_font(words, known, names)
    out = ROOT / "build"
    out.mkdir(exist_ok=True)
    font.save(out / "SpellingMachine-Regular.ttf")
    font.flavor = "woff2"
    font["post"].formatType = 3.0  # no glyph names: a third of a megabyte nobody reads
    font.save(out / "SpellingMachine-Regular.woff2")
    inter = load_inter()
    inter.flavor = "woff2"
    inter.save(out / "Inter-Regular.woff2")
    shutil.copy(INTER / "LICENSE.txt", out / "OFL.txt")
    shown = corrections(words, known, names)
    (out / "SpellingMachine.json").write_text(json.dumps(shown))

    size = lambda name: (out / name).stat().st_size
    print(f"{len(words):,} words, {len(shown):,} slips")
    print(f"SpellingMachine-Regular.woff2  {size('SpellingMachine-Regular.woff2'):,} bytes")
    print(f"Inter-Regular.woff2            {size('Inter-Regular.woff2'):,} bytes")


if __name__ == "__main__":
    main()
