# uv run data/fetch.py
# downloads what the word list and the measurements are made from into sources/.
# every file is pinned to a commit or release and checked against its sha256.
# data/SOURCES.md says what each one is and what its license allows.

import hashlib
import urllib.request
from pathlib import Path

SOURCES = Path(__file__).resolve().parent.parent / "sources"
GITHUB = "https://raw.githubusercontent.com"
HF = "https://huggingface.co/datasets"
HUNSPELL = f"{GITHUB}/wooorm/dictionaries/8cfea406b505e4d7df52d5a19bce525df98c54ab/dictionaries"
WIKI = f"{HF}/wikimedia/wikipedia/resolve/b04c8d1ceb2f5cd4588862100d08de323dccfbaa/20231101.en"

FILES = {
    "acor_en-US.dat": (
        f"{GITHUB}/apache/openoffice/085a44c2023a98250ef1ad97f49ab703c89f5773/main/extras/source/autotext/lang/en-US/acor_en-US.dat",
        "6c33244af810e8b568a140b850283d828e2478240ba8ec8e1dec9a905c3ec400",
    ),
    "scowl-2020.12.07.tar.gz": (
        "https://downloads.sourceforge.net/project/wordlist/SCOWL/2020.12.07/scowl-2020.12.07.tar.gz",
        "5587667caa20c4891390c2d42dbb4d5c4c3f41bee77af1457ece3ba23fb859cc",
    ),
    "surnames.csv": (
        f"{GITHUB}/fivethirtyeight/data/4c1ff5e3aef1816ae04af63218015066e186c147/most-common-name/surnames.csv",
        "1498e6a40db61e5edcbd93d9dded9e5249e1a2e9db7571ecc8468c6d6e6acdf7",
    ),
    "subtitles-en-50k.txt": (
        f"{GITHUB}/hermitdave/FrequencyWords/525f9b560de45753a5ea01069454e72e9aa541c6/content/2018/en/en_50k.txt",
        "5351ff405b1126ef555791dd4d9798a48e3e9a501a9fc481a9da957752cfb458",
    ),
    "first-names.txt": (
        f"{GITHUB}/dominictarr/random-name/468ae50d63f1d1ecb417d1b119748df9191431e7/first-names.txt",
        "17d20fdf5281781bf2f2f73119e39d040f5a6da40ffa93d2cab06027df5fb37d",
    ),
    "hunspell-es.dic": (f"{HUNSPELL}/es/index.dic", "907f786a8ceb3456722b20ad91dd4dbe99c5c16e45015ea63155e36f26b06d2c"),
    "hunspell-fr.dic": (f"{HUNSPELL}/fr/index.dic", "984e933237bc1224a48f42828233be9b03228260ef67aa8e2bdddcd03a26230d"),
    "hunspell-de.dic": (f"{HUNSPELL}/de/index.dic", "b5c781a0cf6f285fb6b9b8ab02fbea104b987104a1efdda8a835837e89e3ec77"),
    "hunspell-it.dic": (f"{HUNSPELL}/it/index.dic", "b1348fbdb6f441ea9dd7e33b2cfcb96ead39ccd5e48bf894972774cd5aa86abb"),
    "hunspell-pt.dic": (f"{HUNSPELL}/pt/index.dic", "32e2edd83541d58613bcc83ef731a79aadf85ed57e977a16c6b5f711a7a36cee"),
    "hunspell-nl.dic": (f"{HUNSPELL}/nl/index.dic", "be192fdc36efd39dde0fb9a5a113143e0a906782e81ed68a74a710edced378d0"),
    "wiki-dev.parquet": (
        f"{WIKI}/train-00019-of-00041.parquet",
        "99c23125b0dd115d68f4a921376880e307bdfcbf3bfd66ae4ed90e853e1dadac",
    ),
    "wiki-dev2.parquet": (
        f"{WIKI}/train-00020-of-00041.parquet",
        "79ee06627f4ba2fec056fcd23c077a29238bbcbacc3187e8d1a0b47e663e9c7a",
    ),
    "wiki-heldout2.parquet": (
        f"{WIKI}/train-00022-of-00041.parquet",
        "50ba80435bf2fd0b818533a1ca3118454a3ae275dc2250e0b68dc852dd03f3d2",
    ),
    "wiki-heldout3.parquet": (
        f"{WIKI}/train-00023-of-00041.parquet",
        "b722b7e4039c65382286b6aa5a35f9a4c5d3536b758c346a94af7a2a692cc6bb",
    ),
    "wiki-heldout.parquet": (
        f"{WIKI}/train-00021-of-00041.parquet",
        "e9f695672d916793439d8f48893ecde94c61b0eb038a0034c4e1f1f194205979",
    ),
    "wikipedia-misspellings.txt": (
        "https://en.wikipedia.org/w/index.php?title=Wikipedia:Lists_of_common_misspellings/For_machines&action=raw&oldid=1199637275",
        "3b6a9290e5aaad968da7ec769a5174adb45247688ef7ae097fd2dd80237a3050",
    ),
    # the original download is gone. this is the wayback machine's copy of it.
    "github-typo-corpus.jsonl.gz": (
        "http://web.archive.org/web/20260217103607id_/https://github-typo-corpus.s3.amazonaws.com/data/github-typo-corpus.v1.0.0.jsonl.gz",
        "98219d275a49ad28fca832891876c255581b890d893b6d9c974ceb454ba2909d",
    ),
}


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


if __name__ == "__main__":
    SOURCES.mkdir(exist_ok=True)
    for name, (url, expected) in FILES.items():
        path = SOURCES / name
        if not path.exists():
            print(f"fetching {name}")
            urllib.request.urlretrieve(url, path)
        assert sha256(path) == expected, f"{name} is not the pinned file"
    print(f"{len(FILES)} files in sources/")
