"""The tuning passages of the five-book corpus: 20 paragraphs per book, chosen for the
variety of their situations, written to data/lw_tuning_sample.csv with the reason of each.

Book 1: 20 of the 50 paragraphs annotated by the author in June (and corrected on
2026-12-01), named below with their reason.

Books 2 to 5: every paragraph with at least one choice is put in a class by the form of
its choices (a single choice, random outcomes, a combat, a Kai discipline, an object or
gold, two plain choices, three or more). A quota per class gives variety rather than
proportion: a book has many paragraphs with a single choice, which teach little. Inside a
class the paragraphs are drawn with a seed; then they are read, and a paragraph that does
not suit is replaced by hand, with the reason (BY_HAND). The test sample, drawn later, is
a plain random draw: it is the one that represents the books.

Run from the root of this repository, with Tabularium's environment:
    uv run --project ../tabularium python scripts/tabularium/select_passages.py            # draw and write
    uv run --project ../tabularium python scripts/tabularium/select_passages.py --profile  # the classes, per book
"""

import csv
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from tabularium.project import Project

SEED = 20261201
OUT = Path("data/lw_tuning_sample.csv")
pr = Project("lw", root=Path("."))

BOOK1 = {  # paragraph of book 1 -> why it is kept
    "1": "example of the instruction: a discipline and two paths, all neutral",
    "2": "example of the instruction: two random outcomes",
    "21": "example of the instruction: three random outcomes",
    "97": "example of the instruction: defending someone or fleeing (noble, selfish)",
    "100": "example of the instruction: three choices on the scale of risk",
    "276": "example of the instruction: a single choice",
    "339": "example of the instruction: a combat that can be evaded",
    "23": "disagreement: the only choice without a condition (the pin), risk",
    "71": "disagreement: greed without a victim (the sarcophagus), morality",
    "124": "disagreement: going on or leaving, the danger is not in the paragraph, risk",
    "129": "disagreement on the action; annotation corrected on 2026-12-01 (morality)",
    "131": "disagreement: four choices, others in danger, risk",
    "299": "annotation corrected on 2026-12-01 (action); a hazardous way or a safer one",
    "334": "annotation corrected on 2026-12-01 (risk): the only choice without a condition",
    "12": "agreement: two conditions on gold",
    "68": "agreement: a mere choice of direction, all neutral",
    "153": "agreement: three choices, two of them reckless",
    "194": "agreement: others in danger, fighting or running (noble, selfish)",
    "220": "agreement: a combat with a dangerous way out",
    "260": "agreement: a single choice after a combat, forced",
}

QUOTAS = {  # class -> paragraphs per book, books 2 to 5
    "single choice": 2,
    "random": 2,
    "object or gold": 3,
    "discipline": 3,
    "combat": 3,
    "two choices": 4,
    "three or more choices": 3,
}

BY_HAND: dict[str, tuple[str, str]] = {}  # drawn paragraph -> (paragraph taken instead, reason)


def kind(choice: str) -> str:
    """The form of one choice, read in its words."""
    t = " ".join(choice.lower().split())
    if re.search(r"random number|if the number|number you have|if it is \d|if you (have )?(pick|chose)|total (score )?(is|was)|\b\d ?[–-] ?\d\b", t):
        return "random"
    if "kai discipline" in t or re.search(r"discipline of", t):
        return "discipline"
    if "evade" in t:
        return "evade"
    if re.search(r"if you (win|kill|lose|are still|reduce|defeat|survive)|rounds? of combat|if the (fight|combat)", t):
        return "combat"
    if re.search(r"if you (have|possess|do not|don’t|cannot|can not|are|wear|carry|own)\b|if (your|you have (no|not))", t):
        return "condition"
    if re.fullmatch(r"(now )?turn to \d+\.?", t):
        return "bare"
    return "plain"


def paragraph_class(kinds: list[str], text: str) -> str:
    n, k = len(kinds), Counter(kinds)
    if n == 1:
        return "single choice"
    if k["random"] == n or (k["random"] and k["random"] + k["bare"] == n):
        return "random"
    if k["combat"] or k["evade"] or "COMBAT SKILL" in text:
        return "combat"
    if k["discipline"]:
        return "discipline"
    if k["condition"] or k["random"]:
        return "object or gold" if k["condition"] else "random"
    return "two choices" if n == 2 else "three or more choices"


def classes() -> dict[str, dict]:
    """Every paragraph with at least one choice: its book, its class, the forms of its choices."""
    texts = pr.texts()
    choices = defaultdict(list)
    with (pr.processed / "choices.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            choices[row["unit_id"]].append(row["edge_text"])
    out = {}
    for u in pr.units():
        if u["unit_id"] in choices:
            kinds = [kind(c) for c in choices[u["unit_id"]]]
            out[u["unit_id"]] = {"book": str(u["book"]), "class": paragraph_class(kinds, texts[u["unit_id"]]), "kinds": kinds}
    return out


def draw(by_unit: dict[str, dict]) -> list[dict]:
    rows = [{"unit_id": f"LW01-{n}", "book": "1", "group": by_unit[f"LW01-{n}"]["class"], "chosen": "named", "reason": why}
            for n, why in BOOK1.items()]
    rng = random.Random(SEED)
    for book in sorted({v["book"] for v in by_unit.values()} - {"1"}):
        for name, quota in QUOTAS.items():
            pool = sorted((u for u, v in by_unit.items() if v["book"] == book and v["class"] == name), key=lambda u: int(u.split("-")[1]))
            for unit in rng.sample(pool, min(quota, len(pool))):
                taken, how, why = unit, "drawn", f"class: {name}"
                if unit in BY_HAND:
                    taken, reason = BY_HAND[unit]
                    how, why = "by hand", f"instead of {unit}: {reason}"
                rows.append({"unit_id": taken, "book": book, "group": by_unit[taken]["class"], "chosen": how, "reason": why})
    order = {u["unit_id"]: i for i, u in enumerate(pr.units())}
    return sorted(rows, key=lambda r: order[r["unit_id"]])


def main() -> None:
    by_unit = classes()
    if "--profile" in sys.argv:
        books = sorted({v["book"] for v in by_unit.values()})
        print(f"{'class':24s}" + "".join(f"  LW0{b}" for b in books))
        for name in [*QUOTAS, "other"]:
            print(f"{name:24s}" + "".join(f"{sum(v['book'] == b and v['class'] == name for v in by_unit.values()):6d}" for b in books))
        return
    rows = draw(by_unit)
    assert len({r["unit_id"] for r in rows}) == len(rows), "a paragraph was taken twice"
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["unit_id", "book", "group", "kind", "seed", "chosen", "reason"])
        w.writeheader()
        for r in rows:
            w.writerow({**r, "kind": "tuning", "seed": SEED})
    print(f"{len(rows)} paragraphs -> {OUT}")
    for book, n in sorted(Counter(r["book"] for r in rows).items()):
        print(f"  LW0{book}: {n} paragraphs;", dict(Counter(r["group"] for r in rows if r["book"] == book)))


if __name__ == "__main__":
    main()
