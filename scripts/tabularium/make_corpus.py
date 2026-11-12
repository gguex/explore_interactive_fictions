"""The 350 paragraphs of Lone Wolf 1 as a Tabularium corpus: data/processed/lw01/source.txt
and units.csv, one unit per paragraph, texts as the edge extraction reads them (with their
<choice> tags).

Run from the root of this repository, with Tabularium's environment:
    uv run --project ../tabularium python scripts/tabularium/make_corpus.py
"""

import json
from pathlib import Path

from tabularium.segment import units_from_records, write_corpus

SECTIONS = Path("data/processed/nodes_edges/LW01/LW01_for_edges_extraction.json")
OUT = Path("data/processed/lw01")

records = json.loads(SECTIONS.read_text(encoding="utf-8"))
source, units = units_from_records(records)
write_corpus(source, units, OUT)
print(f"{len(units)} paragraphs -> {OUT}/source.txt, {OUT}/units.csv")
