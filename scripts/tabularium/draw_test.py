"""Draw the test sample of the five-book corpus: 20 paragraphs per book, at random, among
the paragraphs that have at least one choice. To run ONCE, after the freeze of the codebook.

Left out of the draw: the paragraphs of the tuning sample, and for book 1 the 50
paragraphs annotated in June (data/for_edge_extraction/LW01_calibration.json), which
served to tune the first instruction. The seed is written with the sample, in
data/lw_test_sample.csv; the file is never drawn again.

Run from the root of this repository, with Tabularium's environment:
    uv run --project ../tabularium python scripts/tabularium/draw_test.py
"""

import csv
import json
import random
from pathlib import Path

from tabularium.project import Project

SEED = 20261202
PER_BOOK = 20
pr = Project("lw", root=Path("."))


def main() -> None:
    out = pr.sample_path("test")
    if out.exists():
        raise SystemExit(f"{out} exists: the test sample is drawn once")
    with (pr.processed / "choices.csv").open(encoding="utf-8") as f:
        with_choice = {r["unit_id"] for r in csv.DictReader(f)}
    excluded = set(pr.sample("tuning"))
    excluded |= {f"LW01-{p['id']}" for p in json.loads(Path("data/for_edge_extraction/LW01_calibration.json").read_text(encoding="utf-8"))}
    rng = random.Random(SEED)
    rows = []
    for book in sorted({str(u["book"]) for u in pr.units()}):
        pool = [u["unit_id"] for u in pr.units() if str(u["book"]) == book and u["unit_id"] in with_choice and u["unit_id"] not in excluded]
        for unit in sorted(rng.sample(pool, PER_BOOK), key=lambda u: int(u.split("-")[1])):
            rows.append({"unit_id": unit, "book": book, "group": "", "kind": "test", "seed": SEED, "chosen": "drawn", "reason": f"random draw among {len(pool)} paragraphs"})
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} paragraphs -> {out} (seed {SEED})")


if __name__ == "__main__":
    main()
