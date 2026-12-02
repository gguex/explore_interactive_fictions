"""Lone Wolf paragraphs as a Tabularium corpus, one unit per paragraph, texts as the edge
extraction reads them (with their <choice> tags).

    make_corpus.py            the 350 paragraphs of book 1  -> data/processed/lw01/
    make_corpus.py 1 2 3 4 5  the books given, one corpus   -> data/processed/lw/

The corpus of several books has unit ids such as LW02-141, the book in the column `book`
and its title in `book_title`. It also writes data/processed/lw/choices.csv: one row per
<choice> tag, with the paragraph it leads to as the Project Aon file links it. That target
is not a judgement, so it serves twice: to check the edges a model extracts on every
paragraph of every book, and to fill the first columns of the annotation grids.

The paragraphs come from scripts/1.1_parse_for_edge_extraction.py, run first for each
book (with this repository's own environment):
    uv run python scripts/1.1_parse_for_edge_extraction.py --book LW02

Run from the root of this repository, with Tabularium's environment:
    uv run --project ../tabularium python scripts/tabularium/make_corpus.py 1 2 3 4 5
"""

import csv
import json
import re
import sys
from pathlib import Path

from tabularium.segment import units_from_records, write_corpus

TITLES = {1: "Flight from the Dark", 2: "Fire on the Water", 3: "The Caverns of Kalte",
          4: "The Chasm of Doom", 5: "Shadow on the Sand"}
CHOICE_P = re.compile(r'<p class="choice">(.*?)</p>', re.S)
SECTION_LINK = re.compile(r'href="sect(\d+)\.htm"')
CHOICE_TAG = re.compile(r"<choice>(.*?)</choice>", re.S)


def sections(book: int) -> list[dict]:
    path = Path(f"data/processed/nodes_edges/LW{book:02d}/LW{book:02d}_for_edges_extraction.json")
    return json.loads(path.read_text(encoding="utf-8"))


def linked_targets(book: int, section: str) -> list[str]:
    """The target of each choice of a paragraph, read in the links of its raw file: the
    first link to a section in each <p class="choice">, as the parsing script does."""
    html = Path(f"data/raw/LW{book:02d}/sections/sect{section}.htm").read_text(encoding="utf-8")
    targets = []
    for block in CHOICE_P.findall(html):
        link = SECTION_LINK.search(block)
        if link or "href" in block:  # the parsing script skips a choice without any link
            targets.append(link.group(1) if link else "")
    return targets


def main(books: list[int]) -> None:
    if not books:  # the corpus of book 1 alone, as before
        source, units = units_from_records(sections(1))
        write_corpus(source, units, Path("data/processed/lw01"))
        print(f"{len(units)} paragraphs -> data/processed/lw01/source.txt, units.csv")
        return
    records, choices, problems = [], [], []
    for book in books:
        for s in sections(book):
            unit = f"LW{book:02d}-{s['id']}"
            records.append({"id": unit, "text": s["text"], "book": book, "book_title": TITLES[book], "chapter": s["id"]})
            texts, targets = CHOICE_TAG.findall(s["text"]), linked_targets(book, s["id"])
            if len(texts) != len(targets):
                problems.append(f"{unit}: {len(texts)} <choice> tags, {len(targets)} linked choices")
                targets = (targets + [""] * len(texts))[: len(texts)]
            for position, (text, target) in enumerate(zip(texts, targets), start=1):
                if not target:
                    problems.append(f"{unit}, choice {position}: no link to a section")
                choices.append({"unit_id": unit, "book": book, "position": position, "target_id": target, "edge_text": text})
    out = Path("data/processed/lw")
    source, units = units_from_records(records)
    write_corpus(source, units, out)
    with (out / "choices.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["unit_id", "book", "position", "target_id", "edge_text"])
        w.writeheader()
        w.writerows(choices)
    print(f"{len(units)} paragraphs, {len(choices)} choices -> {out}/source.txt, units.csv, choices.csv")
    for book in books:
        n = sum(r["book"] == book for r in records)
        c = [x for x in choices if x["book"] == book]
        none = n - len({x["unit_id"] for x in c})
        print(f"  LW{book:02d} {TITLES[book]:22s} {n} paragraphs, {len(c)} choices, {none} paragraphs without a choice")
    for line in problems:
        print("  to check:", line)


if __name__ == "__main__":
    main([int(a) for a in sys.argv[1:]])
