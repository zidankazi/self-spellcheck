import io
from dataclasses import dataclass

import pytest
import uharfbuzz as hb

from build import INTER, ROOT, build_font
from rules import SUFFIX, read_words


@dataclass(frozen=True)
class Glyph:
    name: str
    cluster: int
    advance: int
    x_offset: int
    y_offset: int


class Shaper:
    def __init__(self, data):
        self.font = hb.Font(hb.Face(data))

    def run(self, text, features):
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(self.font, buffer, features or {})
        return buffer

    def shape(self, text, features=None):
        buffer = self.run(text, features)
        return [
            Glyph(self.font.glyph_to_string(info.codepoint), info.cluster, pos.x_advance, pos.x_offset, pos.y_offset)
            for info, pos in zip(buffer.glyph_infos, buffer.glyph_positions)
        ]

    def unsafe_to_break(self, text):
        return [bool(info.flags & hb.GlyphFlags.UNSAFE_TO_BREAK) for info in self.run(text, None).glyph_infos]


def plain(glyphs):
    # underlined copies as their originals
    return [Glyph(g.name.removesuffix(SUFFIX), g.cluster, g.advance, g.x_offset, g.y_offset) for g in glyphs]


def look(glyphs):
    # what is drawn and where, whichever characters it came from
    return [(g.name, g.advance, g.x_offset, g.y_offset) for g in plain(glyphs)]


def compiled(font):
    stream = io.BytesIO()
    font.save(stream)
    return stream.getvalue()


@pytest.fixture(scope="session")
def words():
    return read_words(ROOT / "data/misspellings.csv")


@pytest.fixture(scope="session")
def font_bytes(words):
    return compiled(build_font(words)[0])


@pytest.fixture(scope="session")
def inter_bytes():
    return (INTER / "Inter-Regular.ttf").read_bytes()


@pytest.fixture(scope="session")
def ours(font_bytes):
    return Shaper(font_bytes)


@pytest.fixture(scope="session")
def inter(inter_bytes):
    return Shaper(inter_bytes)


@pytest.fixture(scope="session")
def no_underline(words):
    return Shaper(compiled(build_font(words, underline=False)[0]))


@pytest.fixture(scope="session")
def machine_font():
    from make import build_font as build_machine
    from vocabulary import read

    return build_machine(*read())


@pytest.fixture(scope="session")
def machine(machine_font):
    return Shaper(compiled(machine_font))
