"""Read an annotation grid filled by the author and add its edges to the annotations of
the project "lw" (data/annotations/lw_edges.csv, one row per choice).

Checks before anything is written:
- every row is valid for the codebook (Tabularium: types, allowed values);
- the paragraphs, the targets and the texts of the choices are those of the corpus;
- an explicit choice has its three semantic values, any other type has none;
- a paragraph already annotated is refused: an annotation is changed through the review
  of the loop, which keeps the trace, never by reading a grid again.

Run from the root of this repository, with Tabularium's environment:
    uv run --project ../tabularium python scripts/tabularium/read_grid.py exports/lw_tuning_grid.xlsx --split tuning
    uv run --project ../tabularium python scripts/tabularium/read_grid.py exports/lw_tuning_grid.xlsx --split tuning --check
"""

import argparse
import csv
from pathlib import Path

import pandas as pd

from tabularium.annotations import item_table, read_item_workbook, write_item_table
from tabularium.project import Project

EDGES = Path("data/annotations/lw_edges.csv")
SEMANTIC = ("semantic_risk", "semantic_morality", "semantic_action")
pr = Project("lw", root=Path("."))


def problems_of(items: pd.DataFrame) -> list[str]:
    with (pr.processed / "choices.csv").open(encoding="utf-8") as f:
        corpus = {}
        for r in csv.DictReader(f):
            corpus.setdefault(r["unit_id"], []).append((r["target_id"], " ".join(r["edge_text"].split())))
    out = []
    for unit, g in items.groupby("unit", sort=False):
        mine = [(t, " ".join(str(x).split())) for t, x in zip(g["target_id"], g["edge_text"])]
        if mine != corpus.get(unit):
            out.append(f"{unit}: the choices are not those of the corpus (their number, their targets or their texts)")
    for _, e in items.iterrows():
        where = f"{e['unit']} -> {e['target_id']}"
        filled = [f for f in SEMANTIC if e[f] is not None]
        if e["transition_type"] == "explicit_choice" and len(filled) < 3:
            out.append(f"{where}: an explicit choice needs its three semantic values (missing: {sorted(set(SEMANTIC) - set(filled))})")
        if e["transition_type"] != "explicit_choice" and filled:
            out.append(f"{where}: {e['transition_type']}, so no semantic value (found: {filled})")
        if e["transition_type"] in ("stochastic", "conditional") and e["realisation_value"] is None:
            out.append(f"{where}: {e['transition_type']} without a realisation value")
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("grid", type=Path)
    p.add_argument("--split", required=True, help="tuning or test")
    p.add_argument("--annotator", default="G. Guex")
    p.add_argument("--check", action="store_true", help="only check the grid, write nothing")
    args = p.parse_args()
    cb = pr.codebook()
    try:
        items = read_item_workbook(args.grid, cb, "edges", annotator=args.annotator, split=args.split)
    except ValueError as e:  # a cell left blank or outside the allowed values
        lines = str(e).splitlines()
        print(f"{len(lines) - 1} cell(s) to fill or to correct, nothing written:")
        for line in lines[1:40]:
            print("  -", line)
        if len(lines) > 41:
            print(f"  ... and {len(lines) - 41} more")
        raise SystemExit(1) from None
    problems = problems_of(items)
    existing = item_table(pd.read_csv(EDGES, dtype=str, keep_default_na=False), cb, "edges") if EDGES.exists() else None
    if existing is not None:
        again = sorted(set(items["unit"]) & set(existing["unit"]))
        if again:
            problems.append(f"already annotated, not read again: {again[:8]}{'...' if len(again) > 8 else ''}")
    print(f"{args.grid}: {items['unit'].nunique()} paragraphs, {len(items)} choices; types: {items['transition_type'].value_counts().to_dict()}")
    if problems:
        print(f"{len(problems)} problem(s), nothing written:")
        for line in problems:
            print("  -", line)
        raise SystemExit(1)
    if args.check:
        print("the grid is complete and valid; nothing written (--check)")
        return
    if existing is not None:
        items = pd.concat([existing, items], ignore_index=True)
    write_item_table(items, EDGES)
    print(f"added -> {EDGES} ({items['unit'].nunique()} paragraphs, {len(items)} choices in all)")


if __name__ == "__main__":
    main()
