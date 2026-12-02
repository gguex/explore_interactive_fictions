"""The adjustment loop of the project "lw": a run against the author's annotations of the
tuning sample (tabularium docs/procedure.md, step 6).

    loop.py agree <run>     the agreement by field and by book; the paragraphs shown to the
                            model as examples are left out
    loop.py review <run>    the disagreements, printed and written as a workbook to review:
                            exports/lw_review_<run>.xlsx. For each line the author chooses
                            a gesture in the column `category` (rule, example, annotation,
                            accepted), gives the reason in `comment`, and `new_value` when
                            the annotation takes another value than the model's
    loop.py apply <run>     reads the reviewed workbook: the gestures `annotation` revise
                            data/annotations/lw_edges.csv, and every decision is added to
                            the journal data/annotations/lw_journal.csv
    loop.py journal         what the journal holds: gestures by field, and how many
                            revisions took the model's value

The type is measured on every edge; the three semantic fields on the choices the author
annotated as explicit. Options: --fields a,b (review), --split (default tuning; the
workbook of another sample is exports/lw_review_<run>_<split>.xlsx).

Run from the root of this repository, with Tabularium's environment:
    uv run --project ../tabularium python scripts/tabularium/loop.py agree lw-tune-v0-qwen-r1
"""

import argparse
import csv
import datetime
import json
import re
import textwrap
from pathlib import Path

import pandas as pd

from tabularium.agreement import item_disagreements
from tabularium.annotations import item_table, write_item_table
from tabularium.project import Project
from tabularium.tables import codebook_of_run
from tabularium.tuning import (GESTURES, append_journal, apply_decisions, journal_summary, read_journal,
                               read_review_workbook, review_decisions, write_review_workbook)

EDGES, JOURNAL = Path("data/annotations/lw_edges.csv"), Path("data/annotations/lw_journal.csv")
SEMANTIC = ["semantic_risk", "semantic_morality", "semantic_action"]
FIELDS = ["transition_type", *SEMANTIC]
CHOICE = re.compile(r"\s*<choice>(.*?)</choice>", re.S)
pr = Project("lw", root=Path("."))


def review_path(run: str, split: str) -> Path:
    """The workbook of a review: one per run and per sample (the tuning sample has no suffix)."""
    return Path("exports") / f"lw_review_{run}{'' if split == 'tuning' else '_' + split}.xlsx"


def run_version(run: str, runs_dir: Path | None = None) -> str:
    """The codebook version a run was made with (the current codebook for a run not prepared here)."""
    manifest = (runs_dir or pr.runs_dir) / run / "manifest.json"
    return json.loads(manifest.read_text(encoding="utf-8"))["codebook_version"] if manifest.exists() else pr.codebook().version


def annotations(cb) -> pd.DataFrame:
    """Every annotation of the author, as an item table."""
    return item_table(pd.read_csv(EDGES, dtype=str, keep_default_na=False), cb, "edges")


def run_items(run: str, cb, units: set[str], runs_dir: Path | None = None) -> pd.DataFrame:
    """The edges a run gave for the given paragraphs (a collected run, or raw answers)."""
    run_dir = (runs_dir or pr.runs_dir) / run
    if (run_dir / "raw").exists():
        table = pr.run_table(run)
        return item_table(table[table["unit_id"].isin(units)], cb, "edges")
    rows = []
    for line in (run_dir / "responses.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r["unit_id"] in units:
            rows += [{"unit_id": r["unit_id"], **{k: ("" if v is None else v) for k, v in e.items()}} for e in json.loads(r["content"])["edges"]]
    return item_table(pd.DataFrame(rows, dtype=str), cb, "edges")


def shown(run: str, runs_dir: Path | None = None) -> set[str]:
    """The paragraphs the model saw as examples in a run: those of the codebook version
    the run was made with (the current codebook for a run that was not prepared here)."""
    run_dir = (runs_dir or pr.runs_dir) / run
    if (run_dir / "manifest.json").exists():
        version = codebook_of_run(json.loads((run_dir / "manifest.json").read_text(encoding="utf-8")), run_dir)
    else:
        version = pr.codebook()
    return {ex.unit_id for ex in version.examples if ex.unit_id}


def pair(run: str, cb, split: str, runs_dir: Path | None = None, exclude: set[str] = frozenset()) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The author's edges of a split and the run's on the same paragraphs. The paragraphs
    shown to the model as examples in that run are left out, and those of `exclude` too
    (to compare two runs whose examples differ on the same paragraphs)."""
    author = annotations(cb)
    out = shown(run, runs_dir) | set(exclude)
    author = author[(author["split"] == split) & ~author["unit"].isin(out)]
    model = run_items(run, cb, set(author["unit"]), runs_dir)
    missing = sorted(set(author["unit"]) - set(model["unit"]))
    if missing:
        print(f"note: {len(missing)} annotated paragraphs are not in the run: {missing[:6]}{'...' if len(missing) > 6 else ''}")
        author = author[~author["unit"].isin(missing)]
    return author.reset_index(drop=True), model.reset_index(drop=True)


def agree(run: str, split: str, runs_dir: Path | None = None, exclude: set[str] = frozenset()) -> None:
    cb = pr.codebook()
    author, model = pair(run, cb, split, runs_dir, exclude)
    a, m = author.set_index("unit_id"), model.set_index("unit_id")
    common = [i for i in a.index if i in m.index]
    books = {u["unit_id"]: f"LW0{u['book']}" for u in pr.units()}
    print(f"{run} against the author, codebook {run_version(run, runs_dir)}, split {split}: {author['unit'].nunique()} paragraphs "
          f"(examples left out), {len(a)} edges annotated, {len(m)} extracted, {len(common)} in common")
    rows = []
    for book in [*sorted({books[u] for u in author["unit"]}), "all"]:
        ids = [i for i in common if book == "all" or books[a.loc[i, "unit"]] == book]
        explicit = [i for i in ids if a.loc[i, "transition_type"] == "explicit_choice"]
        row = {"book": book, "edges": len(ids), "type": sum(a.loc[i, "transition_type"] == m.loc[i, "transition_type"] for i in ids),
               "explicit": len(explicit)}
        for f in SEMANTIC:
            row[f.removeprefix("semantic_")] = sum(str(a.loc[i, f]) == str(m.loc[i, f]) for i in explicit)
        row["semantic cells"] = f"{sum(row[f.removeprefix('semantic_')] for f in SEMANTIC)}/{3 * len(explicit)}"
        rows.append(row)
    print(pd.DataFrame(rows).to_string(index=False))


def review(run: str, split: str, fields: list[str], runs_dir: Path | None = None) -> None:
    cb = pr.codebook()
    author, model = pair(run, cb, split, runs_dir)
    texts = {u: re.sub(r"\s+", " ", t) for u, t in pr.texts().items()}
    d = item_disagreements(author, model, cb, "edges", fields=fields, show=["edge_text"], texts=texts)
    print(f"{run} against the author, codebook {run_version(run, runs_dir)}, split {split}: {len(d)} disagreements on {d['unit_id'].nunique() if len(d) else 0} edges; "
          f"by field: {d['variable'].value_counts().to_dict() if len(d) else {}}")
    by_unit = author.groupby("unit")
    for unit, rows in d.groupby("unit", sort=False):
        print(f"\n§{unit} — " + "\n     ".join(textwrap.wrap(CHOICE.sub("", texts[unit]).strip(), 150)))
        if unit in by_unit.groups:
            for _, e in by_unit.get_group(unit).iterrows():
                mark = "*" if e["unit_id"] in set(rows["unit_id"]) else " "
                values = "" if e["transition_type"] != "explicit_choice" else f"  [{e['semantic_risk']}, {e['semantic_morality']}, {e['semantic_action']}]"
                print(f"   {mark} {e['edge_text']}  ({e['transition_type']}){values}")
        for _, r in rows.iterrows():
            print(f"       -> {r['variable']} of {r['unit_id'].split('|')[1]}: author {r['value_a']} | model {r['value_b']}")
    out = review_path(run, split)
    sheet = d.rename(columns={"text": "excerpt", "value_a": "author", "value_b": "model"})
    write_review_workbook(sheet, out, categories=GESTURES)
    print(f"\nworkbook to review -> {out} (column category: {', '.join(GESTURES)})")


def apply(run: str, split: str = "tuning", runs_dir: Path | None = None) -> None:
    cb = pr.codebook()
    reviewed = read_review_workbook(review_path(run, split), categories=GESTURES)
    decisions = review_decisions(reviewed, date=datetime.date.today().isoformat(), codebook_version=run_version(run, runs_dir), run=run,
                                 reference="author", model="model")
    if decisions.empty:
        raise SystemExit("no line of the workbook has a gesture yet")
    if JOURNAL.exists():  # a workbook is reviewed in several passes: what is in the journal is not applied again
        known = read_journal(JOURNAL)
        done = set(zip(known["run"], known["unit_id"], known["variable"]))
        fresh = [(run, u, v) not in done for u, v in zip(decisions["unit_id"], decisions["variable"])]
        if not all(fresh):
            print(f"{len(fresh) - sum(fresh)} decisions of this run are already in the journal: left as they are")
        decisions = decisions[fresh].reset_index(drop=True)
        if decisions.empty:
            raise SystemExit("nothing new to apply")
    table = annotations(cb)
    revised = apply_decisions(table, decisions)
    write_item_table(revised, EDGES)
    append_journal(JOURNAL, decisions)
    counts = decisions["gesture"].value_counts().to_dict()
    left = int(reviewed["category"].isna().sum())
    print(f"{len(decisions)} decisions -> {JOURNAL}: {counts}; {counts.get('annotation', 0)} annotation(s) revised in {EDGES}; "
          f"{left} line(s) of the workbook without a gesture")


def journal() -> None:
    j = read_journal(JOURNAL)
    print(f"{len(j)} decisions, from {j['date'].min()} to {j['date'].max()}, {j['run'].nunique()} run(s)")
    print(journal_summary(j).to_string(index=False))
    revised = j[j["gesture"] == "annotation"]
    follow = int(sum(a == m for a, m in zip(revised["after"], revised["model"])))
    print(f"annotations revised: {len(revised)}, of which {follow} took the model's value")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("command", choices=["agree", "review", "apply", "journal"])
    p.add_argument("run", nargs="?")
    p.add_argument("--split", default="tuning")
    p.add_argument("--fields", default=",".join(FIELDS), help="comma-separated fields, or 'all'")
    p.add_argument("--runs-dir", type=Path, help="where the run folder is, if not runs/")
    p.add_argument("--common", help="agree: another run; the paragraphs it showed as examples are left out too")
    p.add_argument("--without", default="", help="agree: paragraphs to leave out, comma-separated (an example built on a paragraph, for instance)")
    args = p.parse_args()
    if args.command == "journal":
        return journal()
    if not args.run:
        p.error("a run id is needed")
    if args.command == "agree":
        out = set(shown(args.common, args.runs_dir)) if args.common else set()
        agree(args.run, args.split, args.runs_dir, out | {u for u in args.without.split(",") if u})
    elif args.command == "review":
        review(args.run, args.split, None if args.fields == "all" else args.fields.split(","), args.runs_dir)
    else:
        apply(args.run, args.split, args.runs_dir)


if __name__ == "__main__":
    main()
