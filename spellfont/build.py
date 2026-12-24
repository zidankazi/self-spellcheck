"""Build Self Spellcheck from Inter Regular and data/misspellings.csv.

    python -m spellfont.build              # underline on (default)
    python -m spellfont.build --no-underline

Writes to build/: the TTF and WOFF2, the generated feature file, stock Inter
as WOFF2 (for the demo and for size comparison) and the OFL license.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
from pathlib import Path

from fontTools.ttLib import TTFont

from .classes import classify
from .glyphs import Underline, add_underlined_variants
from .layout import add_feature_code
from .rules import build_feature_code, read_pairs

ROOT = Path(__file__).resolve().parent.parent
BASE_DIR = ROOT / "vendor" / "inter-4.1"
BASE_FONT = BASE_DIR / "Inter-Regular.ttf"
BASE_SHA256 = "40d692fce188e4471e2b3cba937be967878f631ad3ebbbdcd587687c7ebe0c82"
BASE_DESCRIPTION = "Inter 4.1 (https://github.com/rsms/inter)"

FAMILY = "Self Spellcheck"
STYLE = "Regular"
VERSION_NOTE = "Self Spellcheck prototype 0.1"
FEATURE_TAG = "calt"


def load_base() -> TTFont:
    digest = hashlib.sha256(BASE_FONT.read_bytes()).hexdigest()
    if digest != BASE_SHA256:
        raise SystemExit(f"{BASE_FONT} is not the pinned Inter release (sha256 {digest})")
    # Keep Inter's timestamps so that the same inputs give the same bytes.
    return TTFont(BASE_FONT, recalcTimestamp=False)


def rename(font: TTFont, family: str) -> None:
    """Name the family. Inter's copyright, trademark and license stay as is."""
    name = font["name"]
    postscript = family.replace(" ", "") + "-" + STYLE
    version = name.getDebugName(5)
    for name_id, value in {
        1: family,
        2: STYLE,
        3: f"{VERSION_NOTE};{postscript}",
        4: f"{family} {STYLE}",
        5: f"{version};{VERSION_NOTE}",
        6: postscript,
        10: f"Based on {BASE_DESCRIPTION}. Displays a fixed list of common "
        "misspellings corrected; the underlying text is unchanged.",
    }.items():
        name.setName(value, name_id, 3, 1, 0x409)


def build_font(pairs, *, underline: bool = True, style: Underline = Underline(), family: str = FAMILY):
    """Return (font, feature code) for the given word pairs."""
    font = load_base()
    cmap = font.getBestCmap()
    characters = {c for pair in pairs for word in pair for c in word + word.upper()}
    glyph_for = {c: cmap[ord(c)] for c in sorted(characters)}
    word_glyphs, letter_glyphs, apostrophe_glyphs = classify(font)

    code = build_feature_code(
        pairs,
        glyph_for,
        word_glyphs,
        letter_glyphs,
        apostrophe_glyphs,
        underline=underline,
        feature_tag=FEATURE_TAG,
    )
    if code.variants:
        add_underlined_variants(font, code.variants, style)
    add_feature_code(font, code.text, FEATURE_TAG)
    rename(font, family)
    return font, code


def save(font: TTFont, path: Path, flavor: str | None = None) -> None:
    font.flavor = flavor
    font.save(path)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--words", type=Path, default=ROOT / "data" / "misspellings.csv")
    parser.add_argument("--out", type=Path, default=ROOT / "build")
    parser.add_argument(
        "--no-underline",
        dest="underline",
        action="store_false",
        help="show corrected words without the underline",
    )
    parser.add_argument("--underline-top", type=int, default=Underline.top)
    parser.add_argument("--underline-thickness", type=int, default=Underline.thickness)
    parser.add_argument("--name", default="SelfSpellcheck-Regular", help="output file name")
    args = parser.parse_args(argv)

    pairs = read_pairs(args.words)
    style = Underline(top=args.underline_top, thickness=args.underline_thickness)
    font, code = build_font(pairs, underline=args.underline, style=style)

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"{args.name}.fea").write_text(code.text, encoding="utf-8")
    save(font, args.out / f"{args.name}.ttf")
    save(font, args.out / f"{args.name}.woff2", "woff2")

    stock = load_base()
    save(stock, args.out / "Inter-Regular.woff2", "woff2")
    shutil.copyfile(BASE_FONT, args.out / "Inter-Regular.ttf")
    shutil.copyfile(BASE_DIR / "LICENSE.txt", args.out / "OFL.txt")

    print(f"{len(pairs)} pairs -> {len(code.words)} rules, underline {'on' if args.underline else 'off'}")
    for path in sorted(args.out.glob("*.*")):
        if path.suffix in (".ttf", ".woff2"):
            print(f"  {path.relative_to(ROOT)}  {path.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
