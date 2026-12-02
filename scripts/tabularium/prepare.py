"""Prepare a Tabularium run of codebooks/lw01.toml through files, and optionally the folder
to copy to Curnagl.

Run from the root of this repository, with Tabularium's environment:
    uv run --project ../tabularium python scripts/tabularium/prepare.py lw01-cal-qwen-r1 \
        --units calibration --model Qwen/Qwen3.6-27B --curnagl exports/to-curnagl-lw01-cal
    uv run --project ../tabularium python scripts/tabularium/prepare.py lw01-trial-gemma \
        --units 5,83,294 --ollama
"""

import argparse
import json
from pathlib import Path

from tabularium.backend import BackendConfig
from tabularium.bundle import prepare_run
from tabularium.cluster import Site, write_server_folder
from tabularium.codebook import load_codebook
from tabularium.project import Project
from tabularium.run import RunPaths, select_units

CALIBRATION = Path("data/for_edge_extraction/LW01_calibration.json")
TEST = Path("data/for_edge_extraction/LW01_test_sample.csv")
# The folders on Curnagl and the notification address are personal settings: they are read
# from ~/.config/tabularium/sites.toml, never written here (tabularium docs/bundle.md, § 9).

p = argparse.ArgumentParser()
p.add_argument("run_id")
p.add_argument("--project", default="lw01", help="'lw01' (book 1 alone) or 'lw' (books 1 to 5)")
p.add_argument("--units", required=True,
               help="lw01: 'calibration', 'test', 'all' or comma-separated ids; lw: a sample ('tuning', 'test'), several ('tuning+test'), 'all', 'book3' or ids")
p.add_argument("--codebook", type=Path, help="a version file of the codebook (default: the codebook of the project)")
p.add_argument("--also", nargs="*", default=[], help="other prepared runs to put in the same folder and job")
p.add_argument("--model", default="Qwen/Qwen3.6-27B")
p.add_argument("--ollama", action="store_true", help="local trial with the ollama preset")
p.add_argument("--curnagl", type=Path, help="write the folder to copy to Curnagl here")
p.add_argument("--job", help="name of the job script (default: the run id)")
p.add_argument("--time", default="00:30:00", help="time limit of the job, hh:mm:ss (default: 30 minutes)")
p.add_argument("--no-texts", action="store_true", help="the data file is already on the cluster")
p.add_argument("--plain-start", action="store_true", help="no empty reasoning block before the answer")
args = p.parse_args()

pr = Project(args.project, root=Path("."))
if args.project == "lw" and all(pr.sample_path(kind).exists() for kind in args.units.split("+")):  # samples of the five-book corpus
    ids = list(dict.fromkeys(u for kind in args.units.split("+") for u in pr.sample(kind)))
elif args.project == "lw" and args.units.startswith("book"):  # a whole book
    ids = [u["unit_id"] for u in pr.units() if str(u["book"]) == args.units.removeprefix("book")]
elif args.units == "calibration":
    ids = [str(s["id"]) for s in json.loads(CALIBRATION.read_text(encoding="utf-8"))]
elif args.units == "test":  # the sample drawn on 2026-11-12 (tabularium docs/experiment_log.md, E34)
    ids = [line.split(",")[0] for line in TEST.read_text(encoding="utf-8").splitlines()[1:] if line.strip()]
elif args.units == "all":
    ids = [u["unit_id"] for u in pr.units()]
else:
    ids = [i.strip() for i in args.units.split(",")]
units = select_units(pr.units(), ids)
cfg = (
    BackendConfig.from_preset("ollama")
    if args.ollama
    else BackendConfig(model=args.model, base_url=None, temperature=0.0, seed=0, plain_start=args.plain_start)
)
if (pr.run_dir(args.run_id) / "manifest.json").exists():  # prepared already: only the folder
    print(f"{args.run_id}: already prepared, kept as it is")
else:
    codebook = load_codebook(args.codebook) if args.codebook else pr.codebook()
    paths = RunPaths(codebook=args.codebook, units=pr.units_path) if args.codebook else pr.run_paths()
    manifest = prepare_run(units, pr.source(), codebook, cfg, pr.run_dir(args.run_id), paths)
    print(f"{args.run_id}: {len(ids)} paragraphs, codebook {manifest['codebook_version']}, model {cfg.model}")
if args.curnagl:
    site = Site.from_preset("curnagl", time=args.time)
    runs = [pr.run_dir(args.run_id), *(pr.run_dir(r) for r in args.also)]
    dest = write_server_folder(runs, args.curnagl, site, job=args.job or args.run_id, with_units=not args.no_texts)
    print(f"folder to copy -> {dest} (instructions in {dest}/README.md)")
