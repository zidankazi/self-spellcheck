"""Size and shaping-time numbers for Self Spellcheck against stock Inter.

    python tools/bench.py            # the real word list
    python tools/bench.py --scale    # plus synthetic lists of 1,000 and 5,000 words

The synthetic lists exist only to see how the approach scales. They are
random letter strings, never written to disk and not part of the font.
"""

from __future__ import annotations

import argparse
import io
import random
import statistics
import sys
import time
from pathlib import Path

import uharfbuzz as hb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spellfont.build import ROOT, build_font, load_base  # noqa: E402
from spellfont.rules import read_pairs  # noqa: E402

TEXT = (
    "The quick brown fox jumps over the lazy dog and will definately recieve "
    "a seperate parcel tommorow, said teh courier from Tehran. Nothing here is "
    "unusual: forty-two words, some numbers like 10:30 or 3 x 4, and (PUNCTUATION). "
) * 40


def compiled(font, flavor=None) -> bytes:
    stream = io.BytesIO()
    font.flavor = flavor
    font.save(stream)
    return stream.getvalue()


def shaping_time(data: bytes, pieces: list[str], repeats: int = 15) -> float:
    """Median seconds to shape all pieces once."""
    font = hb.Font(hb.Face(data))
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        for piece in pieces:
            buffer = hb.Buffer()
            buffer.add_str(piece)
            buffer.guess_segment_properties()
            hb.shape(font, buffer, {})
        samples.append(time.perf_counter() - start)
    return statistics.median(samples)


def synthetic_pairs(count: int, seed: int = 1) -> list[tuple[str, str]]:
    rng = random.Random(seed)
    letters = "abcdefghijklmnopqrstuvwxyz"
    rights: set[str] = set()
    pairs: dict[str, str] = {}
    while len(pairs) < count:
        right = "".join(rng.choice(letters) for _ in range(rng.randint(4, 11)))
        position = rng.randrange(1, len(right) - 1)
        edit = rng.choice(("swap", "replace", "drop", "double"))
        if edit == "swap":
            wrong = right[:position] + right[position + 1] + right[position] + right[position + 2 :]
        elif edit == "replace":
            wrong = right[:position] + rng.choice(letters) + right[position + 1 :]
        elif edit == "drop":
            wrong = right[:position] + right[position + 1 :]
        else:
            wrong = right[:position] + right[position] + right[position:]
        if wrong != right and wrong not in pairs and wrong not in rights:
            pairs[wrong] = right
            rights.add(right)
    return [(w, r) for w, r in pairs.items() if w not in rights]


def report(label: str, pairs, stock_ttf: bytes, stock_woff2: bytes, text_pieces) -> None:
    start = time.perf_counter()
    font, code = build_font(pairs)
    ttf = compiled(font)
    build_seconds = time.perf_counter() - start
    woff2 = compiled(font, "woff2")
    gsub = font["GSUB"].table
    print(f"\n{label}: {len(pairs)} pairs, {len(code.words)} rules")
    print(f"  build time            {build_seconds:6.1f} s")
    print(f"  GSUB lookups added    {len(gsub.LookupList.Lookup) - 90}")
    print(f"  TTF    {len(ttf):>9,} bytes  (stock {len(stock_ttf):,}; +{len(ttf) - len(stock_ttf):,}, +{(len(ttf) / len(stock_ttf) - 1) * 100:.1f}%)")
    print(f"  WOFF2  {len(woff2):>9,} bytes  (stock {len(stock_woff2):,}; +{len(woff2) - len(stock_woff2):,}, +{(len(woff2) / len(stock_woff2) - 1) * 100:.1f}%)")
    for name, pieces in text_pieces.items():
        base = shaping_time(stock_ttf, pieces)
        ours = shaping_time(ttf, pieces)
        words = sum(len(piece.split()) for piece in pieces)
        print(
            f"  shaping, {name:<22} stock {base / words * 1e6:5.2f} us/word, "
            f"ours {ours / words * 1e6:5.2f} us/word  ({ours / base:.2f}x)"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--scale", action="store_true", help="also try synthetic lists of 1,000 and 5,000 words")
    args = parser.parse_args()

    stock = load_base()
    stock_ttf = compiled(stock)
    stock_woff2 = compiled(load_base(), "woff2")
    pieces = {
        "whole paragraphs": [TEXT],
        "one word at a time": TEXT.split(),
    }
    print(f"HarfBuzz {hb.version_string()}, {len(TEXT.split()):,} words of English text")
    report("word list", read_pairs(ROOT / "data" / "misspellings.csv"), stock_ttf, stock_woff2, pieces)
    if args.scale:
        for count in (1000, 5000):
            report(f"synthetic list of {count:,}", synthetic_pairs(count), stock_ttf, stock_woff2, pieces)


if __name__ == "__main__":
    main()
