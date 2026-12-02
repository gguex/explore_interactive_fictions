"""History of the author's calibration annotations in git (tabularium docs/experiment_log.md,
E42): which cells changed during the June calibration, and how each change relates to the
model outputs of the time. Reads the versions of the file with `git show`.

Run from the root of this repository:
    uv run --project ../tabularium python scripts/tabularium/reference_history.py
"""
import io, subprocess, sys
import pandas as pd
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 70); pd.set_option("display.max_rows", 200)
FIELDS = ["transition_type", "realisation_value", "semantic_risk", "semantic_morality", "semantic_action", "warnings"]

def show(commit, path):
    try:
        text = subprocess.run(["git", "show", f"{commit}:{path}"], capture_output=True, text=True, check=True).stdout
    except subprocess.CalledProcessError:
        return None
    df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    df["edge"] = df["source_id"] + "->" + df["target_id"]
    df["edge"] = df["edge"] + df.groupby("edge").cumcount().map(lambda n: "" if n == 0 else f"#{n}")
    return df.set_index("edge")

GOLD = "data/for_edge_extraction/LW01_calibration_edges_gold_2.csv"
versions = [("G0 15 juin 17:25", "fdf8cc1"), ("G1 15 juin 17:44", "8111e78"), ("G2 16 juin 13:08", "05cbfd9"),
            ("G3 16 juin 15:23", "4720fe6"), ("G4 16 juin 15:53", "4157bbc"), ("G5 16 juin 23:56", "b22863e")]
gold = {name: show(c, GOLD) for name, c in versions}
models = {n: show("b22863e", f"results/curnagl_results/csv/LW01_calibration_edges_{n}.csv") for n in ("2", "3", "4", "5", "6", "final")}
seen_at = {"G1 15 juin 17:44": ["2"], "G2 16 juin 13:08": ["3", "4"], "G3 16 juin 15:23": ["5"], "G4 16 juin 15:53": ["5"], "G5 16 juin 23:56": ["6", "final"]}
current = pd.read_csv("data/for_edge_extraction/LW01_calibration_edges_gold.csv", dtype=str, keep_default_na=False)
print("version finale de git = fichier actuel :", gold["G5 16 juin 23:56"].reset_index(drop=True)[current.columns].equals(current))
print("arêtes par version :", {k: len(v) for k, v in gold.items()})

rows = []
names = [n for n, _ in versions]
for a, b in zip(names, names[1:]):
    A, B = gold[a], gold[b]
    if list(A.index) != list(B.index):  # an edge was renamed: rows are compared by position
        moved = [(x, y) for x, y in zip(A.index, B.index) if x != y]
        print(f"{b}: arêtes renommées (même ligne) : {moved}")
        A = A.set_axis(B.index)
    for e in A.index:
        for f in FIELDS:
            if A.loc[e, f] != B.loc[e, f]:
                m = {n: (models[n].loc[e, f] if e in models[n].index else "?") for n in seen_at[b]}
                rows.append({"étape": b[:2], "arête": e, "champ": f.replace("semantic_", ""), "avant": A.loc[e, f][:40], "après": B.loc[e, f][:40],
                             "modèle vu": " / ".join(f"{n}:{v[:25]}" for n, v in m.items()),
                             "vers le modèle": any(v == B.loc[e, f] for v in m.values()),
                             "away": any(v == A.loc[e, f] for v in m.values()) and not any(v == B.loc[e, f] for v in m.values())})
d = pd.DataFrame(rows)
print(f"\n{len(d)} cellules modifiées en cinq étapes, sur {d['arête'].nunique()} arêtes ; par champ : {d['champ'].value_counts().to_dict()}")
print(d.to_string(index=False))
sem = d[d["champ"].isin(["risk", "morality", "action"])]
print(f"\nchamps sémantiques : {len(sem)} modifications ; la nouvelle valeur est celle d'une sortie du modèle vue à cette étape : {int(sem['vers le modèle'].sum())} ; "
      f"l'ancienne était celle du modèle et la nouvelle s'en éloigne : {int(sem["away"].sum())}")
# net change first -> last
first, last = gold[names[0]], gold[names[-1]]
first = first.set_axis(last.index)
net = [(e, f.replace("semantic_", ""), first.loc[e, f], last.loc[e, f]) for e in first.index for f in ("semantic_risk", "semantic_morality", "semantic_action", "transition_type") if first.loc[e, f] != last.loc[e, f]]
print(f"\nentre la première et la dernière version : {len(net)} cellules différentes (type et champs sémantiques)")
for f in ("risk", "morality", "action", "transition_type"):
    sub = [(a, b) for e, g, a, b in net if g == f]
    print(f"  {f}: {len(sub)} ;", pd.Series([f"{a or 'vide'} -> {b or 'vide'}" for a, b in sub]).value_counts().to_dict())
# accuracy of the first prompt runs against first and last gold, explicit choices of the final gold
explicit = last.index[last["transition_type"] == "explicit_choice"]
print(f"\ncellules sémantiques égales, sur les {len(explicit)} choix explicites de la version finale ({3*len(explicit)} cellules) :")
for n, m in models.items():
    def same(g): return sum(int(m.loc[e, f] == g.loc[e, f]) for e in explicit if e in m.index for f in ("semantic_risk", "semantic_morality", "semantic_action"))
    print(f"  sortie {n:5s} : contre la première version des annotations {same(first)} ; contre la dernière {same(last)}")


# --- every output of June against every version of the annotations ---------------------
SEM = ["semantic_risk", "semantic_morality", "semantic_action"]
def read(text):
    df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    df["source_id"] = df["source_id"].str.strip(); df["target_id"] = df["target_id"].str.strip()
    df["edge"] = df["source_id"] + "->" + df["target_id"]
    df["edge"] = df["edge"] + df.groupby("edge").cumcount().map(lambda n: "" if n == 0 else f"#{n}")
    return df.set_index("edge").replace({"semantic_risk": {"reckess": "reckless"}})  # a typo of the first version
def show(c, p): return read(subprocess.run(["git", "show", f"{c}:{p}"], capture_output=True, text=True, check=True).stdout)
G = "data/for_edge_extraction/LW01_calibration_edges_gold_2.csv"
golds = {k: show(c, G) for k, c in (("G0", "fdf8cc1"), ("G1", "8111e78"), ("G2", "05cbfd9"), ("G3", "4720fe6"), ("G4", "4157bbc"), ("G5", "b22863e"))}
models = {n: show("b22863e", f"results/curnagl_results/csv/LW01_calibration_edges_{n}.csv") for n in ("2", "3", "4", "5", "6", "final")}
first, last = golds["G0"], golds["G5"]
ex = list(last.index[last.transition_type == "explicit_choice"])
print("sorties du modèle (colonnes) contre versions des annotations (lignes), cellules égales sur 177 :")
print(pd.DataFrame({n: {g: sum(int(m.loc[e, f] == golds[g].loc[e, f]) for e in ex for f in SEM) for g in golds} for n, m in models.items()}).to_string())
print("\ncellules sémantiques différentes entre la première et la dernière version :", {f.removeprefix("semantic_"): sum(first.loc[e, f] != last.loc[e, f] for e in ex) for f in SEM})
print("dernière version = sortie finale du modèle, par champ :", {f.removeprefix("semantic_"): sum(last.loc[e, f] == models["final"].loc[e, f] for e in ex) for f in SEM})
print("première version = sortie finale, par champ :", {f.removeprefix("semantic_"): sum(first.loc[e, f] == models["final"].loc[e, f] for e in ex) for f in SEM})
# among the cells where first annotation and final output differ: how many were changed in gold
diff = [(e, f) for e in ex for f in SEM if first.loc[e, f] != models["final"].loc[e, f]]
moved = [(e, f) for e, f in diff if last.loc[e, f] == models["final"].loc[e, f]]
print(f"cellules où la première annotation et la sortie finale diffèrent : {len(diff)} ; l'annotation a ensuite pris la valeur du modèle : {len(moved)} ; restées en désaccord : {len(diff) - len(moved)}")
print("désaccords restants :", [(e, f.removeprefix('semantic_'), last.loc[e, f], models['final'].loc[e, f]) for e, f in diff if (e, f) not in moved])
# cells changed more than once
hist = {(e, f): [golds[g].loc[e, f] for g in golds] for e in ex for f in SEM}
multi = {k: v for k, v in hist.items() if sum(a != b for a, b in zip(v, v[1:])) >= 2}
print("cellules modifiées deux fois ou plus :", {f"{e} {f.removeprefix('semantic_')}": " > ".join(dict.fromkeys(v)) if False else " > ".join(x for i, x in enumerate(v) if i == 0 or x != v[i-1]) for (e, f), v in multi.items()})
