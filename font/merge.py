# add generated feature code to inter's existing gsub.
#
# fonttools' feature compiler writes a whole new gsub, which would drop
# inter's own features. so the code is compiled on its own and its lookups
# are appended to inter's list. appending matters: substitutions run in list
# order, so the spelling rules see the glyphs inter would have displayed.

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString


def nested_records(subtable):
    # the compiler picks whichever contextual format is smallest: format 3
    # for a short word list, 1 and 2 once there are thousands of rules
    if subtable.Format == 3:
        return [subtable.SubstLookupRecord]
    sets, rules = ("ChainSubRuleSet", "ChainSubRule") if subtable.Format == 1 else ("ChainSubClassSet", "ChainSubClassRule")
    return [rule.SubstLookupRecord for rule_set in getattr(subtable, sets) if rule_set for rule in getattr(rule_set, rules)]


def add_feature_code(font, code):
    inter = font["GSUB"]
    max_context = font["OS/2"].usMaxContext
    del font["GSUB"]
    addOpenTypeFeaturesFromString(font, code, tables=["GSUB"])
    compiled = font["GSUB"].table
    font["GSUB"] = inter
    font["OS/2"].usMaxContext = max(max_context, font["OS/2"].usMaxContext)  # the compiler lowered it

    lookups = inter.table.LookupList.Lookup
    offset = len(lookups)
    for lookup in compiled.LookupList.Lookup:
        for subtable in lookup.SubTable:
            subtable = getattr(subtable, "ExtSubTable", subtable)
            if type(subtable).__name__ != "ChainContextSubst":
                continue
            for records in nested_records(subtable):
                for record in records:
                    record.LookupListIndex += offset
                # last position first. a nested ligature or multiple
                # substitution changes the glyph count, and going backwards
                # the positions still to do never move.
                records.sort(key=lambda record: -record.SequenceIndex)
        lookups.append(lookup)

    ours = [offset + i for i in compiled.FeatureList.FeatureRecord[0].Feature.LookupListIndex]
    for record in inter.table.FeatureList.FeatureRecord:
        if record.FeatureTag == "calt":  # one record, shared by every script and language
            record.Feature.LookupListIndex += ours
