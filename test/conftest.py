from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path

import pytest
import uharfbuzz as hb
from fontTools.ttLib import TTFont

from spellfont.build import BASE_FONT, ROOT, build_font
from spellfont.rules import VARIANT_SUFFIX, read_pairs


@dataclass(frozen=True)
class Glyph:
    name: str
    cluster: int
    advance: int
    x_offset: int
    y_offset: int


class Shaper:
    """Shapes text with HarfBuzz the way a browser does by default."""

    def __init__(self, data: bytes):
        self.data = data
        self.face = hb.Face(data)
        self.font = hb.Font(self.face)

    def shape(self, text: str, features: dict[str, bool] | None = None) -> list[Glyph]:
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(self.font, buffer, features or {})
        return [
            Glyph(
                self.font.glyph_to_string(info.codepoint),
                info.cluster,
                position.x_advance,
                position.x_offset,
                position.y_offset,
            )
            for info, position in zip(buffer.glyph_infos, buffer.glyph_positions)
        ]

    def names(self, text: str, features: dict[str, bool] | None = None) -> list[str]:
        return [glyph.name for glyph in self.shape(text, features)]


def plain(glyphs: list[Glyph]) -> list[Glyph]:
    """Replace underlined variants by their base glyphs."""
    return [
        Glyph(g.name.removesuffix(VARIANT_SUFFIX), g.cluster, g.advance, g.x_offset, g.y_offset)
        for g in glyphs
    ]


def without_clusters(glyphs: list[Glyph]) -> list[tuple]:
    return [(g.name, g.advance, g.x_offset, g.y_offset) for g in glyphs]


def _compiled(font: TTFont) -> bytes:
    stream = io.BytesIO()
    font.save(stream)
    return stream.getvalue()


@pytest.fixture(scope="session")
def pairs() -> list[tuple[str, str]]:
    return read_pairs(ROOT / "data" / "misspellings.csv")


@pytest.fixture(scope="session")
def font_bytes(pairs) -> bytes:
    return _compiled(build_font(pairs)[0])


@pytest.fixture(scope="session")
def stock_bytes() -> bytes:
    return Path(BASE_FONT).read_bytes()


@pytest.fixture(scope="session")
def ours(font_bytes) -> Shaper:
    return Shaper(font_bytes)


@pytest.fixture(scope="session")
def stock(stock_bytes) -> Shaper:
    return Shaper(stock_bytes)


@pytest.fixture(scope="session")
def ours_plain(pairs) -> Shaper:
    """The build with the underline switched off."""
    return Shaper(_compiled(build_font(pairs, underline=False)[0]))
