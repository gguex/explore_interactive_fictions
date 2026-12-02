"""The edges of each book, in the format the pipeline of this repository reads
(data/processed/nodes_edges/LW0n/LW0n_edges.csv), from a collected run of the project "lw".

One row per choice, in the order of the book: source_id, target_id, edge_text,
transition_type, realisation_value, semantic_risk, semantic_morality, semantic_action,
warnings. The values are the model's, as it gave them.

Checks, before anything is written: every paragraph of the run is valid; every edge has
the text of a choice of the corpus. An edge whose target is not the one the Project Aon
file links is left out and reported, never corrected (LW03-61: a choice without a link).

An existing LW0n_edges.csv is not replaced unless --replace is given: the new file is
then written beside it, as LW0n_edges_tabularium.csv.

Run from the root of this repository, with Tabularium's environment:
    uv run --project ../tabularium python scripts/tabularium/export_edges.py
    uv run --project ../tabularium python scripts/tabularium/export_edges.py --books 2 3 --replace
    uv run --project ../tabularium python scripts/tabularium/export_edges.py --annotations
"""

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
from tabularium.annotations import item_table
from tabularium.project import Project

FIELDS = ["source_id", "target_id", "edge_text", "transition_type", "realisation_value",
          "semantic_risk", "semantic_morality", "semantic_action", "warnings"]
EDGES = Path("data/annotations/lw_edges.csv")  # the author's annotations, one row per choice
pr = Project("lw", root=Path("."))


def clean(value: object) -> str:
    return "" if value is None or (isinstance(value, float) and pd.isna(value)) else str(value)


def squeeze(text: object) -> str:
    return " ".join(clean(text).split())


def linked() -> dict[str, list[tuple[str, str]]]:
    """Paragraph -> (target, text) of each of its choices, as the corpus has them."""
    out = defaultdict(list)
    with (pr.processed / "choices.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out[r["unit_id"]].append((r["target_id"], squeeze(r["edge_text"])))
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--run", default="lw-full-v5-qwen-r1")
    p.add_argument("--books", nargs="*", type=int, default=[1, 2, 3, 4, 5])
    p.add_argument("--annotations", action="store_true",
                   help="the author's annotations for the paragraphs he annotated, the model elsewhere")
    p.add_argument("--replace", action="store_true", help="replace an existing LW0n_edges.csv")
    args = p.parse_args()

    cb = pr.codebook()
    table = pr.run_table(args.run)
    invalid = table[~table["ok"].astype(bool)]
    if len(invalid):
        raise SystemExit(f"{args.run}: {len(invalid)} paragraphs without a valid answer: {list(invalid['unit_id'])[:10]}")
    items = item_table(table, cb, "edges")
    author = None
    if args.annotations:
        author = item_table(pd.read_csv(EDGES, dtype=str, keep_default_na=False), cb, "edges")
        items = pd.concat([items[~items["unit"].isin(set(author["unit"]))], author], ignore_index=True)
    corpus = linked()
    book_of = {u["unit_id"]: int(u["book"]) for u in pr.units()}
    order = {u["unit_id"]: i for i, u in enumerate(pr.units())}
    by_unit = {unit: g for unit, g in items.groupby("unit", sort=False)}

    for book in args.books:
        rows, left_out, problems, sources = [], [], [], Counter()
        for unit in sorted((u for u in order if book_of[u] == book), key=order.get):
            g, choices = by_unit.get(unit), corpus.get(unit, [])
            if g is None:
                if choices:
                    problems.append(f"{unit}: {len(choices)} choices in the corpus, no edge")
                continue
            if len(g) != len(choices):
                problems.append(f"{unit}: {len(choices)} choices in the corpus, {len(g)} edges")
            texts = {text for _, text in choices}
            targets = {target for target, _ in choices}
            for _, e in g.iterrows():
                if squeeze(e["edge_text"]) not in texts:
                    problems.append(f"{unit} -> {e['target_id']}: the text of the edge is not a choice of the corpus")
                elif clean(e["target_id"]) not in targets:
                    left_out.append(f"{unit} -> {e['target_id']} ({squeeze(e['edge_text'])[:70]})")
                else:
                    rows.append({"source_id": unit.split("-")[1], **{f: clean(e[f]) for f in FIELDS[1:]}})
                    sources[clean(e["annotator"])] += 1
        if problems:
            raise SystemExit(f"LW{book:02d}: nothing written, {len(problems)} problem(s):\n  " + "\n  ".join(problems[:20]))
        folder = Path(f"data/processed/nodes_edges/LW{book:02d}")
        out = folder / f"LW{book:02d}_edges.csv"
        if out.exists() and not args.replace:
            out = folder / f"LW{book:02d}_edges_tabularium.csv"
        with out.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(rows)
        types = Counter(r["transition_type"] for r in rows)
        print(f"LW{book:02d}: {len(rows)} edges -> {out}; types: {dict(types.most_common())}; values from: {dict(sources)}")
        for line in left_out:
            print(f"   left out, its target is not a link of the corpus: {line}")


if __name__ == "__main__":
    main()
