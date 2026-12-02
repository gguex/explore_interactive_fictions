"""Download the sections of Lone Wolf books from Project Aon (https://www.projectaon.org),
in the form of data/raw/LW01: one XHTML file per section, data/raw/LW<nn>/sections/sect<n>.htm.

The texts are under the Project Aon License: for personal use, not to be redistributed.
A section already on disk is not fetched again; the download stops at the first section
the site does not have.

    python scripts/tabularium/fetch_books.py 2 3 4 5
"""

import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

FOLDERS = {1: "01fftd", 2: "02fotw", 3: "03tcok", 4: "04tcod", 5: "05sots"}
BASE = "https://www.projectaon.org/en/xhtml/lw"
AGENT = "Mozilla/5.0 (compatible; research-download)"  # nothing personal in the request


def fetch(book: int) -> int:
    dest = Path(f"data/raw/LW{book:02d}/sections")
    dest.mkdir(parents=True, exist_ok=True)
    n = 1
    while True:
        target = dest / f"sect{n}.htm"
        if not (target.exists() and target.stat().st_size > 0):
            request = urllib.request.Request(f"{BASE}/{FOLDERS[book]}/sect{n}.htm", headers={"User-Agent": AGENT})
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    content = response.read()
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    break
                raise
            target.write_bytes(content)
            time.sleep(0.3)
        n += 1
    return n - 1


if __name__ == "__main__":
    for book in map(int, sys.argv[1:]):
        print(f"LW{book:02d}: {fetch(book)} sections", flush=True)
