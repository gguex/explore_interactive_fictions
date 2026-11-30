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
from tabularium.project import Project
from tabularium.run import select_units

CALIBRATION = Path("data/for_edge_extraction/LW01_calibration.json")
# The folders on Curnagl and the notification address are personal settings: they are read
# from ~/.config/tabularium/sites.toml, never written here (tabularium docs/bundle.md, § 9).

p = argparse.ArgumentParser()
p.add_argument("run_id")
p.add_argument("--units", required=True, help="'calibration' or comma-separated paragraph ids")
p.add_argument("--model", default="Qwen/Qwen3.6-27B")
p.add_argument("--ollama", action="store_true", help="local trial with the ollama preset")
p.add_argument("--curnagl", type=Path, help="write the folder to copy to Curnagl here")
p.add_argument("--job", help="name of the job script (default: the run id)")
p.add_argument("--no-texts", action="store_true", help="the data file is already on the cluster")
p.add_argument("--plain-start", action="store_true", help="no empty reasoning block before the answer")
args = p.parse_args()

pr = Project("lw01", root=Path("."))
if args.units == "calibration":
    ids = [str(s["id"]) for s in json.loads(CALIBRATION.read_text(encoding="utf-8"))]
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
    manifest = prepare_run(units, pr.source(), pr.codebook(), cfg, pr.run_dir(args.run_id), pr.run_paths())
    print(f"{args.run_id}: {len(ids)} paragraphs, codebook {manifest['codebook_version']}, model {cfg.model}")
if args.curnagl:
    site = Site.from_preset("curnagl", time="00:30:00")
    dest = write_server_folder(
        [pr.run_dir(args.run_id)], args.curnagl, site, job=args.job or args.run_id, with_units=not args.no_texts
    )
    print(f"folder to copy -> {dest} (instructions in {dest}/README.md)")
