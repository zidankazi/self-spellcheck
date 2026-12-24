"""Turn misspelling -> correction pairs into OpenType feature rules.

GSUB cannot replace one glyph sequence by another in a single rule
(`sub t e h by t h e;` is invalid), so every word becomes one chaining
contextual rule that matches the whole misspelling and calls small nested
lookups at individual positions:

* one glyph  -> one glyph    single substitution     (letters that differ)
* two glyphs -> one glyph    ligature substitution   (an extra letter typed)
* one glyph  -> two glyphs   multiple substitution   (a letter left out)

A misspelling and its correction are aligned by edit distance first, so only
the positions that really differ change glyph count. Everything else stays
one glyph per typed character, which keeps the caret on glyph boundaries.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

CASES = ("lower", "title", "upper")
VARIANT_SUFFIX = ".spell"


@dataclass(frozen=True)
class Slot:
    """`typed` characters that are displayed as `shown` characters."""

    typed: str
    shown: str


@dataclass(frozen=True)
class Word:
    wrong: str
    right: str
    slots: tuple[Slot, ...]


def read_pairs(path: Path) -> list[tuple[str, str]]:
    """Read and validate the CSV. Entries are lowercase ASCII words."""
    pairs: list[tuple[str, str]] = []
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            wrong = (row.get("misspelling") or "").strip()
            right = (row.get("correction") or "").strip()
            if not wrong and not right:
                continue
            pairs.append((wrong, right))

    wrongs = [wrong for wrong, _ in pairs]
    for wrong, right in pairs:
        for word in (wrong, right):
            if not (word.isascii() and word.isalpha() and word.islower()):
                raise ValueError(f"{word!r}: entries must be lowercase a-z")
        if len(wrong) < 2:
            raise ValueError(f"{wrong!r}: misspelling too short")
        if wrong == right:
            raise ValueError(f"{wrong!r}: misspelling equals its correction")
        if wrongs.count(wrong) > 1:
            raise ValueError(f"{wrong!r}: listed more than once")
        if right in wrongs:
            raise ValueError(f"{right!r}: a correction is itself a misspelling")
    return pairs


def align(wrong: str, right: str) -> tuple[Slot, ...]:
    """Align two words by edit distance and group the result into slots.

    Each slot is 1:1 (same or substituted letter), 2+:1 (extra letters were
    typed; they merge with a neighbouring letter) or 1:2+ (letters were left
    out; they are emitted with a neighbouring letter).
    """
    n, m = len(wrong), len(right)
    cost = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        cost[i][0] = i
    for j in range(m + 1):
        cost[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost[i][j] = min(
                cost[i - 1][j - 1] + (wrong[i - 1] != right[j - 1]),
                cost[i - 1][j] + 1,
                cost[i][j - 1] + 1,
            )

    ops: list[tuple[str, str]] = []  # (typed, shown), "" for a gap
    i, j = n, m
    while i or j:
        if i and j and cost[i][j] == cost[i - 1][j - 1] + (wrong[i - 1] != right[j - 1]):
            ops.append((wrong[i - 1], right[j - 1]))
            i, j = i - 1, j - 1
        elif i and cost[i][j] == cost[i - 1][j] + 1:
            ops.append((wrong[i - 1], ""))
            i -= 1
        else:
            ops.append(("", right[j - 1]))
            j -= 1
    ops.reverse()

    # Group gaps with a neighbouring letter. A doubled or dropped letter
    # goes with its twin ("mm" shown as "m", "r" shown as "rr") so the merged
    # cluster is one repeated letter; otherwise with the letter before it.
    slots: list[list[str]] = []
    lead_typed = lead_shown = ""
    for index, (typed, shown) in enumerate(ops):
        if typed and shown:
            slots.append([lead_typed + typed, lead_shown + shown])
            lead_typed = lead_shown = ""
            continue
        gap = typed or shown
        following = ops[index + 1] if index + 1 < len(ops) else ("", "")
        twin_before = bool(slots) and slots[-1][0][-1] == gap == slots[-1][1][-1]
        twin_after = following[0] == gap == following[1]
        if slots and (twin_before or not twin_after):
            slots[-1][0] += typed
            slots[-1][1] += shown
        else:
            lead_typed += typed
            lead_shown += shown
    if not slots or lead_typed or lead_shown:
        raise ValueError(f"{wrong!r} -> {right!r}: cannot be aligned letter by letter")

    for typed, shown in slots:
        if len(typed) > 1 and len(shown) > 1:
            raise ValueError(
                f"{wrong!r} -> {right!r}: needs a {len(typed)}:{len(shown)} "
                "replacement, which this prototype does not build"
            )
    return tuple(Slot(typed, shown) for typed, shown in slots)


def apply_case(word: str, case: str) -> str:
    if case == "lower":
        return word
    if case == "title":
        return word[0].upper() + word[1:]
    if case == "upper":
        return word.upper()
    raise ValueError(case)


def expand(pairs: list[tuple[str, str]]) -> list[Word]:
    """All case variants, longest misspelling first.

    Order matters: rules in a lookup are tried in order and the first match
    wins, and each word carries a "followed by a word character -> do
    nothing" rule. A short misspelling that is a prefix of a longer one must
    therefore come after it.
    """
    words = [
        Word(apply_case(wrong, case), apply_case(right, case), ())
        for wrong, right in pairs
        for case in CASES
    ]
    words = [Word(w.wrong, w.right, align(w.wrong, w.right)) for w in words]
    return sorted(words, key=lambda w: (-len(w.wrong), w.wrong))


class _LookupPool:
    """Packs `input -> output` mappings into as few lookups as possible.

    One lookup can hold only one output per input, so `e -> h` (in "teh")
    and `e -> a` (in "seperate") need separate lookups.
    """

    def __init__(self, prefix: str):
        self.prefix = prefix
        self.lookups: list[dict[tuple[str, ...], tuple[str, ...]]] = []

    def name_for(self, key: tuple[str, ...], value: tuple[str, ...]) -> str:
        for index, mapping in enumerate(self.lookups):
            if mapping.get(key, value) == value:
                mapping[key] = value
                return f"{self.prefix}_{index}"
        self.lookups.append({key: value})
        return f"{self.prefix}_{len(self.lookups) - 1}"


@dataclass
class FeatureCode:
    text: str
    variants: dict[str, str]  # underlined variant glyph -> base glyph
    words: list[Word]


def build_feature_code(
    pairs: list[tuple[str, str]],
    glyph_for: dict[str, str],
    word_glyphs: list[str],
    letter_glyphs: list[str],
    apostrophe_glyphs: list[str],
    *,
    underline: bool = True,
    feature_tag: str = "calt",
) -> FeatureCode:
    """Generate the feature file text.

    `glyph_for` maps a character to its glyph name. The three glyph lists
    define word boundaries; see `classes.py`.
    """
    words = expand(pairs)
    variants: dict[str, str] = {}

    def shown_glyph(char: str) -> str:
        base = glyph_for[char]
        if not underline:
            return base
        variants[base + VARIANT_SUFFIX] = base
        return base + VARIANT_SUFFIX

    single = _LookupPool("spell_single")
    ligature = _LookupPool("spell_ligature")
    multiple = _LookupPool("spell_multiple")

    if underline:
        # Seed the first single lookup with "same letter, underlined" so the
        # unchanged letters of every word share one lookup.
        for word in words:
            for slot in word.slots:
                if len(slot.typed) == 1 and slot.typed == slot.shown:
                    key = (glyph_for[slot.typed],)
                    single.name_for(key, (shown_glyph(slot.shown),))

    rule_lines: list[str] = []
    for word in words:
        parts: list[str] = []
        for slot in word.slots:
            typed = tuple(glyph_for[c] for c in slot.typed)
            shown = tuple(shown_glyph(c) for c in slot.shown)
            if typed == shown:
                lookup = None  # underline off and the letter is unchanged
            elif len(typed) == 1 and len(shown) == 1:
                lookup = single.name_for(typed, shown)
            elif len(shown) == 1:
                lookup = ligature.name_for(typed, shown)
            else:
                lookup = multiple.name_for(typed, shown)
            parts.append(f"{typed[0]}'" + (f" lookup {lookup}" if lookup else ""))
            parts.extend(f"{glyph}'" for glyph in typed[1:])
        marked = " ".join(f"{glyph_for[c]}'" for c in word.wrong)
        rule_lines.append(f"  # {word.wrong} -> {word.right}")
        rule_lines.append(f"  ignore sub {marked} @SPELL_WORD;")
        rule_lines.append(f"  sub {' '.join(parts)};")

    starts = sorted({glyph_for[word.wrong[0]] for word in words})
    all_word_glyphs = list(word_glyphs) + sorted(variants)
    all_letter_glyphs = list(letter_glyphs) + sorted(variants)

    out: list[str] = [
        "# Generated by spellfont from data/misspellings.csv. Do not edit.",
        "languagesystem DFLT dflt;",
        "languagesystem latn dflt;",
        "",
        "# Glyphs that continue a word: letters, combining marks, digits, underscore.",
        f"@SPELL_WORD = [{' '.join(all_word_glyphs)}];",
        "# Letters only (used for the apostrophe rule).",
        f"@SPELL_LETTER = [{' '.join(all_letter_glyphs)}];",
        f"@SPELL_APOSTROPHE = [{' '.join(apostrophe_glyphs)}];",
        "# First letters of all misspellings.",
        f"@SPELL_START = [{' '.join(starts)}];",
        "",
    ]
    for pool, statement in ((single, "sub {} by {};"), (ligature, "sub {} by {};"), (multiple, "sub {} by {};")):
        for index, mapping in enumerate(pool.lookups):
            name = f"{pool.prefix}_{index}"
            out.append(f"lookup {name} {{")
            for key, value in mapping.items():
                out.append("  " + statement.format(" ".join(key), " ".join(value)))
            out.append(f"}} {name};")
            out.append("")

    out += [
        "lookup spell_words {",
        "  # Not at the start of a word: do nothing at this position.",
        "  ignore sub @SPELL_WORD @SPELL_START';",
        "  # Letter + apostrophe before it (l'teh, o'teh): part of a longer word.",
        "  ignore sub @SPELL_LETTER @SPELL_APOSTROPHE @SPELL_START';",
        *rule_lines,
        "} spell_words;",
        "",
        "# Changes nothing on screen. A rule that matches marks its glyphs as",
        "# 'unsafe to break' for the shaping engine. Chrome re-uses earlier",
        "# shaping results up to such a mark when text is edited; without this",
        "# it keeps the stale glyphs of a half-typed word and never shows the",
        "# correction when the last letter arrives.",
        "lookup spell_keep_words_whole {",
        "  ignore sub @SPELL_WORD' @SPELL_WORD;",
        "} spell_keep_words_whole;",
        "",
        f"feature {feature_tag} {{",
        "  lookup spell_words;",
        "  lookup spell_keep_words_whole;",
        f"}} {feature_tag};",
        "",
    ]
    return FeatureCode("\n".join(out), variants, words)
