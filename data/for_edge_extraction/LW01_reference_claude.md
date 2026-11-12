# Référence des arêtes établie par Claude (LW01, 2026-11-12)

Ces fichiers ne sont **pas un gold standard** : ils ont été annotés par un modèle de langue,
Claude Opus 5.5 (Anthropic), à la demande de G. Guex, faute de temps pour une annotation humaine
(voir `docs/future_improvements.md`, § 13.3). Ils servent de référence pour mesurer tabularium
et l'ancien pipeline sur des sections que ni l'un ni l'autre n'ont servi à régler.

| Fichier | Contenu |
|---|---|
| `LW01_test_sample.csv` | les 50 sections du jeu de test, tirées au hasard |
| `LW01_calibration_edges_claude.csv` | 85 arêtes : les 43 sections de calibration hors exemples du guide, annotées à l'aveugle |
| `LW01_test_edges_claude.csv` | 87 arêtes : les 50 sections du test, annotées à l'aveugle |

Les colonnes sont celles de `LW01_calibration_edges_gold.csv`.

## Le guide suivi

`cluster_scripts/system_prompt_final.txt`, l'instruction finale de l'ancien pipeline, lue en entier
avant d'annoter. Ses sept exemples (sections 1, 2, 21, 97, 100, 276, 339) donnent leurs réponses :
ces sections sont exclues du contrôle et du tirage.

## Le tirage du test

Parmi les 283 sections qui ont au moins une balise `<choice>`, hors des 50 sections de calibration
et hors des exemples du guide, 50 sections tirées avec `random.Random(20261112).sample` sur la liste
des identifiants triés numériquement. Elles contiennent 87 balises `<choice>`.

## Le protocole, dans l'ordre

1. **Calibration à l'aveugle.** Annotation des 43 sections de calibration à partir de leurs textes
   et du guide seulement, sans ouvrir `LW01_calibration_edges_gold.csv` ni `LW01_edges.csv`. Les
   cibles et les textes des arêtes sont extraits des balises par un script ; les jugements
   (type, valeur de réalisation, trois attributs sémantiques, avertissement) sont ceux de Claude.
   Le fichier a été écrit avant toute comparaison et n'a pas été modifié ensuite.
2. **Comparaison avec la référence de G. Guex** sur ces 85 arêtes :

   | Variable | n | accord exact | κ |
   |---|---|---|---|
   | transition_type | 85 | 0,99 | 0,98 |
   | realisation_value (même type) | 22 | 0,86 | |
   | semantic_risk (choix explicites des deux côtés) | 50 | 0,94 | 0,91 |
   | semantic_morality | 50 | 0,94 | 0,75 |
   | semantic_action | 50 | 0,88 | 0,81 |
   | avertissement présent ou non | 85 | 0,82 | 0,10 |

   Ces chiffres sont un peu optimistes : les règles du guide ont été écrites en regardant ces cas.
   Deux des trois désaccords sur `realisation_value` viennent de valeurs absentes dans la référence
   humaine pour des arêtes conditionnelles.
3. **Conventions retenues de cette comparaison**, appliquées au test en plus du guide :
   - moralité : dans une scène où d'autres sont en danger, combattre ou aider est `noble`, fuir ou
     partir est `selfish` ; partir seul dans une crise est `selfish` ; sans autrui en jeu, `neutral` ;
   - action : appeler ou avertir quelqu'un est `tactical` ; manipuler un mécanisme, lancer un objet,
     chevaucher à découvert sont `physical` ; choisir un chemin pour éviter un danger est `tactical` ;
   - risque : aborder des soldats identifiés comme amis est `neutral` ;
   - une vraie décision (fuir un combat) reste `explicit_choice` même à côté d'une seule condition
     de combat ; seule la branche complémentaire (« If you do not… ») est `conditional` ;
   - `realisation_value` : toute la proposition conditionnelle ;
   - avertissement seulement quand le texte du choix porte lui-même une mécanique (une perte pendant
     la transition).
4. **Test à l'aveugle.** Annotation des 50 sections tirées, sans ouvrir `LW01_edges.csv`. Le fichier
   est scellé : il n'est plus modifié, et son empreinte est dans le journal des expériences de
   tabularium (entrée E34).

## Limites

- Annotateur unique, qui est un modèle : la référence peut partager des erreurs avec les modèles
  qu'elle sert à mesurer.
- Les attributs sémantiques reposent sur 53 choix explicites dans le test ; la moralité y est rare
  (4 valeurs non neutres), son κ sera peu informatif.
- Une relecture humaine d'un sous-échantillon (une vingtaine d'arêtes) estimerait le taux d'erreur
  de cette référence ; elle n'est pas faite.
