# word counts for a shard of english wikipedia, cached next to it.
#
# a word here is a stretch of text the font can't see a boundary in: letters,
# digits, underscores, combining accents, hyphens and apostrophes. "Lien-teh"
# and "d'independance" are one word each. counts keep the case as written.

import re
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq

SOURCES = Path(__file__).resolve().parent.parent / "sources"


def texts(shard):
    for batch in pq.ParquetFile(SOURCES / f"{shard}.parquet").iter_batches(columns=["text"], batch_size=2000):
        yield from batch.column("text").to_pylist()


def word_counts(shard):
    cache = SOURCES / f"{shard}.counts.tsv"
    if cache.exists():
        with open(cache) as f:
            return Counter({word: int(count) for word, count in (line.split("\t") for line in f)})
    counts = Counter()
    for text in texts(shard):
        counts.update(re.findall(r"[\w\u0300-\u036f'\u2019\u2010\u2011-]+", text))
    with open(cache, "w") as f:
        f.writelines(f"{word}\t{count}\n" for word, count in counts.most_common())
    return counts
