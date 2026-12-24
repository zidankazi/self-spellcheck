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
from collections import Counter, defaultdict

from corpus import SOURCES

WORD = re.compile(r"[\w\u0300-\u036f'\u2019\u2010\u2011-]+")


def edits(part):
    # (repository, the line's words before, after, whether it is a typo fix), for "chosen" or "held-out"
    with gzip.open(SOURCES / "github-typo-corpus.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            commit = json.loads(line)
            odd = hashlib.sha1(commit["repo"].encode()).digest()[0] % 2
            if odd != (part == "held-out"):
                continue
            for edit in commit["edits"]:
                if edit["src"]["lang"] == "eng" and edit["tgt"]["lang"] == "eng":
                    yield commit["repo"], WORD.findall(edit["src"]["text"]), WORD.findall(edit["tgt"]["text"]), edit.get("is_typo")


def typos(part):
    # {(typed, fixed): the repositories it was fixed in}. the fix can have an
    # apostrophe in it ("dont" to "don't"), the typo is letters only.
    found = defaultdict(set)
    for repo, before, after, is_typo in edits(part):
        changed = [(a, b) for a, b in zip(before, after) if a != b]
        if is_typo and len(before) == len(after) and len(changed) == 1:
            typed, fixed = changed[0][0], changed[0][1].replace("\u2019", "'")
            if typed.isascii() and typed.isalpha() and fixed.isascii() and fixed.replace("'", "").isalpha():
                found[typed, fixed].add(repo)
    return found


def written(part):
    # how often each word is written in the corrected lines, in lowercase
    return Counter(word.lower() for _, _, after, _ in edits(part) for word in after)
