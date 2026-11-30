"""Compare the edges of a Tabularium run with the old pipeline's (data/processed/nodes_edges/
LW01/LW01_edges.csv) and with the author's calibration edges, on the paragraphs of the run.

Run from the root of this repository, with Tabularium's environment:
    uv run --project ../tabularium python scripts/tabularium/compare.py lw01-cal-qwen-r1
    uv run --project ../tabularium python scripts/tabularium/compare.py lw01-cal-v1-qwen-r1 --before lw01-cal-qwen-r1

With --before, the transitions between the two runs, against the author's edges: per field,
the edges fixed, broken, still right and still wrong, then the edges that moved.
"""

import sys
from pathlib import Path

import pandas as pd

from tabularium.agreement import agreement, fields_codebook, item_agreement
from tabularium.annotations import item_table
from tabularium.project import Project
from tabularium.tuning import transitions

OLD = Path("data/processed/nodes_edges/LW01/LW01_edges.csv")
GOLD = Path("data/for_edge_extraction/LW01_calibration_edges_gold.csv")
GUIDE_EXAMPLES = {"1", "2", "21", "97", "100", "276", "339"}  # their answers are in the instruction
SEMANTIC = ("semantic_risk", "semantic_morality", "semantic_action")
COLUMNS = ["variable", "n", "exact", "kappa", "word_recall"]

run_id = sys.argv[1]
before_id = sys.argv[sys.argv.index("--before") + 1] if "--before" in sys.argv else None
pr = Project("lw01", root=Path("."))
cb = pr.codebook()
run = pr.run_table(run_id)
units = set(run["unit_id"].astype(str))


def long_table(path):
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    df = df[df["source_id"].isin(units)].rename(columns={"source_id": "unit_id"})
    return item_table(df, cb, "edges")


tables = {
    "tabularium": item_table(run, cb, "edges"),
    "old pipeline": long_table(OLD),
    "author": long_table(GOLD) if GOLD.exists() else None,
}
fields = fields_codebook(cb, "edges")


def compare(name_a, name_b, keep_units=None):
    a, b = tables[name_a], tables[name_b]
    if keep_units is not None:
        a, b = a[a["unit"].isin(keep_units)], b[b["unit"].isin(keep_units)]
    res = item_agreement(a, b, cb, "edges", unit_col="unit_id")
    m = res.metrics.set_index("variable")
    rows = m.loc[[f.name for f in cb.variable("edges").fields if f.name not in SEMANTIC]]
    explicit = set(a.loc[a["transition_type"] == "explicit_choice", "unit_id"]) & set(
        b.loc[b["transition_type"] == "explicit_choice", "unit_id"]
    )
    sem = agreement(a[a["unit_id"].isin(explicit)], b[b["unit_id"].isin(explicit)], fields)
    sem_rows = sem.metrics.set_index("variable").loc[list(SEMANTIC)]
    sem_rows.index = [f"{v} (both explicit)" for v in sem_rows.index]
    table = pd.concat([rows, sem_rows]).reset_index().rename(columns={"index": "variable"})
    print(f"\n=== {name_a} (a) vs {name_b} (b), {len(set(a['unit']) | set(b['unit']))} paragraphs")
    print(res.warnings[0])
    shown = table[[c for c in COLUMNS if c in table.columns]].round(2).astype(object)
    # kappa applies to categories, word_recall to texts: blank where a measure does not apply
    print(shown.where(shown.notna(), "").to_string(index=False))
    return res


compare("old pipeline", "tabularium")
if tables["author"] is not None:
    compare("author", "tabularium")
    compare("author", "old pipeline")
    rest = units - GUIDE_EXAMPLES
    if rest != units:
        print(f"\n--- the same, without the {len(units - rest)} paragraphs whose answers are in the instruction")
        compare("author", "tabularium", rest)
        compare("author", "old pipeline", rest)

if before_id and tables["author"] is not None:
    before = item_table(pr.run_table(before_id), cb, "edges")
    detail, summary = transitions(tables["author"], before, tables["tabularium"], fields)
    print(f"\n=== transitions {before_id} -> {run_id}, against the author")
    print(summary.to_string(index=False))
    moved = detail[detail["transition"].isin(["fixed", "broken"])] if "transition" in detail else detail
    if len(moved):
        print()
        print(moved.to_string(index=False))
