# what the speed benches share: the text, and how shaping is timed

import io
import time

import uharfbuzz as hb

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


def shape_time(data, pieces, words=len(WORDS)):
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
    return sorted(times)[7] / words * 1e6
