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

from automaton import Trie, machine
from lookups import Plan, add_lookups
from slips import corrections
from vocabulary import read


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


def build_font(words, protected, one_pass=False):
    font = load_inter()
    cmap = font.getBestCmap()
    glyph = {c: cmap[ord(c)] for c in ascii_letters + "./"}
    kinds = classify(font)
    trie = Trie(words)
    states, starts = machine(trie, protected)
    plan = Plan(trie, states, starts, glyph)
    glyphs = len(font.getGlyphOrder()) + 1 + len(plan.lines) + len(plan.empty)
    if glyphs > 0xFFFF:
        raise ValueError(f"needs {glyphs:,} glyphs, and a font holds 65,535")

    add_underlined(font, plan.lines)
    add_empty(font, plan.empty)
    ours = add_lookups(font, trie, states, starts, plan, *kinds, one_pass=one_pass)
    for record in font["GSUB"].table.FeatureList.FeatureRecord:
        if record.FeatureTag == "calt":  # one record, shared by every script and language
            record.Feature.LookupListIndex += ours
    font["OS/2"].usMaxContext = max(font["OS/2"].usMaxContext, max(trie.depth) + 2)
    rename(font)
    return font


def main():
    logging.disable(logging.WARNING)  # fonttools is chatty about offsets
    words, protected = read()
    font = build_font(words, protected)
    out = ROOT / "build"
    out.mkdir(exist_ok=True)
    font.save(out / "SpellingMachine-Regular.ttf")
    font.flavor = "woff2"
    font.save(out / "SpellingMachine-Regular.woff2")
    inter = load_inter()
    inter.flavor = "woff2"
    inter.save(out / "Inter-Regular.woff2")
    shutil.copy(INTER / "LICENSE.txt", out / "OFL.txt")
    shown = corrections(words, protected.__contains__)
    (out / "SpellingMachine.json").write_text(json.dumps(shown))

    size = lambda name: (out / name).stat().st_size
    print(f"{len(words)} words, {len(shown):,} slips")
    print(f"SpellingMachine-Regular.woff2  {size('SpellingMachine-Regular.woff2'):,} bytes")
    print(f"Inter-Regular.woff2            {size('Inter-Regular.woff2'):,} bytes")


if __name__ == "__main__":
    main()
