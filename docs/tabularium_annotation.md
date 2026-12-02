# Annotation des arêtes des livres 1 à 5 avec tabularium

Ce document est le pas-à-pas de l'annotation des transitions (arêtes) des cinq livres de
la série Kai avec [tabularium](../../tabularium), et le relais pour qui reprend le
travail dans ce dépôt. Il est tenu à jour à chaque étape. La procédure suivie est celle de
`tabularium/docs/procedure.md` ; le détail des essais est dans
`tabularium/docs/experiment_log.md` (entrées E34 à E54).

## Le principe

1. Un **jeu de réglage** de 100 paragraphes choisis pour la variété de leurs situations,
   20 par livre. Ceux du livre 1 ont été annotés par G. Guex en juin ; ceux des livres 2 à
   5 ont été préannotés par un modèle de langue, puis relus et corrigés par G. Guex
   (colonne `annotator` de `lw_edges.csv`).
2. Une **boucle d'ajustement** entre ces annotations et le codebook : à chaque désaccord
   entre le modèle et l'annotateur, un geste parmi quatre (ajouter une règle, promouvoir
   un cas en exemple, revoir son annotation, accepter l'erreur). Chaque décision est
   gardée dans un journal.
3. Le **gel** du codebook.
4. Un **test** de 100 paragraphes tirés au hasard, 20 par livre, annotés après le gel et
   avant de voir les réponses du modèle (préannotation par un modèle de langue, relue et
   corrigée par G. Guex, comme pour le réglage). C'est la seule mesure rapportée.
5. Les **runs complets** des cinq livres, qui donnent les arêtes pour la suite du pipeline.

## Où sont les choses

| Quoi | Où |
|---|---|
| Textes bruts de Project Aon (licence Project Aon, à ne pas redistribuer) | `data/raw/LW01` … `LW05` ; téléchargement : `scripts/tabularium/fetch_books.py` |
| Paragraphes de chaque livre, avec leurs balises `<choice>` | `data/processed/nodes_edges/LW0n/LW0n_for_edges_extraction.json` (script `1.1`) |
| Corpus des cinq livres pour tabularium (projet `lw`) | `data/processed/lw/source.txt`, `units.csv` ; identifiants `LW02-141` |
| Cible de chaque choix, lue dans les liens des fichiers | `data/processed/lw/choices.csv` |
| Codebook courant du projet, et ses versions | `codebooks/lw.toml`, `codebooks/versions/lw-v*.toml` |
| Jeu de réglage, avec la raison de chaque paragraphe | `data/lw_tuning_sample.csv` (`scripts/tabularium/select_passages.py`) |
| Jeu de test (tiré après le gel, une seule fois) | `data/lw_test_sample.csv` (`scripts/tabularium/draw_test.py`) |
| Annotations de G. Guex, une ligne par choix | `data/annotations/lw_edges.csv` |
| Journal de la boucle : chaque décision, chaque modification d'annotation | `data/annotations/lw_journal.csv` |
| Journal des versions du codebook | `data/lw_tuning_ledger.csv` |
| Grilles à remplir et fichiers de lecture (fichiers de travail) | `exports/lw_<jeu>_book<n>_grid.xlsx`, `…_reading.md` |
| Instruction gelée, en texte, à suivre pour annoter le test | `exports/lw_instruction_a3da14a098e8d03b.txt` (`scripts/tabularium/show_instruction.py`) |
| Runs | `runs/lw-…` |

Tout se lance depuis la racine de ce dépôt, avec l'environnement de tabularium :
`uv run --project ../tabularium python scripts/tabularium/<script>.py`.

## Pas à pas

### 1. Corpus (fait le 2026-12-01)

```bash
python scripts/tabularium/fetch_books.py 2 3 4 5
for b in LW02 LW03 LW04 LW05; do uv run python scripts/1.1_parse_for_edge_extraction.py --book $b; done
uv run --project ../tabularium python scripts/tabularium/make_corpus.py 1 2 3 4 5
```

1 800 paragraphes, 2 984 choix. Deux cas à connaître, tous deux dans le livre 3 : la
section 94 a une issue mortelle écrite dans un paragraphe de choix sans lien, que le
script `1.1` ne garde pas ; la section 61 a un choix sans cible (une fin de mission).

### 2. Jeu de réglage (fait le 2026-12-01)

`select_passages.py` : pour le livre 1, vingt des cinquante paragraphes annotés en juin
(les sept exemples de l'instruction, des désaccords, des accords, des cas variés) ; pour
les livres 2 à 5, un tirage avec graine dans sept classes de paragraphes (choix unique,
hasard, objet ou or, discipline, combat, deux choix, trois choix ou plus), puis lecture.
Les 80 paragraphes tirés ont été lus et tous gardés.

### 3. Annotation du jeu de réglage (fait le 2026-12-01 : préannotation par un modèle, relue et corrigée par G. Guex)

Pour chaque livre de 2 à 5 : ouvrir `exports/lw_tuning_book<n>_grid.xlsx`, onglet
`annotation`. Chaque ligne est un choix ; le paragraphe est affiché sur la première ligne
de chaque paragraphe ; l'onglet `codebook` rappelle les règles. Remplir :

- `transition_type` pour chaque ligne ;
- `realisation_value` pour `stochastic` et `conditional` (le texte qui déclenche la condition) ;
- `semantic_risk`, `semantic_morality`, `semantic_action` pour `explicit_choice` seulement ;
- `warnings` seulement si le cas est inhabituel.

Le fichier `exports/lw_tuning_book<n>_reading.md` donne les mêmes paragraphes à lire à
part. Pour vérifier une grille sans rien écrire, puis l'enregistrer :

```bash
uv run --project ../tabularium python scripts/tabularium/read_grid.py exports/lw_tuning_book2_grid.xlsx --split tuning --check
uv run --project ../tabularium python scripts/tabularium/read_grid.py exports/lw_tuning_book2_grid.xlsx --split tuning
```

Le livre 1 n'est pas à réannoter : ses vingt paragraphes sont déjà dans
`lw_edges.csv`, avec les trois corrections du 1er décembre dans le journal.

### 4. Boucle d'ajustement (faite le 2026-12-01)

À chaque tour, avec `<run>` le nom du run, par exemple `lw-tune-v0-qwen-r1` :

```bash
# le run de la version courante sur le jeu de réglage, et son dossier pour Curnagl
uv run --project ../tabularium python scripts/tabularium/prepare.py <run> --project lw --units tuning --curnagl exports/to-curnagl-<nom> --job <nom>
# ... copie, sbatch, retour des réponses (README du dossier), puis :
uv run --project ../tabularium python -c "from tabularium.bundle import collect_run; collect_run('runs/<run>')"
uv run --project ../tabularium python scripts/tabularium/loop.py agree <run>     # accord par champ et par livre
uv run --project ../tabularium python scripts/tabularium/loop.py review <run>    # désaccords -> exports/lw_review_<run>.xlsx
# ... dans la feuille : un geste par ligne (rule, example, annotation, accepted), la raison, puis :
uv run --project ../tabularium python scripts/tabularium/loop.py apply <run>     # annotations révisées + journal
uv run --project ../tabularium python scripts/tabularium/loop.py journal         # ce que le journal contient
```

Les paragraphes donnés en exemple au modèle ne comptent pas dans l'accord. Une nouvelle
version du codebook se range dans `codebooks/versions/lw-v<n>.toml`, avec une ligne dans
`data/lw_tuning_ledger.csv`.

Ce qui a été fait : neuf versions écrites (0 à 7 et 2a), toutes mesurées par un run ;
77 décisions au journal, 25 annotations révisées dont 24 vers la valeur du modèle. Une
seule règle est retenue, la définition du champ d'action (`tactical` = le cerveau,
`physical` = le corps utilisé de manière athlétique, `neutral` = le reste) ; deux règles
sur le risque et un remplacement de deux exemples ont été mesurés puis écartés.

### 5. Gel (fait le 2026-12-01)

`codebooks/lw.toml` est la **version 5, gelée** (`a3da14a098e8d03b`) : l'instruction gelée
du livre 1 avec ses sept exemples, plus la définition du champ d'action. Sur le jeu de
réglage (93 paragraphes hors exemples, 211 arêtes, 117 choix explicites) : toutes les
arêtes et leurs cibles, type 211 sur 211, risque 96 sur 117, moralité 114, action 108.
Ces chiffres disent la cohérence entre le codebook et les annotations, pas une exactitude.
Le codebook ne change plus.

### 6. Test (tiré, annoté et enregistré le 2026-12-01)

`draw_test.py`, lancé une fois : `data/lw_test_sample.csv`, 100 paragraphes, 20 par livre,
graine 20261202, hors du jeu de réglage et des 50 sections de juin ; 171 choix à annoter
(32, 32, 35, 38, 34 par livre). Le fichier ne se retire pas.

Pour chaque livre de 1 à 5 : remplir `exports/lw_test_book<n>_grid.xlsx` en suivant
l'instruction gelée (`exports/lw_instruction_a3da14a098e8d03b.txt`), le fichier
`exports/lw_test_book<n>_reading.md` donnant les paragraphes à lire. Vérifier, puis
enregistrer en disant qui a annoté :

```bash
uv run --project ../tabularium python scripts/tabularium/read_grid.py exports/lw_test_book1_grid.xlsx --split test --check
uv run --project ../tabularium python scripts/tabularium/read_grid.py exports/lw_test_book1_grid.xlsx --split test \
    --annotator "Claude Opus 5.5 (Anthropic), then reviewed and corrected by G. Guex (2026-12-02)"
```

Règle du test : les réponses du modèle mesuré (Qwen) sur ces paragraphes ne sont pas
ouvertes avant que les cinq grilles soient enregistrées ; la mesure est lue une seule fois.

### 7. Run du test et run complet (faits le 2026-12-01)

Deux runs avec la version gelée, dans un même dossier et un même job (`lw-final`, une
heure) : `lw-test-v5-qwen-r1` (les 100 paragraphes du test) et `lw-full-v5-qwen-r1` (les
1 800 paragraphes des cinq livres). Dossier : `exports/to-curnagl-lw-final/`, les
commandes sont dans son `README.md`. Au retour des réponses, et après l'enregistrement
des grilles du test :

```bash
uv run --project ../tabularium python -c "from tabularium.bundle import collect_run; collect_run('runs/lw-test-v5-qwen-r1'); collect_run('runs/lw-full-v5-qwen-r1')"
uv run --project ../tabularium python scripts/tabularium/loop.py agree lw-test-v5-qwen-r1 --split test   # la mesure, lue une fois
```

Résultat du test (tabularium, E54) : les 171 arêtes et leurs cibles ; type 163 sur 171
(κ 0,93) ; sur les 77 choix explicites, risque 46 (κ 0,46), moralité 68 (κ 0,65), action
60 (κ 0,72). Le type et l'action atteignent le critère fixé à l'avance (κ ≥ 0,7), le
risque et la moralité non (la moralité n'a que 5 valeurs non neutres dans la référence).
La référence du test a été préannotée par Claude Opus 5.5, puis relue et corrigée par
G. Guex (grilles `exports/lw_test_book<n>_grid_annotated.xlsx`).

Run complet `lw-full-v5-qwen-r1` : 1 800 réponses valides, 2 984 arêtes pour 2 984 choix,
cibles conformes aux liens dans 1 799 paragraphes (exception : LW03-61, choix sans lien).
Sa table se lit par `Project("lw", root=Path(".")).run_table("lw-full-v5-qwen-r1")`.

### 8. Arêtes des cinq livres (écrites le 2026-12-01)

```bash
uv run --project ../tabularium python scripts/tabularium/export_edges.py                      # les cinq livres
uv run --project ../tabularium python scripts/tabularium/export_edges.py --books 2 3 --replace  # réécrire des fichiers existants
```

`export_edges.py` écrit, depuis le run complet, un fichier par livre au format du
pipeline : `data/processed/nodes_edges/LW0n/LW0n_edges.csv`, soit 556, 576, 603, 568 et
680 arêtes (2 983 en tout). Un fichier existant n'est remplacé qu'avec `--replace` ; sans
cette option le nouveau fichier est écrit à côté, `LW0n_edges_tabularium.csv`.

Deux décisions de G. Guex, le 2026-12-01 :

- **Le livre 1 prend le nouveau fichier**, pour que les cinq livres soient annotés par
  le même codebook. Le fichier de juin est gardé dans
  `data/processed/nodes_edges/LW01/archives/LW01_edges_before_tabularium.csv` (et dans
  git). Le nouveau a les mêmes 556 arêtes, cibles et textes ; type identique 554 fois sur
  556 ; sur les 291 choix explicites des deux côtés, risque identique 244 fois, moralité
  283, action 263.
- **Les valeurs sont celles du modèle partout**, y compris dans les 200 paragraphes
  annotés par G. Guex, pour la cohérence interne (l'option `--annotations`, non utilisée,
  mettrait les annotations à leur place).

### 9. Reprise du réglage après le premier test (en cours depuis le 2026-12-01)

Après le test, G. Guex a relu ses annotations et l'instruction, et écrit de nouvelles
règles pour les trois champs sémantiques. Le test de l'étape 6 a servi à les écrire : ses
100 paragraphes deviennent du matériel de réglage, et un **nouveau test** sera tiré après
le prochain gel, dans les paragraphes jamais utilisés. Les fichiers d'arêtes de l'étape 8
seront réécrits après le run complet de la version gelée (une commande).

Versions candidates, toutes égales à la version 5 sauf un champ (`codebooks/versions/`) :
`lw-v8` (risque : s'engager ou se retirer, cas où tout est neutre, conflits et choix
seul), `lw-v9` (moralité : neutre par défaut, `noble` et `selfish` resserrés), `lw-v10`
(action : jugée d'après le verbe principal), `lw-v11` (les trois). `codebooks/lw.toml`
reste la version 5. Runs préparés sur les 200 paragraphes annotés :
`lw-dev-v8-qwen-r1` … `lw-dev-v11-qwen-r1`, dossier `exports/to-curnagl-lw-dev-v8/`, job
`lw-dev-v8`. Un run se prépare avec une version précise par
`prepare.py <run> --project lw --units tuning+test --codebook codebooks/versions/lw-v8.toml`.

Lecture, pour chaque run et chaque jeu :

```bash
uv run --project ../tabularium python scripts/tabularium/loop.py agree lw-dev-v8-qwen-r1 --split tuning
uv run --project ../tabularium python scripts/tabularium/loop.py agree lw-dev-v8-qwen-r1 --split test
```

Repères de la version 5 : jeu de réglage 318 cellules sur 351 (risque 96, moralité 114,
action 108, sur 117 choix) ; ancien test 174 sur 231 (risque 46, moralité 68, action 60,
sur 77 choix).

Résultat des versions 8 à 11 (tabularium, E55) : aucune ne fait mieux que la version 5
sur l'ensemble ; les règles du risque gagnent 8 choix sur l'ancien test et en perdent 12
sur le jeu de réglage.

**Version 12** (préparée le 2026-12-01, à la demande de G. Guex) : une instruction
réécrite à partir des annotations des 200 paragraphes, gardée telle quelle dans
`codebooks/versions/lw-v12-source.txt`. `codebooks/versions/lw-v12.toml` en porte les
règles et les huit exemples, phrase pour phrase ; l'instruction que tabularium en tire
reprend 362 des 377 lignes de la source (diffèrent : la liste des valeurs permises, les
titres des exemples, deux ou trois formules). Deux runs sur les 200 paragraphes, dossier
`exports/to-curnagl-lw-dev-v12/`, job `lw-dev-v12` : `lw-dev-v12-qwen-r1` (le codebook)
et `lw-dev-v2text-qwen-r1` (la source envoyée mot pour mot, run écrit à la main, comme
contrôle de la mise en page).

Avec cette version, 41 cellules d'annotation ont été corrigées dans 18 paragraphes (19
dans les champs mesurés, 22 avertissements), chacune avec sa ligne au journal : trois
choix libres placés après une condition deviennent `explicit_choice` (LW03-329, LW04-113,
LW01-200), cinq valeurs sémantiques changent.

**Version 13** (`codebooks/versions/lw-v13.toml`, demandée par G. Guex) : la version 12
sans les formules de ses règles qui décrivent une scène d'un paragraphe annoté (treize
retraits : les boutons, la caravane, la corde vers le navire, les dalles, le bras de fer,
l'étai, rallier les défenseurs, etc.) ; restent les classes générales et les verbes
simples ; mêmes huit exemples. Run `lw-dev-v13-qwen-r1`, dans le même job. La différence
entre les versions 12 et 13 dit ce que ces formules apportent sur les paragraphes dont
elles viennent.

À savoir pour lire ces runs : les règles de la version 12 nomment des cas des
paragraphes annotés, et deux exemples sont construits sur LW04-113 et LW02-326, qu'on
laisse hors de la lecture. L'accord sur les 200 paragraphes n'est donc pas une mesure ;
seul le nouveau test en sera une.

```bash
uv run --project ../tabularium python scripts/tabularium/loop.py agree lw-dev-v12-qwen-r1 --split tuning --common lw-tune-v5-qwen-r1 --without LW04-113,LW02-326
uv run --project ../tabularium python scripts/tabularium/loop.py agree lw-dev-v12-qwen-r1 --split test --common lw-tune-v5-qwen-r1 --without LW04-113,LW02-326
```

Repères de la version 5 contre les annotations corrigées, sur les mêmes paragraphes : jeu
de réglage 311 cellules sur 348 (type 206 sur 207 ; risque 94, moralité 112, action 105,
sur 116 choix) ; ancien test 178 sur 234 (type 163 sur 170 ; risque 47, moralité 69,
action 62, sur 78 choix).

## Pour la suite du pipeline

À savoir avant de construire les graphes des livres 2 à 5 :

- **LW03-61** : son seul choix n'a pas de lien (une fin de mission, échec) ; l'arête que
  le modèle avait dirigée vers la section 2 n'est pas écrite. Ce nœud n'a donc pas
  d'arête sortante.
- **LW03-94** : une issue mortelle est écrite dans un paragraphe de choix sans lien, que
  le script `1.1` ne garde pas : elle n'est ni dans le corpus ni dans les arêtes.
- Les fichiers de nœuds (`LW0n_nodes.csv`, script `1.2`) des livres 2 à 5 ne sont pas
  faits ; le pré-graphe, les profils, les indices et les trajectoires non plus.
- **Livre 1** : son fichier d'arêtes a changé le 2026-12-01. Tout ce qui en dérive
  (`data/processed/pregraph/LW01`, graphe, profils, indices, trajectoires) date de
  l'ancien fichier et est à recalculer.
