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

The other 4,340 pairs are not taken from anywhere. `make_list.py` writes them:

- 2,868 are strings one or two slips away from a dictionary word (two letters
  swapped, a letter dropped, doubled or mistyped). The GitHub Typo Corpus is
  only used to count how many repositories fixed each one. The next section
  is why.
- 201 are one of those, or one of OpenOffice's, with the word's ending
  changed.
- 1,251 are the simple slips of the 100 words of five letters or more that
  Wikipedia uses most.
- 18 are contractions from SCOWL with the apostrophe taken out, and 2 more
  are in `include.csv`.

One rule in that script looks at the corpus for more than a count: a typo
fixed in ten repositories or more, nine in ten of them to the same word, is
kept even when it could be a slip of another word. That is still a count,
of how often each candidate correction was chosen.

## The GitHub Typo Corpus, and what its terms say

This is my reading of the terms. It is not legal advice, and where I say
something is uncertain, it is.

What the sources state:

- The dataset's own README, under
  [Terms](https://github.com/mhagiwara/github-typo-corpus#terms): "The
  copyright and license terms of the individual commits and texts contained
  in the dataset follow the terms of the repositories they belong to. We
  collect and publish the GitHub Typo Corpus under GitHub's Acceptable Use
  Policies—5. Scraping and API Usage Restrictions. Let us know if you find
  any copyright issues regarding the dataset." The repository has no license
  file, and GitHub reports no license for it.
- The paper ([Hagiwara and Mita, 2019](https://arxiv.org/abs/1911.12893),
  section 4.1): a repository "has to be distributed under a permissive
  license to allow derived work", and "we allowed apache-2.0 [...], mit [...],
  bsd-3-clause [...], bsd-2-clause [...], cc0-1.0 [...], unlicense [...],
  cc-by-4.0 [...], and bsl-1.0". Also: "A repository's number of stars, size,
  and license are determined as of the event", meaning at the time of a pull
  request between November 2017 and September 2019.
- The collection code agrees:
  [`VALID_LICENSES`](https://github.com/mhagiwara/github-typo-corpus/blob/master/src/collect_repositories.py)
  is the same eight.
- GitHub's [Acceptable Use Policies](https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies#7-information-usage-restrictions),
  the section the README points to (now numbered 7): "You may use information
  from our Service for the following reasons [...]: Researchers may use
  public, non-personal information from the Service for research purposes,
  only if any publications resulting from that research are open access.
  Archivists may use public information from the Service for archival
  purposes." And: "You may not use information from the Service [...] for
  spamming purposes".
- The copy. The download link in the README returns 404. `fetch.py` takes the
  Wayback Machine's capture of that same URL from 17 February 2026 (SHA-256
  `98219d27...`). Every record in it has the repository URL and commit hash,
  so each one can be traced. A copy on Hugging Face with those fields
  stripped and no license is what I used before I found this one; it is no
  longer used.

Three ways to use it:

1. **Only to count, with the pairs written here.** Nothing from the corpus is
   reproduced, in the repository or in the font: what comes out is a number
   per candidate. None of the terms above restrict that. What stays
   uncertain: the corpus as a compilation has no license of its own, and
   GitHub's policy speaks of research and archival use and doesn't mention
   anything else. No attribution is required by the terms; the paper is
   credited here anyway. **This is the one I built.**
2. **Taking word pairs from records traced to permissively licensed
   repositories.** The terms point to each repository's license, and by the
   paper and the code all of them were one of eight permissive licenses when
   collected. Those allow reuse; MIT, BSD, Apache and BSL ask that the
   copyright and license notice stay with "all copies or substantial
   portions", and CC BY asks for attribution. What stays uncertain: whether a
   two-word pair is a portion of anything, whether a license has changed
   since 2019, and again the compilation. Done carefully it would mean
   recording, for each pair, the repositories it came from and their
   licenses.
3. **Taking pairs from the whole corpus without tracing.** The same terms as
   2, on the authors' word that every repository qualified, with nothing
   checked.

The list comes out nearly the same under 1 as it would under 2, because a
typo that many people make is a single slip of a common word. The difference
is where the words come from: under 1 the corpus contributes counts.

## Used to filter the list, not included

| What | Where | License |
|---|---|---|
| SCOWL 2020.12.07: English words, names and abbreviations | https://downloads.sourceforge.net/project/wordlist/SCOWL/2020.12.07/ | Permissive, copyright Kevin Atkinson and others; see its `Copyright` file |
| US Census 2010 surnames, as republished by FiveThirtyEight | https://github.com/fivethirtyeight/data at `4c1ff5e`, `most-common-name/surnames.csv` | CC BY 4.0; the census data is public domain |
| First names | https://github.com/dominictarr/random-name at `468ae50`, `first-names.txt` | MIT |
| Hunspell dictionaries for Spanish, French, German, Italian, Portuguese and Dutch | https://github.com/wooorm/dictionaries at `8cfea40` | es GPL-3.0/LGPL-3.0/MPL-1.1, fr MPL-2.0, de GPL-2.0/GPL-3.0, it GPL-3.0, pt LGPL-3.0/MPL-2.0, nl BSD-3-Clause/CC BY 3.0 |
| English Wikipedia, 20231101 dump, shards 19 to 22 of 41: word frequencies, and every spelling in them | https://huggingface.co/datasets/wikimedia/wikipedia at `b04c8d1` | CC BY-SA 3.0 and GFDL |

These decide which pairs are removed, how the generated ones are ranked, and
which 100 words get their simple slips. The slips are made by a rule from
common English words, and SCOWL and Wikipedia only say which words are
common. No typo is taken from any of them, so their terms don't reach the
font.

## Used to measure, not included

| What | Where | License |
|---|---|---|
| English Wikipedia shard 23 of 41: false corrections, half-typed words | as above | CC BY-SA 3.0 and GFDL |
| Wikipedia's list of common misspellings, for machines: coverage of ordinary misspellings | https://en.wikipedia.org/wiki/Wikipedia:Lists_of_common_misspellings/For_machines at revision 1199637275 | CC BY-SA 4.0 and GFDL |
| GitHub Typo Corpus, the half of its repositories that no word was ranked on: coverage | as above | as above |

Wikipedia's list is share-alike, which is why it is not a source of words.
Measuring with it is a different thing: `fetch.py` downloads it, a script
counts how many of its entries the font corrects, and nothing from it is
copied into the repository or the font. I looked at one half of the list
(by a hash of each entry) while deciding how to rank candidates, as a
number and not entry by entry, and `bench/coverage.py` reports on the other
half. No pair was added because it is on that list.

## Considered and not used

- Wikipedia's lists of common misspellings, and the lists built on them
  (codespell, typos, misspell), as a source of words: CC BY-SA at the root,
  which doesn't fit an OFL font.
- Birkbeck, Holbrook, Aspell and Norvig's error lists: no clear license.
