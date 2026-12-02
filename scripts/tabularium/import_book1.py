"""Start the annotations of the project "lw" (five books) with what exists for book 1.

The 20 paragraphs of book 1 kept in the tuning sample were annotated by the author in June
2026 and corrected on 2026-12-01 (data/for_edge_extraction/LW01_calibration_edges_gold.csv).
This script copies their edges to data/annotations/lw_edges.csv, one row per choice, and
writes the decisions of the review of 2026-12-01 as the first lines of the journal of the
loop, data/annotations/lw_journal.csv, in Tabularium's format. The history of June is in
this repository's git history (tabularium docs/experiment_log.md, E42).

Run once, from the root of this repository, with Tabularium's environment:
    uv run --project ../tabularium python scripts/tabularium/import_book1.py
"""

import csv
from pathlib import Path

import pandas as pd

from tabularium.annotations import item_table, write_item_table
from tabularium.project import Project
from tabularium.tuning import JOURNAL_COLUMNS, append_journal

GOLD = Path("data/for_edge_extraction/LW01_calibration_edges_gold.csv")
OLD_JOURNAL = Path("data/annotations/lw01_review_journal.csv")
EDGES, JOURNAL = Path("data/annotations/lw_edges.csv"), Path("data/annotations/lw_journal.csv")
FROZEN = "929d5bab8d4c666b"  # lw01 version 3, under which the annotations were last reviewed
pr = Project("lw", root=Path("."))


def main() -> None:
    if EDGES.exists() or JOURNAL.exists():
        raise SystemExit(f"{EDGES} or {JOURNAL} exists already: nothing is rewritten")
    cb = pr.codebook()
    kept = {u.removeprefix("LW01-") for u in pr.sample("tuning") if u.startswith("LW01-")}
    gold = pd.read_csv(GOLD, dtype=str, keep_default_na=False)
    gold["source_id"] = gold["source_id"].str.strip()
    gold["target_id"] = gold["target_id"].str.strip()
    gold = gold[gold["source_id"].isin(kept)].copy()
    gold["unit_id"] = "LW01-" + gold["source_id"]
    gold["annotator"], gold["split"] = "G. Guex", "tuning"
    items = item_table(gold.drop(columns=["source_id"]), cb, "edges")
    items["codebook_version"] = FROZEN
    write_item_table(items, EDGES)
    print(f"{items['unit'].nunique()} paragraphs of book 1, {len(items)} edges -> {EDGES}")

    rows = []
    with OLD_JOURNAL.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if not r["item"] or r["gesture"] not in ("rule", "annotation", "accepted") or not r["run"].startswith("lw01-gen"):
                continue
            source, target = r["item"].split("->")
            tried = r["gesture"] == "rule"
            rows.append({
                "date": r["date"], "codebook_version": FROZEN, "run": r["run"],
                "unit_id": f"LW01-{source}|{target}|0", "variable": r["field"],
                "before": r["author"], "model": r["model"],
                "gesture": "accepted" if tried else r["gesture"], "after": r["new_value"] or None,
                "reason": r["note"] + (" [a rule was tried in lw01 v4 and v5 and withdrawn: E43, E44]" if tried else ""),
            })
    append_journal(JOURNAL, pd.DataFrame(rows, columns=list(JOURNAL_COLUMNS)))
    print(f"{len(rows)} decisions of the review of 2026-12-01 -> {JOURNAL}")


if __name__ == "__main__":
    main()
