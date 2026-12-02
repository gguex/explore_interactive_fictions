"""Audit of the author's calibration annotations, first and last versions, against the rules
of the June instruction (tabularium docs/experiment_log.md, E42): structural rules, contrast
between the explicit choices of a paragraph, links between fields, the blind Claude
reference. With the argument `read`, it also prints the 59 explicit choices to read.

Run from the root of this repository:
    uv run --project ../tabularium python scripts/tabularium/reference_audit.py [read]
"""
import io, json, re, subprocess, sys
from collections import Counter
import pandas as pd
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 90); pd.set_option("display.max_rows", 300)
SEM = ["semantic_risk", "semantic_morality", "semantic_action"]

def read(text):
    df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    df["source_id"] = df["source_id"].str.strip(); df["target_id"] = df["target_id"].str.strip()
    df["edge"] = df["source_id"] + "->" + df["target_id"]
    df["edge"] = df["edge"] + df.groupby("edge").cumcount().map(lambda n: "" if n == 0 else f"#{n}")
    return df.set_index("edge")
def show(commit, path):
    return read(subprocess.run(["git", "show", f"{commit}:{path}"], capture_output=True, text=True, check=True).stdout)

first = show("fdf8cc1", "data/for_edge_extraction/LW01_calibration_edges_gold_2.csv")
last = read(open("data/for_edge_extraction/LW01_calibration_edges_gold.csv").read())
first["semantic_risk"] = first["semantic_risk"].replace("reckess", "reckless")
model = show("b22863e", "results/curnagl_results/csv/LW01_calibration_edges_final.csv")
claude = read(open("data/for_edge_extraction/LW01_calibration_edges_claude.csv").read())
paras = {str(p["id"]): p["text"] for p in json.load(open("data/for_edge_extraction/LW01_calibration.json"))}
n_tags = {i: len(re.findall(r"<choice>", t)) for i, t in paras.items()}

# --- B. structural rules, last version --------------------------------------------------
print("B. Règles de structure, version finale")
per = last.groupby("source_id", sort=False)
print("  arêtes par paragraphe = nombre de balises <choice> :", all(len(g) == n_tags[i] for i, g in per), "; paragraphes :", per.ngroups, "dont sans arête :", sum(v == 0 for v in n_tags.values()))
single = [i for i, g in per if len(g) == 1]
print("  paragraphes à une seule balise :", len(single), "; types :", Counter(last[last.source_id.isin(single)].transition_type))
print("  types :", Counter(last.transition_type), "; première version :", Counter(first.transition_type))
bad_sem = last[(last.transition_type != "explicit_choice") & (last[SEM] != "").any(axis=1)]
empty_sem = last[(last.transition_type == "explicit_choice") & (last[SEM] == "").any(axis=1)]
print("  champs sémantiques hors choix explicite :", len(bad_sem), "; choix explicites sans valeur :", len(empty_sem))
rv = last[(last.realisation_value != "") & ~last.transition_type.isin(["stochastic", "conditional"])]
norv = last[(last.realisation_value == "") & last.transition_type.isin(["stochastic", "conditional"])]
print("  valeur de réalisation hors stochastic/conditional :", len(rv), "; stochastic/conditional sans valeur :", len(norv), list(norv.index))
print("  explicit_choice seul dans son paragraphe (avec d'autres types) :")
for i, g in per:
    k = Counter(g.transition_type)
    if k["explicit_choice"] == 1:
        print("     §", i, dict(k), "->", g[g.transition_type == "explicit_choice"][SEM].iloc[0].tolist())
print("  paragraphes à 2 balises dont une conditional : types de l'autre :", Counter(tuple(sorted(g.transition_type)) for i, g in per if len(g) == 2 and "conditional" in set(g.transition_type)))

# --- A. contrast, first and last --------------------------------------------------------
print("\nA. Contraste : valeurs des choix explicites d'un même paragraphe (paragraphes à 2 choix explicites ou plus)")
POLES = {"semantic_risk": ("cautious", "reckless"), "semantic_morality": ("selfish", "noble"), "semantic_action": ("physical", "tactical")}
def pattern(vals, poles):
    s = set(vals)
    if s == {"neutral"}: return "tous neutres"
    if poles[0] in s and poles[1] in s: return "les deux pôles"
    if "neutral" in s: return "un pôle + neutre"
    return "un seul pôle, sans neutre"
for name, g in (("première version", first), ("version finale", last)):
    print(" ", name)
    for f in SEM:
        c = Counter()
        for i, grp in g.groupby("source_id", sort=False):
            # the explicit choices of the LAST version, to compare the same choices
            ex = [e for e in grp.index if last.loc[e, "transition_type"] == "explicit_choice"]
            if len(ex) >= 2:
                c[pattern([g.loc[e, f] for e in ex], POLES[f])] += 1
        print(f"     {f.removeprefix('semantic_'):9s}", dict(c))
explicit = last.index[last.transition_type == "explicit_choice"]
print("\n   répartition des valeurs sur les 59 choix explicites :")
for f in SEM:
    print(f"     {f.removeprefix('semantic_'):9s} première : {dict(Counter(first.loc[explicit, f]))} ; finale : {dict(Counter(last.loc[explicit, f]))} ; modèle final : {dict(Counter(model.loc[explicit, f]))}")

# --- D. links between fields ------------------------------------------------------------
print("\nD. Liens entre champs, version finale (59 choix explicites)")
for a, b in (("semantic_risk", "semantic_action"), ("semantic_risk", "semantic_morality"), ("semantic_action", "semantic_morality")):
    print(pd.crosstab(last.loc[explicit, a], last.loc[explicit, b]).to_string(), "\n")
print("   première version : risque x action")
print(pd.crosstab(first.loc[explicit, "semantic_risk"], first.loc[explicit, "semantic_action"]).to_string())
# position
pos = last.loc[explicit].copy(); pos["rang"] = pos.groupby("source_id").cumcount()
print("\n   risque selon le rang du choix explicite dans le paragraphe :"); print(pd.crosstab(pos["rang"], pos["semantic_risk"]).to_string())

# --- E. the blind Claude reference against first and last -------------------------------
common = [e for e in claude.index if e in last.index]
ex2 = [e for e in common if last.loc[e, "transition_type"] == "explicit_choice" and claude.loc[e, "transition_type"] == "explicit_choice"]
print(f"\nE. Référence de Claude (à l'aveugle, d'après le texte de l'instruction) : {len(common)} arêtes communes, {len(ex2)} choix explicites des deux côtés")
for f in SEM:
    a = sum(claude.loc[e, f] == first.loc[e, f] for e in ex2); b = sum(claude.loc[e, f] == last.loc[e, f] for e in ex2); m = sum(model.loc[e, f] == claude.loc[e, f] for e in ex2)
    print(f"     {f.removeprefix('semantic_'):9s} Claude = première version : {a}/{len(ex2)} ; Claude = version finale : {b}/{len(ex2)} ; Claude = modèle final : {m}/{len(ex2)}")
ex_all = [e for e in explicit]
print("   modèle final contre première et dernière version, par champ (59 choix) :")
for f in SEM:
    print(f"     {f.removeprefix('semantic_'):9s} {sum(model.loc[e, f] == first.loc[e, f] for e in ex_all)} ; {sum(model.loc[e, f] == last.loc[e, f] for e in ex_all)}")

# --- C. the explicit choices, to read ----------------------------------------------------
if len(sys.argv) > 1 and sys.argv[1] == "read":
    print("\n\nC. LES CHOIX EXPLICITES (première -> finale ; [Claude à l'aveugle])")
    for i, g in last.groupby("source_id", sort=False):
        ex = [e for e in g.index if g.loc[e, "transition_type"] == "explicit_choice"]
        if not ex: continue
        text = re.sub(r"\s+", " ", paras[i])
        body = text.split("<choice>")[0]
        print(f"\n§{i} — {body[-700:] if len(body) > 700 else body}")
        for e in g.index:
            t = g.loc[e, "transition_type"]
            if t != "explicit_choice":
                print(f"   [{t}] {g.loc[e, 'edge_text'][:110]}")
                continue
            def cell(f):
                a, b = first.loc[e, f], last.loc[e, f]
                c = claude.loc[e, f] if e in claude.index else "-"
                return (b if a == b else f"{a}=>{b}") + (f" [{c}]" if c not in (b, "-") else "")
            print(f"   * {g.loc[e, 'edge_text'][:150]}\n       risque {cell('semantic_risk')} | moralité {cell('semantic_morality')} | action {cell('semantic_action')}")
