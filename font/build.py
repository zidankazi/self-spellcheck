# uv run font/build.py [--no-underline]
# data/misspellings.csv + inter regular -> build/SelfSpellcheck-Regular.{ttf,woff2}
# also writes the generated feature code, and stock inter as woff2 for the demo.

import hashlib
import shutil
import sys
from pathlib import Path

from fontTools.ttLib import TTFont

from boundaries import classify
from merge import add_feature_code
from rules import feature_code, read_pairs
from underline import add_underlined

ROOT = Path(__file__).resolve().parent.parent
INTER = ROOT / "vendor/inter-4.1"
INTER_SHA256 = "40d692fce188e4471e2b3cba937be967878f631ad3ebbbdcd587687c7ebe0c82"


def load_inter():
    data = (INTER / "Inter-Regular.ttf").read_bytes()
    assert hashlib.sha256(data).hexdigest() == INTER_SHA256, "not the pinned inter 4.1"
    # keep inter's timestamps, so the same inputs give the same bytes
    return TTFont(INTER / "Inter-Regular.ttf", recalcTimestamp=False)


def rename(font):
    # only the names change. inter's copyright, trademark and license stay.
    names = {
        1: "Self Spellcheck",
        3: "Self Spellcheck prototype;SelfSpellcheck-Regular",
        4: "Self Spellcheck Regular",
        6: "SelfSpellcheck-Regular",
        10: "Based on Inter 4.1 (https://github.com/rsms/inter). Displays a fixed list "
        "of common misspellings corrected; the text itself is not changed.",
    }
    for name_id, value in names.items():
        font["name"].setName(value, name_id, 3, 1, 0x409)


def build_font(pairs, underline=True):
    font = load_inter()
    cmap = font.getBestCmap()
    glyph = {char: cmap[ord(char)] for word in sum(pairs, ()) for char in word + word.upper()}
    code, copies = feature_code(pairs, glyph, *classify(font), underline=underline)
    if copies:
        add_underlined(font, copies)
    add_feature_code(font, code)
    rename(font)
    return font, code


def main():
    pairs = read_pairs(ROOT / "data/misspellings.csv")
    font, code = build_font(pairs, underline="--no-underline" not in sys.argv)

    out = ROOT / "build"
    out.mkdir(exist_ok=True)
    (out / "SelfSpellcheck-Regular.fea").write_text(code)
    font.save(out / "SelfSpellcheck-Regular.ttf")
    font.flavor = "woff2"
    font.save(out / "SelfSpellcheck-Regular.woff2")

    inter = load_inter()
    inter.flavor = "woff2"
    inter.save(out / "Inter-Regular.woff2")
    shutil.copy(INTER / "LICENSE.txt", out / "OFL.txt")

    size = lambda name: (out / name).stat().st_size
    print(f"{len(pairs)} pairs")
    print(f"SelfSpellcheck-Regular.woff2  {size('SelfSpellcheck-Regular.woff2'):,} bytes")
    print(f"Inter-Regular.woff2           {size('Inter-Regular.woff2'):,} bytes")


if __name__ == "__main__":
    main()
