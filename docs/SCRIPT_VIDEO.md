# Script de la vidéo de démonstration (8 à 10 minutes)

Objectif : montrer le produit **et** ses preuves. Avant de filmer : lancer `scripts/warmup_and_check.sh` (API réveillée, 0 KO) et ouvrir le site dans un onglet neuf. Débit visé : environ 140 mots par minute. Tout chiffre cité vient de `docs/PREUVES.md`.

## 0:00 à 1:00 · Le problème (slide 1)
« Bruno est menuisier RGE près d'Angers. Ses devis mélangent plusieurs fournisseurs et plusieurs taux de TVA : 5,5 % quand l'ouvrage est éligible, 10 % en rénovation classique, 20 % sinon. Une erreur de taux ou de marge se paie. Artisan-Copilot calcule le devis avec des règles écrites et sourcées, et l'IA explique, sans jamais décider d'un prix. »
À l'écran : slide problème. Ne pas citer « 75 min à 5 h » tant que la source n'est pas liée.

## 1:00 à 2:30 · L'accueil et les données (écran Accueil)
« Voici le tableau de bord de Bruno, calculé sur son vrai export : 95 dossiers, dont 30 signés pour 157 238 € HT, et 30 devis en attente pour 210 450 € HT. Côté chantiers, +97 heures de dépassement : sur les 92 poses qui ont des heures réelles, 1 005 heures réalisées pour 908 prévues, 42 poses en dépassement. J'ai traité le statut "ok" comme "signé" : c'est une hypothèse à valider avec Bruno. »
Montrer la carte "À traiter aujourd'hui" (28 points).

## 2:30 à 4:00 · Question métier avec preuve (barre de recherche)
Poser : « Quelle TVA pour la baie alu KL-BAIE-ALU-02 dans une maison de 1978 ? »
« La réponse est 5,5 %. Cliquez sur "Comment c'est vérifié" : la règle RGE-BAIE-02, le seuil Uw ≤ 1,4 et la source réglementaire. L'IA cite une fiche du graphe, elle n'invente pas la règle. »
Puis la question piège : « Quel prix pour une fenêtre cintrée sur mesure à Angers ? »
« Le système refuse de chiffrer : ouvrage sur-mesure, prix à établir par Bruno. Aucun prix inventé. »

## 4:00 à 6:00 · Le pré-devis (Mes devis → Atelier Pré-Devis)
Charger le scénario SCI Les Tilleuls, cliquer sur Analyser le relevé.
« Trois lignes, trois taux : la baie à 5,5 %, le volet roulant à 10 % parce que son ΔR vaut exactement 0,22 et que le seuil est strictement supérieur à 0,22, le dressing sur-mesure à 20 %. La TVA se calcule ligne par ligne, jamais en moyenne. Majorations : dépose, étage sans ascenseur. Déplacement : 242 € pour Cholet. Marge 38,1 %, au-dessus de la cible de 38 %. Et le bandeau : validation humaine obligatoire, rien ne part sans Bruno. »
Annoncer le chrono mesuré (PREUVES.md, section 2) ou ne pas annoncer de durée.

## 6:00 à 7:15 · Tarifs, factures, accords-cadres
« Le copilote compare les factures fournisseurs aux tarifs de Bruno : la facture FA5369 montre une hausse de 9,8 %, soit +251,59 € HT. Les accords-cadres arrivent à échéance fin 2026 : l'écran les signale. »
Dire que certains accords portent la mention "données de démo".

## 7:15 à 8:30 · Règles et gouvernance (Règles & transparence)
« Les seuils ne sont pas dans le code mais dans 28 fiches Markdown. Bruno les modifie dans l'éditeur graphique, sans développeur. Le graphe s'exporte en Cypher pour Neo4j. Aujourd'hui, en ligne, le graphe est servi depuis les fiches en mémoire : l'instance Neo4j Aura est la prochaine étape. »
Montrer `GET /health` si Aura n'est pas branché : transparence plutôt que slide trompeuse.

## 8:30 à 9:30 · Qualité, limites, suite (slides finales)
« 30 tests automatisés passent en intégration continue. Aucun secret dans le dépôt : les clés passent par des variables d'environnement. Limites : hypothèses de trajet à valider, nacelle et remises non modélisées, hébergement gratuit qui se réveille en environ deux minutes. Prochaines étapes : Neo4j Aura, OCR de nouveaux scans, PDF de devis. Coûts de phase 2 : à chiffrer, aucune estimation sourcée à ce jour. »

## 9:30 à 10:00 · Clôture
« Un devis juste, prouvé, validé par un humain. Le code, le README et les preuves sont dans le dépôt. Merci. »

## Check-list avant export
- [ ] `scripts/warmup_and_check.sh` : 0 KO
- [ ] Chrono des 3 pré-devis inscrit dans PREUVES.md
- [ ] Test des 20 questions inscrit dans PREUVES.md (ou formule "0 hallucination" supprimée)
- [ ] Slide architecture : "Neo4j" remplacé par "OKF + export Cypher" si Aura non branché
- [ ] Slides coûts : chiffres sourcés ou "à chiffrer"
- [ ] Durée entre 8 et 10 minutes
