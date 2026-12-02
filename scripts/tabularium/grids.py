"""The annotation material of a sample of the five-book corpus: a blank grid with one row
per choice, and the paragraphs gathered in one file to read.

For a sample (tuning, test), it writes in exports/:
    lw_<kind>_grid.xlsx     the grid to fill: the paragraph, the target and the text of each
                            choice are given; the type, the value of realisation, the three
                            semantic fields and the warning are to fill (drop-down lists)
    lw_<kind>_reading.md    the same paragraphs, one after the other, their choices in a list

Paragraphs already annotated (book 1, in data/annotations/lw_edges.csv) are left out of
the grid unless --all is given. The grid is read back with read.py... (see docs).

Run from the root of this repository, with Tabularium's environment:
    uv run --project ../tabularium python scripts/tabularium/grids.py tuning
    uv run --project ../tabularium python scripts/tabularium/grids.py test --book 3
"""

import argparse
import csv
import re
from pathlib import Path

import pandas as pd

from tabularium.annotations import write_item_workbook, write_reading_file
from tabularium.project import Project

pr = Project("lw", root=Path("."))
EDGES = Path("data/annotations/lw_edges.csv")  # the author's annotations, one row per choice
CHOICE = re.compile(r"\s*<choice>(.*?)</choice>", re.S)


def for_reading(text: str) -> str:
    """A paragraph with its choices as a list, for the eye."""
    body = CHOICE.sub("", text).strip()
    choices = [" ".join(c.split()) for c in CHOICE.findall(text)]
    return body + "\n\n" + "\n".join(f"- {c}" for c in choices)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("kind", help="the sample: tuning, test...")
    p.add_argument("--book", help="only this book (1 to 5)")
    p.add_argument("--all", action="store_true", help="also the paragraphs already annotated")
    args = p.parse_args()
    cb = pr.codebook()
    sample = pr.sample(args.kind)
    units = {u["unit_id"]: u for u in pr.units()}
    done = set(pd.read_csv(EDGES, dtype=str)["unit_id"]) if EDGES.exists() and not args.all else set()
    wanted = [u for u in sample if u not in done and (not args.book or str(units[u]["book"]) == args.book)]
    texts = pr.texts()
    with (pr.processed / "choices.csv").open(encoding="utf-8") as f:
        choices = [r for r in csv.DictReader(f) if r["unit_id"] in set(wanted)]
    order = {u: i for i, u in enumerate(wanted)}
    choices.sort(key=lambda r: (order[r["unit_id"]], int(r["position"])))
    items = [{"unit_id": r["unit_id"], "target_id": r["target_id"], "edge_text": " ".join(r["edge_text"].split())} for r in choices]
    suffix = f"_book{args.book}" if args.book else ""
    grid = write_item_workbook(Path("exports") / f"lw_{args.kind}{suffix}_grid.xlsx", cb, "edges", items,
                               texts={u: for_reading(texts[u]) for u in wanted})
    reading = write_reading_file([units[u] for u in wanted], texts, Path("exports") / f"lw_{args.kind}{suffix}_reading.md",
                                 title=f"Lone Wolf, sample '{args.kind}': {len(wanted)} paragraphs to annotate", render=for_reading)
    print(f"{len(wanted)} paragraphs, {len(items)} choices ({len(done & set(sample))} paragraphs of the sample already annotated)")
    print(f"grid    -> {grid}\nreading -> {reading}")


if __name__ == "__main__":
    main()
