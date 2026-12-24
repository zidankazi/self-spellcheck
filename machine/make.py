# uv run machine/make.py
# machine/words.txt + inter regular -> build/SpellingMachine-Regular.{ttf,woff2}

import logging
import sys
from pathlib import Path
from string import ascii_letters

from fontTools.ttLib.tables._g_l_y_f import Glyph

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "font"))
from boundaries import classify
from build import load_inter
from underline import add_underlined

from automaton import Trie, machine
from lookups import LINE, Plan, add_lookups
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


def build_font(words, protected):
    font = load_inter()
    cmap = font.getBestCmap()
    glyph = {c: cmap[ord(c)] for c in ascii_letters + "./"}
    kinds = classify(font)
    trie = Trie(words)
    states, starts, _ = machine(trie, protected)
    plan = Plan(trie, states, glyph)

    add_underlined(font, {glyph[c] + LINE: glyph[c] for c in ascii_letters})
    add_empty(font, plan.glyphs)
    ours = add_lookups(font, trie, states, starts, plan, *kinds)
    for record in font["GSUB"].table.FeatureList.FeatureRecord:
        if record.FeatureTag == "calt":  # one record, shared by every script and language
            record.Feature.LookupListIndex += ours
    font["OS/2"].usMaxContext = max(font["OS/2"].usMaxContext, max(trie.depth) + 2)
    rename(font)
    return font


def main():
    logging.disable(logging.WARNING)  # fonttools is chatty about offsets
    font = build_font(*read())
    out = ROOT / "build"
    out.mkdir(exist_ok=True)
    font.save(out / "SpellingMachine-Regular.ttf")
    font.flavor = "woff2"
    font.save(out / "SpellingMachine-Regular.woff2")
    size = lambda name: (out / name).stat().st_size
    print(f"SpellingMachine-Regular.ttf    {size('SpellingMachine-Regular.ttf'):,} bytes")
    print(f"SpellingMachine-Regular.woff2  {size('SpellingMachine-Regular.woff2'):,} bytes")


if __name__ == "__main__":
    main()
