"""Where does the gap between Tabularium and the old pipeline come from? (tabularium
docs/experiment_log.md, E38.) A 2 x 2 design on the 50 calibration paragraphs:

                                        with the empty think block    without it (old script)
    Tabularium's instruction (v2)       lw01-cal-v2-qwen-r1           lw01-diag-v2-plain
    the old instruction, word for word  lw01-diag-old-think           lw01-diag-old-plain

The two "old instruction" runs are written by hand in the file format of a Tabularium run
(no codebook can produce that instruction): the system message is
cluster_scripts/system_prompt_final.txt, the user message is the paragraph as JSON, the
answer schema is cluster_scripts/schemas.py, as in cluster_scripts/extract.py.

Run from the root of this repository, with Tabularium's environment:
    uv run --project ../tabularium python scripts/tabularium/diagnostic.py prepare
    uv run --project ../tabularium python scripts/tabularium/diagnostic.py read
"""

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

from tabularium.annotations import item_table
from tabularium.cluster import Site, write_server_folder
from tabularium.project import Project

CALIBRATION = Path("data/for_edge_extraction/LW01_calibration.json")
OLD_PROMPT = Path("cluster_scripts/system_prompt_final.txt")
OLD_EDGES = Path("data/processed/nodes_edges/LW01/LW01_edges.csv")
GOLD = Path("data/for_edge_extraction/LW01_calibration_edges_gold.csv")
MODEL = "Qwen/Qwen3.6-27B"
HAND_MADE = {"lw01-diag-old-think": False, "lw01-diag-old-plain": True}  # run id -> plain_start
V2_PLAIN = "lw01-diag-v2-plain"
SEMANTIC = ("semantic_risk", "semantic_morality", "semantic_action")
pr = Project("lw01", root=Path("."))


def write(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def prepare() -> None:
    sys.path.insert(0, "cluster_scripts")
    from schemas import ExtractionResult  # the answer schema of the old pipeline

    paragraphs = json.loads(CALIBRATION.read_text(encoding="utf-8"))
    # The old user message: the paragraph as JSON, exactly as extract.py wrote it.
    blob = "".join(
        json.dumps({"unit_id": str(p["id"]), "text": json.dumps(p, ensure_ascii=False)}, ensure_ascii=False) + "\n"
        for p in paragraphs
    ).encode("utf-8")
    sha = hashlib.sha256(blob).hexdigest()
    units_file = pr.runs_dir / f"units-{sha[:16]}.jsonl"
    units_file.write_bytes(blob)
    for run_id, plain in HAND_MADE.items():
        run_dir = pr.run_dir(run_id)
        run_dir.mkdir(parents=True, exist_ok=True)
        write(run_dir / "instruction.json", {
            "run_id": run_id,
            "messages": [{"role": "system", "content": OLD_PROMPT.read_text(encoding="utf-8")}],
            "unit_frame": {"template": "{{ text }}", "text": {}, "project": {"unit": "paragraph"}},
        })
        write(run_dir / "answer_schema.json", {
            "run_id": run_id, "name": "ExtractionResult", "schema": ExtractionResult.model_json_schema(),
        })
        write(run_dir / "model_settings.json", {
            "run_id": run_id, "model": MODEL, "base_url": None, "temperature": 0.0, "seed": 0,
            "max_tokens": 1500, "structured": "json_schema", "plain_start": plain,
        })
        write(run_dir / "selection.json", {
            "run_id": run_id, "units_file": units_file.name, "units_sha256": sha,
            "unit_ids": [str(p["id"]) for p in paragraphs],
        })
        print(f"{run_id}: written by hand, plain_start={plain}")
    if not (pr.run_dir(V2_PLAIN) / "manifest.json").exists():
        sys.exit(f"prepare {V2_PLAIN} first: scripts/tabularium/prepare.py {V2_PLAIN} --units calibration --plain-start")
    site = Site.from_preset("curnagl", time="00:30:00")
    runs = [pr.run_dir("lw01-diag-old-think"), pr.run_dir(V2_PLAIN), pr.run_dir("lw01-diag-old-plain")]
    dest = write_server_folder(runs, Path("exports/to-curnagl-lw01-diag"), site, job="lw01-diag")
    print(f"folder to copy -> {dest}")


def hand_made_items(run_id: str, cb) -> pd.DataFrame:
    """The edges of a hand-made run, read from its raw answers."""
    rows = []
    for line in (pr.run_dir(run_id) / "responses.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if "error" in r:
            print(f"  {run_id}, paragraph {r['unit_id']}: {r['error']}")
            continue
        for edge in json.loads(r["content"])["edges"]:
            rows.append({"unit_id": r["unit_id"], **{k: ("" if v is None else v) for k, v in edge.items() if k != "source_id"}})
    return item_table(pd.DataFrame(rows, dtype=str), cb, "edges")


def read() -> None:
    cb = pr.codebook()
    calibration = {str(p["id"]) for p in json.loads(CALIBRATION.read_text(encoding="utf-8"))}

    def long(path):
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
        return item_table(df[df["source_id"].isin(calibration)].rename(columns={"source_id": "unit_id"}), cb, "edges")

    gold, old = long(GOLD).set_index("unit_id"), long(OLD_EDGES).set_index("unit_id")
    tables = {"old pipeline (June, vLLM 0.28)": old}
    labels = {
        "lw01-cal-qwen-r1": "tabularium v0, think block",
        "lw01-cal-v1-qwen-r1": "tabularium v1, think block",
        "lw01-cal-v2-qwen-r1": "tabularium v2, think block",
        V2_PLAIN: "tabularium v2, plain start",
        "lw01-diag-old-think": "old instruction, think block",
        "lw01-diag-old-plain": "old instruction, plain start",
    }
    for run_id, label in labels.items():
        run_dir = pr.run_dir(run_id)
        if run_id in HAND_MADE:
            if (run_dir / "responses.jsonl").exists():
                tables[label] = hand_made_items(run_id, cb).set_index("unit_id")
        elif (run_dir / "raw").exists():
            tables[label] = item_table(pr.run_table(run_id), cb, "edges").set_index("unit_id")
    explicit = gold.index[gold["transition_type"] == "explicit_choice"]
    rows = []
    for label, t in tables.items():
        common = gold.index.intersection(t.index)
        same = lambda col, idx, ref=gold: int(sum(str(t[col].get(i)) == str(ref.loc[i, col]) for i in idx))  # noqa: E731
        cells = {c.removeprefix("semantic_"): same(c, explicit) for c in SEMANTIC}
        rows.append({
            "run": label, "edges": f"{len(common)}/{len(gold)}",
            "type": same("transition_type", gold.index), **cells, "total /177": sum(cells.values()),
            "= old pipeline /177": sum(same(c, explicit, old) for c in SEMANTIC),
        })
    print(f"Cells equal to the author's, on the {len(explicit)} explicit choices of the calibration "
          f"(type: on the {len(gold)} edges); last column: cells equal to the old pipeline's.")
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    {"prepare": prepare, "read": read}[sys.argv[1]]()
