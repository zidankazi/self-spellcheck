# Sources

`uv run data/fetch.py` downloads everything here into `sources/`, pinned to a
commit or release and checked by SHA-256. None of it is committed. Only the
first one ends up in the font.

## The word list

| | |
|---|---|
| What | Apache OpenOffice's English autocorrect list, `acor_en-US.dat` (`DocumentList.xml` inside it) |
| Where | https://github.com/apache/openoffice at commit `085a44c2023a98250ef1ad97f49ab703c89f5773`, `main/extras/source/autotext/lang/en-US/` |
| License | Apache License 2.0. A copy is in `APACHE-2.0.txt` |
| Notice | Apache OpenOffice, Copyright 2011-2026 The Apache Software Foundation. This product includes software developed at The Apache Software Foundation (https://www.apache.org/). |
| Used for | The misspelling and correction pairs in `misspellings.csv`. Changes: only single lowercase words are taken, and `make_list.py` drops the pairs listed in `dropped.csv` |

Three rows are mine and not from OpenOffice: seperate, tommorow and tommorrow.

Apache 2.0 lets the pairs be redistributed inside an OFL font as long as the
license and the notice above travel with it. `font/build.py` puts
`APACHE-2.0.txt` in `build/` next to `OFL.txt`.

## Used to filter the list, not included

| What | Where | License |
|---|---|---|
| SCOWL 2020.12.07: English words, names and abbreviations | https://downloads.sourceforge.net/project/wordlist/SCOWL/2020.12.07/ | Permissive, copyright Kevin Atkinson and others; see its `Copyright` file |
| US Census 2010 surnames, as republished by FiveThirtyEight | https://github.com/fivethirtyeight/data at `4c1ff5e`, `most-common-name/surnames.csv` | CC BY 4.0; the census data is public domain |
| First names | https://github.com/dominictarr/random-name at `468ae50`, `first-names.txt` | MIT |
| Hunspell dictionaries for Spanish, French, German, Italian, Portuguese and Dutch | https://github.com/wooorm/dictionaries at `8cfea40` | es GPL-3.0/LGPL-3.0/MPL-1.1, fr MPL-2.0, de GPL-2.0/GPL-3.0, it GPL-3.0, pt LGPL-3.0/MPL-2.0, nl BSD-3-Clause/CC BY 3.0 |
| English Wikipedia, 20231101 dump, shard 19 of 41: word frequencies | https://huggingface.co/datasets/wikimedia/wikipedia at `b04c8d1` | CC BY-SA 3.0 and GFDL |

These decide which OpenOffice pairs are removed. No word from them is added
to the list, so their terms don't reach the font.

## Used to measure, not included

| What | Where | License |
|---|---|---|
| English Wikipedia shards 19, 20 and 21 of 41 | as above | CC BY-SA 3.0 and GFDL |
| GitHub Typo Corpus (Hagiwara and Mita, 2019), a copy without its metadata | https://huggingface.co/datasets/chirunder/github_typo_corrections at `57d581f` | None stated on this copy. The authors' terms are those of the repositories each commit came from. Their own download link no longer works |

## Considered and not used

- Wikipedia's lists of common misspellings, and the lists built on them
  (codespell, typos, misspell): CC BY-SA at the root, which doesn't fit an
  OFL font.
- The GitHub Typo Corpus as a source of words. It has the best evidence of
  how often each typo is made, but its terms are a mix of per-repository
  licenses and the only copy I could find carries no license at all. It is
  used here to measure coverage and nothing else.
- Birkbeck, Holbrook, Aspell and Norvig's error lists: no clear license.
