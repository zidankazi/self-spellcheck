# uv run bench/speed.py [list.csv or a number of pairs]...
# font size and harfbuzz shaping time against stock inter, for the list in
# data/ or another one. with a number, for a made-up word list of that size
# (random letters, never written to disk), to see how the approach scales.

import io
import logging
import random
import sys
import time
from pathlib import Path

import uharfbuzz as hb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "font"))
from build import ROOT, build_font, load_inter
from rules import forms, read_words

logging.disable(logging.WARNING)  # fonttools is chatty about offsets at 1,000 pairs

TEXT = (
    "The quick brown fox jumps over the lazy dog and will definately recieve "
    "a seperate parcel tommorow, said teh courier from Tehran. Nothing here is "
    "unusual: forty-two words, some numbers like 10:30 or 3 x 4, and (PUNCTUATION). "
) * 40
WORDS = TEXT.split()


def compiled(font, flavor=None):
    stream = io.BytesIO()
    font.flavor = flavor
    font.save(stream)
    return stream.getvalue()


def shape_time(data, pieces):
    # median of 15, in microseconds per word
    font = hb.Font(hb.Face(data))
    times = []
    for _ in range(15):
        t0 = time.perf_counter()
        for piece in pieces:
            buffer = hb.Buffer()
            buffer.add_str(piece)
            buffer.guess_segment_properties()
            hb.shape(font, buffer, {})
        times.append(time.perf_counter() - t0)
    return sorted(times)[7] / len(WORDS) * 1e6


def made_up(count):
    rng = random.Random(1)
    letters = "abcdefghijklmnopqrstuvwxyz"
    pairs, rights = {}, set()
    while len(pairs) < count:
        right = "".join(rng.choice(letters) for _ in range(rng.randint(4, 11)))
        i = rng.randrange(1, len(right) - 1)
        wrong = rng.choice([
            right[:i] + right[i + 1] + right[i] + right[i + 2 :],  # swapped
            right[:i] + rng.choice(letters) + right[i + 1 :],  # wrong letter
            right[:i] + right[i + 1 :],  # dropped
            right[:i] + right[i] + right[i:],  # doubled
        ])
        if wrong != right and wrong not in pairs and wrong not in rights and right not in pairs:
            pairs[wrong] = right
            rights.add(right)
    return [form for pair in pairs.items() for form in forms(*pair)]


def report(label, words, inter_ttf, inter_woff2):
    t0 = time.perf_counter()
    font, _ = build_font(words)
    ttf = compiled(font)
    seconds = time.perf_counter() - t0
    woff2 = compiled(font, "woff2")
    print(f"\n{label}")
    print(f"  build                 {seconds:.1f}s")
    print(f"  ttf                   {len(ttf):,} bytes  (+{len(ttf) - len(inter_ttf):,})")
    print(f"  woff2                 {len(woff2):,} bytes  (+{len(woff2) - len(inter_woff2):,})")
    for name, pieces in (("whole text at once", [TEXT]), ("one word at a time", WORDS)):
        base, ours = shape_time(inter_ttf, pieces), shape_time(ttf, pieces)
        print(f"  {name}    {ours:.2f} us/word  (inter {base:.2f}, {ours / base:.2f}x)")


inter_ttf, inter_woff2 = compiled(load_inter()), compiled(load_inter(), "woff2")
print(f"harfbuzz {hb.version_string()}, {len(WORDS):,} words")
print(f"inter regular: ttf {len(inter_ttf):,} bytes, woff2 {len(inter_woff2):,} bytes")
for arg in sys.argv[1:] or ["data/misspellings.csv"]:
    if arg.isdigit():
        report(f"{int(arg):,} made-up pairs", made_up(int(arg)), inter_ttf, inter_woff2)
    else:
        report(arg, read_words(ROOT / arg), inter_ttf, inter_woff2)
