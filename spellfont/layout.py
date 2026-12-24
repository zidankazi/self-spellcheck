"""Compile generated feature code and add it to the font's existing GSUB.

fontTools' feature compiler writes a whole new GSUB table, which would throw
away Inter's own features. So the generated code is compiled on its own and
its lookups are appended to Inter's lookup list.

Appending matters: substitutions run in lookup-list order, so the spelling
rules run after every Inter substitution (composition of accents, Inter's
own contextual alternates, ...) and see the same glyphs Inter would display.
"""

from __future__ import annotations

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.ttLib import TTFont


def add_feature_code(font: TTFont, feature_code: str, feature_tag: str) -> list[int]:
    """Append the lookups in `feature_code`; return their new indices."""
    original = font["GSUB"]
    max_context = font["OS/2"].usMaxContext
    del font["GSUB"]
    addOpenTypeFeaturesFromString(font, feature_code, tables=["GSUB"])
    compiled = font["GSUB"].table
    font["GSUB"] = original
    # The compiler set this from the generated code alone.
    font["OS/2"].usMaxContext = max(max_context, font["OS/2"].usMaxContext)
    table = original.table

    offset = len(table.LookupList.Lookup)
    for lookup in compiled.LookupList.Lookup:
        for subtable in lookup.SubTable:
            subtable = getattr(subtable, "ExtSubTable", subtable)
            records = getattr(subtable, "SubstLookupRecord", None)
            if records is None:
                continue
            if type(subtable).__name__ != "ChainContextSubst" or subtable.Format != 3:
                raise NotImplementedError("unexpected contextual subtable in generated code")
            for record in records:
                record.LookupListIndex += offset
            # Apply nested lookups from the last position to the first. A
            # nested ligature or multiple substitution changes the number of
            # glyphs; working backwards means positions still to be handled
            # never shift, whatever the shaping engine does about that.
            records.sort(key=lambda record: -record.SequenceIndex)
        table.LookupList.Lookup.append(lookup)
    table.LookupList.LookupCount = len(table.LookupList.Lookup)

    top_level = sorted(
        {
            index + offset
            for record in compiled.FeatureList.FeatureRecord
            if record.FeatureTag == feature_tag
            for index in record.Feature.LookupListIndex
        }
    )
    if not top_level:
        raise ValueError(f"generated code has no {feature_tag!r} feature")

    # Every script/language in Inter must end up running the new lookups.
    features = table.FeatureList.FeatureRecord
    touched: set[int] = set()
    for script_record in table.ScriptList.ScriptRecord:
        script = script_record.Script
        systems = [script.DefaultLangSys] + [r.LangSys for r in script.LangSysRecord]
        for system in systems:
            if system is None:
                continue
            indices = [i for i in system.FeatureIndex if features[i].FeatureTag == feature_tag]
            if not indices:
                raise NotImplementedError(
                    f"{script_record.ScriptTag} has a language without {feature_tag!r}"
                )
            touched.update(indices)
    for index in touched:
        feature = features[index].Feature
        feature.LookupListIndex = list(feature.LookupListIndex) + top_level
        feature.LookupCount = len(feature.LookupListIndex)
    return top_level
