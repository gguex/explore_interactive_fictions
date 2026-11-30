"""Which element of the form of Tabularium's generated instruction costs agreement?
(tabularium docs/experiment_log.md, E39: the old instruction gives 173 right cells out of
177 on the calibration, the generated one 166 to 167, through the same chain.)

Five elements differ between the two instructions. Each takes its June form or its
Tabularium form (three forms for the preamble), and every combination is annotated on the
50 calibration paragraphs: 3 x 2 x 2 x 2 x 2 = 48 instructions, one job.

    preamble   j  June: role, task (two sentences)
               t  Tabularium: role, generic sentence, "Project context", "Unit of analysis"
               w  role, world, task (written on 2026-11-30)
    general    0  no general rules
               1  Tabularium's five general rules
    fields     j  June: three grouped sections
               t  Tabularium: one block per field
    examples   s  inside the system message, as text
               c  as seven conversation turns
    unit       j  the paragraph as JSON
               f  Tabularium's frame: <text>...</text>, then a closing sentence

The Tabularium forms are cut out of the instruction generated from version 1 of the
codebook, whose rules are those of June: only the form differs. The answer schema is the
codebook's in every run (no source_id), so the June examples lose their source_id lines.
The runs are written by hand in the file format of a Tabularium run, as in diagnostic.py.

Two combinations are controls: pt-g1-ft-ec-uf is the instruction of lw01-cal-v1-qwen-r1
(same final prompts, checked here); pj-g0-fj-es-uj is the June instruction but for the
schema, to compare with lw01-diag-old-think.

Run from the root of this repository, with Tabularium's environment:
    uv run --project ../tabularium python scripts/tabularium/variants.py prepare
    uv run --project ../tabularium python scripts/tabularium/variants.py read
"""

import hashlib
import itertools
import json
import re
import sys
from pathlib import Path

import pandas as pd

from tabularium.annotations import item_table
from tabularium.cluster import Site, write_server_folder
from tabularium.codebook import build_model, load_codebook
from tabularium.executor import fingerprint, message_builder, sha256_file
from tabularium.project import Project
from tabularium.prompt import render_instruction

CALIBRATION = Path("data/for_edge_extraction/LW01_calibration.json")
OLD_PROMPT = Path("cluster_scripts/system_prompt_final.txt")
GOLD = Path("data/for_edge_extraction/LW01_calibration_edges_gold.csv")
CODEBOOK = Path("codebooks/versions/lw01-v1.toml")
V1_RUN, OLD_RUN = "lw01-cal-v1-qwen-r1", "lw01-diag-old-think"  # the two reference runs
MODEL = "Qwen/Qwen3.6-27B"
EXPORT = Path("exports/to-curnagl-lw01-var")
RESULTS = Path("exports/lw01-variants.csv")
SEMANTIC = ("semantic_risk", "semantic_morality", "semantic_action")
WORLD_PREAMBLE = (
    "You are an expert data analyst specializing in interactive fiction and gamebook network "
    'topology. You are analyzing paragraphs from the "Lone Wolf" gamebooks: a highly lethal '
    "dark fantasy environment, full of hidden traps and dark magic. Your task is to extract "
    "all outgoing transitions (edges) from each paragraph to other paragraphs, and to "
    "categorize them."
)
FACTORS = {
    "preamble": {"j": "June", "t": "Tabularium", "w": "role, world, task"},
    "general": {"0": "none", "1": "five general rules"},
    "fields": {"j": "June, grouped", "t": "Tabularium, per field"},
    "examples": {"s": "in the system message", "c": "conversation turns"},
    "unit": {"j": "paragraph as JSON", "f": "Tabularium's frame"},
}
LETTER = {"preamble": "p", "general": "g", "fields": "f", "examples": "e", "unit": "u"}
pr = Project("lw01", root=Path("."))


def run_id(levels: dict[str, str]) -> str:
    return "lw01-var-" + "-".join(LETTER[f] + levels[f] for f in FACTORS)


def combinations() -> list[dict[str, str]]:
    return [dict(zip(FACTORS, c)) for c in itertools.product(*FACTORS.values())]


def write(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def paragraphs() -> list[dict]:
    return json.loads(CALIBRATION.read_text(encoding="utf-8"))


# --- the pieces ------------------------------------------------------------------------


def pieces() -> dict:
    """The forms of each element, cut out of the two instructions."""
    old = OLD_PROMPT.read_text(encoding="utf-8")
    june_preamble, rest = old.split("[CRITICAL RULES FOR EXTRACTION]", 1)
    june_fields, june_examples = rest.split("[EXAMPLES (Few-Shot)]", 1)
    june_examples, n = re.subn(r'^[ \t]*"source_id": "[^"\n]*",[ \t]*\n', "", june_examples, flags=re.M)
    assert n == 17 and "source_id" not in june_examples, n  # one line per example edge

    cb = load_codebook(CODEBOOK)
    generated = render_instruction(cb)
    system = generated["messages"][0]["content"]
    tab_preamble, rest = system.split("General rules:", 1)
    general, tab_fields = rest.split("Questions:", 1)
    turns = generated["messages"][1:]  # user, assistant, user, assistant...
    assert len(turns) == 14 and [t["role"] for t in turns[:2]] == ["user", "assistant"]
    # The same turns with the paragraph as JSON, as the old pipeline wrote a paragraph.
    json_turns = []
    for ex, user, assistant in zip(cb.examples, turns[0::2], turns[1::2]):
        paragraph = json.dumps({"id": ex.unit_id, "text": ex.text}, ensure_ascii=False)
        json_turns += [{**user, "content": paragraph}, assistant]
    model = build_model(cb)
    return {
        "preamble": {"j": june_preamble, "t": tab_preamble, "w": WORLD_PREAMBLE},
        "general": "General rules:" + general,
        "fields": {"j": "[CRITICAL RULES FOR EXTRACTION]" + june_fields, "t": "Questions:" + tab_fields},
        "examples_text": "[EXAMPLES (Few-Shot)]" + june_examples,
        "turns": {"j": json_turns, "f": turns},
        "frame": {
            "j": {"template": "{{ text }}", "text": {}, "project": {"unit": "paragraph"}},
            "f": generated["unit_frame"],
        },
        "schema": {"name": model.__name__, "schema": model.model_json_schema()},
        "generated_system": system,
        "old_system": old,
    }


def instruction(levels: dict[str, str], parts: dict) -> dict:
    """The messages and the unit frame of one combination."""
    blocks = [parts["preamble"][levels["preamble"]]]
    if levels["general"] == "1":
        blocks.append(parts["general"])
    blocks.append(parts["fields"][levels["fields"]])
    if levels["examples"] == "s":
        blocks.append(parts["examples_text"])
    system = "\n\n".join(b.strip() for b in blocks) + "\n"
    turns = parts["turns"][levels["unit"]] if levels["examples"] == "c" else []
    return {
        "messages": [{"role": "system", "content": system}, *turns],
        "unit_frame": parts["frame"][levels["unit"]],
    }


# --- the two data files ------------------------------------------------------------------


def data_files() -> dict[str, dict]:
    """For each form of the unit message, the data file its runs read and the units in it.
    'j': one line per calibration paragraph, whose text is the paragraph as JSON (the file
    of diagnostic.py). 'f': the corpus file the Tabularium runs were prepared with."""
    blob = "".join(
        json.dumps({"unit_id": str(p["id"]), "text": json.dumps(p, ensure_ascii=False)}, ensure_ascii=False) + "\n"
        for p in paragraphs()
    ).encode("utf-8")
    sha = hashlib.sha256(blob).hexdigest()
    json_file = pr.runs_dir / f"units-{sha[:16]}.jsonl"
    json_file.write_bytes(blob)
    v1 = json.loads((pr.run_dir(V1_RUN) / "selection.json").read_text(encoding="utf-8"))
    corpus_file = pr.runs_dir / v1["units_file"]
    assert sha256_file(corpus_file) == v1["units_sha256"], "the corpus data file changed"
    files = {"j": {"path": json_file, "sha": sha}, "f": {"path": corpus_file, "sha": v1["units_sha256"]}}
    for f in files.values():
        lines = (json.loads(line) for line in f["path"].read_text(encoding="utf-8").splitlines())
        f["units"] = {u["unit_id"]: u for u in lines}
    return files


def sent_fingerprints(name: str) -> dict[str, str]:
    """The fingerprints of the final prompts an earlier run sent, by unit."""
    lines = (pr.run_dir(name) / "responses.jsonl").read_text(encoding="utf-8").splitlines()
    return {r["unit_id"]: r["prompt_sha256"] for r in map(json.loads, lines)}


# --- prepare -----------------------------------------------------------------------------


def prepare() -> None:
    parts, files = pieces(), data_files()
    ids = [str(p["id"]) for p in paragraphs()]

    def prompts(inst: dict, unit_form: str) -> dict[str, str]:
        build = message_builder(inst)
        return {i: fingerprint(build(files[unit_form]["units"][i])) for i in ids}

    # Control 1: the all-Tabularium combination is the instruction of the version 1 run.
    all_tab = {"preamble": "t", "general": "1", "fields": "t", "examples": "c", "unit": "f"}
    assert instruction(all_tab, parts)["messages"][0]["content"] == parts["generated_system"]
    assert prompts(instruction(all_tab, parts), "f") == sent_fingerprints(V1_RUN)
    print(f"{run_id(all_tab)}: same 50 final prompts as {V1_RUN}")
    # Control 2: the paragraph as JSON is written as in the old pipeline.
    old = {"messages": [{"role": "system", "content": parts["old_system"]}], "unit_frame": parts["frame"]["j"]}
    assert prompts(old, "j") == sent_fingerprints(OLD_RUN)
    print(f"paragraph as JSON: same 50 final prompts as {OLD_RUN} with the June system message")

    run_dirs, seen, sizes = [], set(), []
    for levels in combinations():
        name, inst = run_id(levels), instruction(levels, parts)
        seen.add(prompts(inst, levels["unit"])[ids[0]])
        sizes.append(sum(len(m["content"]) for m in inst["messages"]))
        run_dir = pr.run_dir(name)
        run_dirs.append(run_dir)
        if (run_dir / "responses.jsonl").exists():
            print(f"{name}: answers already there, files kept as they are")
            continue
        run_dir.mkdir(parents=True, exist_ok=True)
        data = files[levels["unit"]]
        write(run_dir / "instruction.json", {"run_id": name, **inst})
        write(run_dir / "answer_schema.json", {"run_id": name, **parts["schema"]})
        write(run_dir / "model_settings.json", {
            "run_id": name, "model": MODEL, "base_url": None, "temperature": 0.0, "seed": 0,
            "max_tokens": 2048, "structured": "json_schema", "plain_start": False,
        })
        write(run_dir / "selection.json", {
            "run_id": name, "units_file": data["path"].name, "units_sha256": data["sha"], "unit_ids": ids,
        })
    assert len(seen) == len(run_dirs) == 48, (len(seen), len(run_dirs))
    print(f"{len(run_dirs)} runs written, all with different final prompts; "
          f"instructions of {min(sizes)} to {max(sizes)} characters")
    site = Site.from_preset("curnagl", time="01:00:00")
    dest = write_server_folder(run_dirs, EXPORT, site, job="lw01-var")
    print(f"folder to copy -> {dest} (instructions in {dest}/README.md)")


# --- read --------------------------------------------------------------------------------


def edges_of(run_dir: Path, cb) -> tuple[pd.DataFrame | None, int]:
    """The edges of a run, read from its raw answers, and the number of unusable answers."""
    path = run_dir / "responses.jsonl"
    if not path.exists():
        return None, 0
    rows, bad = [], 0
    for line in path.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        try:
            edges = json.loads(r["content"])["edges"]
        except (KeyError, ValueError):
            bad += 1
            continue
        for edge in edges:
            rows.append({"unit_id": r["unit_id"], **{k: ("" if v is None else v) for k, v in edge.items() if k != "source_id"}})
    return item_table(pd.DataFrame(rows, dtype=str), cb, "edges").set_index("unit_id"), bad


def read(runs_dir: Path | None = None) -> None:
    cb = load_codebook(CODEBOOK)
    runs_dir = runs_dir or pr.runs_dir
    calibration = {str(p["id"]) for p in paragraphs()}
    gold = pd.read_csv(GOLD, dtype=str, keep_default_na=False)
    gold = gold[gold["source_id"].isin(calibration)].rename(columns={"source_id": "unit_id"})
    gold = item_table(gold, cb, "edges").set_index("unit_id")
    explicit = gold.index[gold["transition_type"] == "explicit_choice"]

    def score(t: pd.DataFrame) -> dict:
        same = lambda col, idx: int(sum(str(t[col].get(i)) == str(gold.loc[i, col]) for i in idx))  # noqa: E731
        cells = {c.removeprefix("semantic_"): same(c, explicit) for c in SEMANTIC}
        return {"edges": len(gold.index.intersection(t.index)), "type": same("transition_type", gold.index),
                **cells, "total": sum(cells.values())}

    print(f"Cells equal to the author's on the {len(explicit)} explicit choices of the calibration "
          f"(total out of {3 * len(explicit)}); edges and type out of {len(gold)}.\n")
    print("Reference runs:")
    for name in (OLD_RUN, V1_RUN, "lw01-cal-v2-qwen-r1"):
        t, _ = edges_of(pr.run_dir(name), cb)
        if t is not None:
            print(f"  {name:24s} {score(t)}")

    rows, missing = [], []
    for levels in combinations():
        t, bad = edges_of(runs_dir / run_id(levels), cb)
        if t is None:
            missing.append(run_id(levels))
            continue
        rows.append({**levels, **score(t), "unusable": bad})
    if missing:
        print(f"\n{len(missing)} runs without answers: {missing[:4]}{'...' if len(missing) > 4 else ''}")
    if not rows:
        return
    table = pd.DataFrame(rows)
    measures = ["type", "risk", "morality", "action", "total"]
    print(f"\nMean number of right cells by form of each element ({len(table)} runs):")
    for factor, forms in FACTORS.items():
        means = table.groupby(factor)[measures].mean().round(1)
        means.insert(0, "runs", table.groupby(factor).size())
        means.index = [f"{factor} = {k} ({forms[k]})" for k in means.index]
        print(means.to_string(), "\n")
    print("Mean total for each pair of elements:")
    for a, b in itertools.combinations(FACTORS, 2):
        print(table.pivot_table(index=a, columns=b, values="total", aggfunc="mean").round(1).to_string(), "\n")
    print("The runs, best total first:")
    print(table.sort_values("total", ascending=False).to_string(index=False))
    RESULTS.parent.mkdir(exist_ok=True)
    table.to_csv(RESULTS, index=False)
    print(f"\ntable -> {RESULTS}")


if __name__ == "__main__":
    if sys.argv[1] == "prepare":
        prepare()
    else:
        read(Path(sys.argv[2]) if len(sys.argv) > 2 else None)
