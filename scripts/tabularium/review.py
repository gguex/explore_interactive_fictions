"""The disagreements between a run and the author's calibration annotations, for one field,
several, or all of them: printed, and written as a workbook to review (tabularium
docs/tuning.md, § 4).

The decisions taken on these disagreements are kept in
data/annotations/lw01_review_journal.csv: one line per disagreement looked at, with the
gesture chosen (rule, example, annotation, accepted), and the annotator's conventions.

For each disagreement: the paragraph, the text of the choice, the author's value and the
model's. `author_first` adds, for information, the value of the author's first version of
the annotations (2026-06-15, before the calibration of the instruction; tabularium
docs/experiment_log.md, E42) when it differs from the current one.

Run from the root of this repository, with Tabularium's environment:
    uv run --project ../tabularium python scripts/tabularium/review.py
    uv run --project ../tabularium python scripts/tabularium/review.py --fields semantic_risk
    uv run --project ../tabularium python scripts/tabularium/review.py --fields all --run lw01-gen-c2-pt-eg
"""

import argparse
import io
import json
import re
import subprocess
import textwrap
from pathlib import Path

import pandas as pd

from tabularium.agreement import item_disagreements
from tabularium.annotations import item_table
from tabularium.project import Project
from tabularium.tuning import write_review_workbook

CALIBRATION = Path("data/for_edge_extraction/LW01_calibration.json")
GOLD = Path("data/for_edge_extraction/LW01_calibration_edges_gold.csv")
FIRST_GOLD = "fdf8cc1:data/for_edge_extraction/LW01_calibration_edges_gold_2.csv"
BASE_RUN = "lw01-gen-c2-pt-eg"  # codebook version 3 on the calibration (E41)
DEFAULT_FIELDS = ["transition_type", "semantic_risk", "semantic_morality", "semantic_action"]
pr = Project("lw01", root=Path("."))


def long_table(text: str, cb, calibration: set[str]) -> pd.DataFrame:
    """A table with one row per edge, as an item table."""
    df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    df["source_id"] = df["source_id"].str.strip()
    df["target_id"] = df["target_id"].str.strip()
    df = df[df["source_id"].isin(calibration)].rename(columns={"source_id": "unit_id"})
    return item_table(df, cb, "edges")


def run_items(run_id: str, cb) -> pd.DataFrame:
    """The edges of a run: a collected Tabularium run, or the raw answers of a run written
    by hand (variants.py, generated.py)."""
    run_dir = pr.run_dir(run_id)
    if (run_dir / "raw").exists():
        return item_table(pr.run_table(run_id), cb, "edges")
    rows = []
    for line in (run_dir / "responses.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        for edge in json.loads(r["content"])["edges"]:
            rows.append({"unit_id": r["unit_id"], **{k: ("" if v is None else v) for k, v in edge.items() if k != "source_id"}})
    return item_table(pd.DataFrame(rows, dtype=str), cb, "edges")


def first_version(cb, calibration: set[str]) -> pd.DataFrame | None:
    try:
        text = subprocess.run(["git", "show", FIRST_GOLD], capture_output=True, text=True, check=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    return long_table(text.replace("reckess", "reckless"), cb, calibration).set_index("unit_id")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--run", default=BASE_RUN)
    p.add_argument("--fields", default=",".join(DEFAULT_FIELDS), help="comma-separated fields of an edge, or 'all'")
    p.add_argument("--out", type=Path, help="workbook to write (default: exports/lw01_review_<run>.xlsx)")
    args = p.parse_args()
    cb = pr.codebook()
    fields = None if args.fields == "all" else [f.strip() for f in args.fields.split(",")]
    paragraphs = {str(x["id"]): re.sub(r"\s+", " ", x["text"]) for x in json.loads(CALIBRATION.read_text(encoding="utf-8"))}
    author = long_table(GOLD.read_text(encoding="utf-8"), cb, set(paragraphs))
    model = run_items(args.run, cb)
    d = item_disagreements(author, model, cb, "edges", fields=fields, show=["edge_text"], texts=paragraphs)
    first = first_version(cb, set(paragraphs))
    if first is not None and len(d):
        def earlier(row):
            if row["variable"] not in first.columns or row["unit_id"] not in first.index:
                return None
            value = first.loc[row["unit_id"], row["variable"]]
            return None if value == row["value_a"] or (pd.isna(value) and pd.isna(row["value_a"])) else value
        d.insert(list(d.columns).index("value_b") + 1, "author_first", d.apply(earlier, axis=1))

    print(f"{args.run} against the author's annotations, codebook {cb.version}: {len(d)} disagreements "
          f"on {d['unit_id'].nunique() if len(d) else 0} edges; by field: {d['variable'].value_counts().to_dict() if len(d) else {}}")
    others = author.groupby("unit")
    for unit, rows in d.groupby("unit", sort=False):
        print(f"\n§{unit} — " + "\n     ".join(textwrap.wrap(paragraphs[unit].split("<choice>")[0].strip(), 150)))
        for _, e in others.get_group(unit).iterrows():
            mark = "*" if e["unit_id"] in set(rows["unit_id"]) else " "
            values = "" if e["transition_type"] != "explicit_choice" else (
                f"  [{e['semantic_risk']}, {e['semantic_morality']}, {e['semantic_action']}]")
            print(f"   {mark} {e['edge_text']}  ({e['transition_type']}){values}")
        for _, r in rows.iterrows():
            was = "" if "author_first" not in r or pd.isna(r["author_first"]) else f" (first version: {r['author_first']})"
            print(f"       -> {r['variable']} of {r['unit_id'].split('|')[1]}: author {r['value_a']}{was} | model {r['value_b']}")
    out = args.out or Path("exports") / f"lw01_review_{args.run}.xlsx"
    sheet = d.rename(columns={"text": "excerpt", "value_a": "author", "value_b": "model"})
    write_review_workbook(sheet, out)
    print(f"\nworkbook to review -> {out}")


if __name__ == "__main__":
    main()
