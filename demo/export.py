# uv run demo/export.py [address]
# the demo as one folder that any static host can serve -> site/
# builds the font first if it is missing or older than what it is made from.
#
# every path in the page is relative, so the folder works at the root of a
# domain or under a path. the one thing that can't be relative is the share
# image, which link previews want as a full url. give the address the page
# will have, ending in a slash, to fill it in.

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
SITE = ROOT / "site"
BUILT = ["SelfSpellcheck-Regular.woff2", "Inter-Regular.woff2", "OFL.txt", "APACHE-2.0.txt", "NOTICE.txt"]


def stale():
    made_from = [ROOT / "data/misspellings.csv", ROOT / "data/NOTICE.txt", *(ROOT / "font").glob("*.py")]
    if not all((BUILD / name).exists() for name in BUILT):
        return True
    return (BUILD / BUILT[0]).stat().st_mtime < max(path.stat().st_mtime for path in made_from)


def export(address=""):
    if stale():
        print("building the font, about ten seconds", flush=True)
        subprocess.run([sys.executable, ROOT / "font/build.py"], check=True)
    shutil.rmtree(SITE, ignore_errors=True)
    SITE.mkdir()
    for name in BUILT:
        shutil.copy(BUILD / name, SITE / name)
    shutil.copy(ROOT / "demo/share.png", SITE / "share.png")
    page = (ROOT / "demo/index.html").read_text()
    (SITE / "index.html").write_text(page.replace('content="share.png"', f'content="{address}share.png"'))


if __name__ == "__main__":
    export(*sys.argv[1:])
    weight = sum(path.stat().st_size for path in SITE.iterdir())
    print(f"site/  {len(list(SITE.iterdir()))} files, {weight:,} bytes")
