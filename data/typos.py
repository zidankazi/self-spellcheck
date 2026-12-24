# one-word typos from the github typo corpus, split in two by repository.
#
# the corpus is lines from "fix typo" commits, before and after. a typo here
# is an english line pair its authors' classifier calls a typo, that differs
# in exactly one word. half the repositories are for choosing words from and
# the other half for measuring, so no project's habits are on both sides.

import gzip
import hashlib
import json
import re
from collections import defaultdict

from corpus import SOURCES

WORD = re.compile(r"[\w\u0300-\u036f'\u2019\u2010\u2011-]+")


def typos(part):
    # {(typed, fixed): the repositories it was fixed in}, for "chosen" or "held-out"
    found = defaultdict(set)
    with gzip.open(SOURCES / "github-typo-corpus.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            commit = json.loads(line)
            odd = hashlib.sha1(commit["repo"].encode()).digest()[0] % 2
            if odd != (part == "held-out"):
                continue
            for edit in commit["edits"]:
                if not edit.get("is_typo") or edit["src"]["lang"] != "eng" or edit["tgt"]["lang"] != "eng":
                    continue
                before, after = WORD.findall(edit["src"]["text"]), WORD.findall(edit["tgt"]["text"])
                changed = [(a, b) for a, b in zip(before, after) if a != b]
                if len(before) == len(after) and len(changed) == 1:
                    typed, fixed = changed[0]
                    if typed.isascii() and typed.isalpha() and fixed.isascii() and fixed.isalpha():
                        found[typed, fixed].add(commit["repo"])
    return found
