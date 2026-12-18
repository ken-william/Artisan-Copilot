# Preuves : chaque chiffre de la démo, sa source ou sa mesure

Règle d'équipe : « une affirmation sans preuve ne compte pas ». Statuts : **Prouvé** (reproductible, commande ou fichier indiqué), **À mesurer** (protocole fourni, résultat à inscrire), **Retiré** (ne pas dire en démo).

## 1. Chiffres prouvés

| Affirmation | Valeur | Comment le vérifier |
| :--- | :--- | :--- |
| Dossiers devis | 95 | `SUIVI DEVIS 2026 v3 FINAL.xlsx` : 98 lignes, 3 identifiants en double, donc 95 dossiers distincts |
| Devis signés | 30 | Statuts `signé`, `signe` et `ok` normalisés en `signe` (`backend/app/etl/clean.py`, dictionnaire `STATUS`). **Hypothèse à valider avec Bruno : `ok` = signé.** |
| CA signé | 157 238 € HT | Somme des 30 montants (certains sont saisis en texte, ex. « 8 330€ »), calculée par `sum_quotes` dans `backend/app/etl/ingest.py` ; recalcul indépendant identique |
| Devis en attente | 30 devis, 210 450 € HT | Même méthode, statuts envoyé, relancé, en attente |
| Dépassement de pose | +97 h | `planning poses 2026.xlsx` : sur les **92 lignes ayant des heures réelles**, 908 h prévues pour 1 005 h réelles, 42 lignes en dépassement. À dire ainsi, pas « sur 109 chantiers » |
| Contenu du graphe | 14 produits, 9 règles, 5 accords (28 fiches) | `GET /health` : `okf_products`, `okf_rules`, `okf_agreements` |
| Tests automatisés | 30 verts | `cd backend && pytest tests -v` (CI GitHub Actions à chaque PR) |
| Calcul de TVA ligne par ligne | 5,5 / 10 / 20 % sur un même devis | `scripts/warmup_and_check.sh` : cas SCI Les Tilleuls (Cholet) |
| Seuil strict ΔR > 0,22 | volet à ΔR 0,22 taxé à 10 % | même script, test `test_business_rules.py` |
| Temps de calcul d'un pré-devis | environ 10 ms côté moteur (mesure locale) | sortie de `scripts/warmup_and_check.sh` (« durée de l'appel API ») |
| Aucun prix inventé sur un ouvrage sur-mesure | alerte bloquante | `RulesPricingEngine` (alertes bloquantes) et question « fenêtre cintrée » sur le site en ligne |
| `requires_human_validation` | toujours vrai | `backend/app/engine/pricing.py` |
| Aucun secret dans le dépôt | 0 | `git log -p \| grep -E "AIza\|sk-"` renvoie vide ; `.env.example` seul suivi |

## 2. À mesurer avant de l'affirmer

| Affirmation de la vidéo actuelle | Problème | Formulation défendable | Protocole |
| :--- | :--- | :--- | :--- |
| « < 90 s » par pré-devis | Le calcul prend environ 10 ms ; les 90 s dépendent de la saisie humaine, jamais chronométrée | « Un pré-devis en moins de N secondes » avec N mesuré | Chronométrer 3 pré-devis réalisés par un non-développeur depuis « Nouveau devis » jusqu'au résultat. Inscrire les temps ici : ____ / ____ / ____ s |
| « 75 min à 5 h » avant | Source non retrouvée dans le dépôt | Citer la source (cadrage de Théo, entretien Bruno) ou supprimer | Retrouver le document d'origine et le lier ici |
| « 0 % d'hallucination » | Non mesurable tel quel | « Sur N questions testées, 0 réponse sans règle citée » | Poser 20 questions TVA/accords (dont 5 pièges), noter pour chacune si la règle citée existe dans `data/okf/`. Résultat : __/20 |
| « 100 % contrôle humain » | Vrai pour l'envoi (aucun prix part sans validation de Bruno), pas pour l'extraction | « Aucun prix n'est envoyé sans validation de Bruno » | Déjà prouvé par `requires_human_validation` |
| « Neo4j » sur la slide d'architecture | En production, `neo4j_configured` vaut `false` | « Graphe OKF, export Cypher prêt pour Neo4j Aura » tant qu'Aura n'est pas branché | `GET /health` |

## 3. À retirer ou à sourcer

- Coûts Phase 2 (« ~16 à 30 €/mois », « 0 € jusqu'au 31/12 ») : aucune source dans le dépôt. Soit lier les pages tarifaires officielles consultées à la date de livraison, soit dire « à chiffrer ».
- Hypothèses de trajet (45 min, 0,65 €/km, 12,50 €/poseur/jour, 2 €/h, 7 h/jour) : à présenter comme hypothèses configurables à valider avec Bruno, pas comme des faits.

## 4. Limite connue du mode hors-ligne

Sans clé Gemini (ex. exécution locale), l'assistant bascule en `deterministic-fallback`. Dans ce mode, la question « prix d'une fenêtre cintrée sur mesure » reçoit le résumé des KPI de l'atelier au lieu du refus explicite, ce qui n'invente pas de prix mais ne répond pas à la question. En ligne (Gemini actif), le refus est correct. Piste : router les mots-clés `sur mesure`, `cintré`, `spécifique` vers l'alerte bloquante du moteur.
