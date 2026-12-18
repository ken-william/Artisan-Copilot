# Artisan-Copilot — Les Ateliers Michel

Copilote d'atelier pour PME de menuiserie RGE (cas fictif **Les Ateliers Michel**, Le Lion-d'Angers / Angers) : pré-devis multi-fournisseurs et multi-TVA, graphe de gouvernance **OKF** (export **Cypher** compatible Neo4j) sans RAG vectoriel, éditeur graphique des règles sans code, contrôle de marge sur factures scannées, connecteur **Airtable** et assistant **Google ADK**.

> [!IMPORTANT]
> **Règle métier** : l'IA extrait et explique en citant ses sources ; le moteur Python + Graphe calcule à 100 % ; aucun devis ni tarif ne part sans validation humaine explicite de Bruno.

## Liens en ligne (Démonstration V1)

- **Interface web (Vercel + Backend connecté)** : https://artisan-copilot.vercel.app/
- **API & Documentation interactive (Swagger Render)** : https://artisan-copilot-api.onrender.com/docs *(instance gratuite : prévoir jusqu'à ~2 min au premier réveil ; lancer `scripts/warmup_and_check.sh` avant toute démonstration)*
- **Miroir statique (GitHub Pages)** : https://ken-william.github.io/Artisan-Copilot/
- **Manuel de prise en main client** : [`docs/GUIDE_UTILISATEUR.md`](docs/GUIDE_UTILISATEUR.md)
- **Preuves chiffrées (chaque chiffre de la démo, sa source ou sa mesure)** : [`docs/PREUVES.md`](docs/PREUVES.md)
- **Script de la vidéo de démonstration** : [`docs/SCRIPT_VIDEO.md`](docs/SCRIPT_VIDEO.md)

## Démarrage rapide en local (3 commandes)

```bash
# 1. Backend (ETL SQL + Graphe OKF + API FastAPI + Google ADK)
cd backend && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
python -m app.etl.ingest && uvicorn app.api.main:app --reload --port 8000

# 2. Frontend (React + Vite + Tailwind)
cd frontend && npm install && npm run dev
```

- Interface locale : `http://localhost:5173`
- Documentation OpenAPI : `http://localhost:8000/docs`
- Tests unitaires & API : `cd backend && pytest tests -v`

## Architecture : Socle V1 livré vs Évolution Phase 2

### 1. Livré et vérifié en V1 (Option 1 — 0 à 3 €/mois)
- **Pipeline Data & SQL (`#2`)** : ingestion et nettoyage de 5 sources réelles en SQLite via SQLAlchemy (`95` devis uniques, `157 238 €` signés, `109` poses dont `+97 h` d'écart, `6` factures / `19` lignes, `219` écritures FEC, `28` alertes) — détail chiffré dans [`docs/ISSUE_2_DATA.md`](docs/ISSUE_2_DATA.md).
- **Graphe OKF & export Cypher Neo4j (`#3`)** : `28` fiches Markdown + YAML dans `data/okf/` (`14` produits, `9` règles RGE/TVA/majorations, `5` accords fournisseurs) exportées en **Cypher** (chargement Neo4j prêt, non branché en ligne) (`GET /api/graph/cypher`), avec repli automatique en mémoire sans serveur Neo4j.
- **Éditeur graphique de gouvernance (sans code)** : directement dans l'onglet **Règles & transparence → Éditer & gouverner**, le dirigeant peut modifier un seuil thermique (`Uw`, `Ud`, `ΔR`), un taux de TVA, un accord fournisseur (ex. réactiver Millet) ou un produit et recharger le graphe instantanément.
- **Moteur de prix déterministe (`#4`)** : TVA calculée ligne par ligne (jamais de TVA moyenne), majorations lues dans le graphe, trajet offert jusqu'à 45 min, vérification des accords, garde-fou sur-mesure (`requires_human_validation = True`), hypothèses atelier ajustables dans **Paramètres & aide**.
- **API FastAPI + Agent Google ADK (`#5`)** : `5 FunctionTools` métier sans RAG vectoriel (`extract_chantier_notes`, `query_knowledge_graph`, `compute_deterministic_quote`, `query_atelier_kpis`, `check_supplier_agreements`) + pare-feu anti-injection (`sanitize_field_notes`) + repli déterministe sans clé Gemini.
- **Interface 6 écrans (`#6`, `#7`, `#8`) & Connecteur Airtable** : `Accueil`, `Mes devis` (`Atelier Pré-Devis` + `Aperçu client` imprimable PDF + envoi `Airtable` + `Dossiers devis`), `Chantiers & poses`, `Tarifs & factures`, `Règles & transparence` et `Paramètres & aide` (saisie sécurisée des clés API, test & création de tables Airtable, guide client).

### 2. Évolutions Phase 2 & Extensions (Roadmap)
- **Architecture Option 2 (BigQuery + MCP)** : branchement `BigQuery` (`ObjectRef` multimodal) + `Google Cloud Conversational Analytics API` + `McpToolset` (`~16–30 €/mois` dès 2027) — comparatif détaillé dans [`docs/ARCHITECTURE_ET_COUTS.md`](docs/ARCHITECTURE_ET_COUTS.md).
- **Extensions produit & infra** : instance **Neo4j Aura** permanente, OCR automatisé sur de nouveaux scans de factures, et génération PDF serveur 3 pages (maquette/POC explorée sur la branche de référence `sandbox/poc-complet`).

## Structure du dépôt

```text
data/raw/         # Données fictives brutes (référentiels Excel, devis, poses, compta CSV, factures JPG, notes)
data/okf/         # 28 fiches de gouvernance OKF (Markdown + YAML) éditables et compilées dans le graphe
backend/app/      # ETL, SQLAlchemy, graphe OKF/Neo4j + writer, moteur déterministe, agent ADK, services Airtable/config, FastAPI
backend/tests/    # 30 tests automatisés (règles pièges RGE/Multi-TVA, ETL, Neo4j/Cypher, API, gouvernance & Airtable)
frontend/         # Application React + TypeScript + Tailwind à 6 écrans (#FAF9F6 / #222221 / #F26100)
docs/             # Manuel utilisateur client, Architecture & coûts, Audit data (#2), Guide Git équipe
```

## Répartition équipe & qualité

- **3 contributeurs, 9 issues socle clôturées par PR vers `develop`** : **Linda** (`#2` Data & Accueil), **Harald** (`#3` Neo4j/Cypher, `#4` Moteur déterministe & Règles), **Théophane** (`#1`, `#5` API/ADK, `#6`–`#8` Front & suite + gouvernance/Airtable, `#9` CI & déploiement).
- **Tests CI** : 30 tests Python (`pytest tests -v`) + double build TypeScript/Vite à chaque Pull Request.
- **Secrets** : aucun jeton ni mot de passe dans le dépôt ; gestion via `.env` / Render Environment ou saisie masquée en session dans **Paramètres & aide**.

## Limites connues (V1)

- Les cotes spéciales hors grille standard (ex. fenêtre cintrée) bloquent le chiffrage automatique et exigent une saisie manuelle par le commercial.
- **État en production à la date de livraison** : `GET /health` renvoie `neo4j_configured: false` et `graph_backend: okf-markdown`. Le graphe est donc servi depuis les fiches OKF en mémoire ; le Cypher (`GET /api/graph/cypher`) est généré et prêt à être chargé dans Neo4j, mais aucune instance Aura n'est branchée en ligne.
- Connexion à un serveur Neo4j distant testée avec un driver simulé en CI (`test_16`, `test_17`) : prévoir une instance Neo4j Aura et ses variables d'environnement pour l'exécution distante permanente.
- Hypothèses de trajet et panier repas par défaut (`45 min`, `0,65 €/km`, `12,50 €/poseur/j`, `2 €/h`, `7 h/j`) absentes de l'Excel initial, configurables dans **Paramètres & aide** et à confirmer avec Bruno.
- Non modélisés dans le chiffrage devis (`pricing.py`) : location nacelle/échafaudage, supplément énergie, remise commerciale manuelle, condition `Sw >= 0,3` de `RGE-FEN-01` et répercussion automatique des hausses fournisseurs sur les prix de vente (la détection des dérives factures est en revanche active dans l'ETL et l'écran **Tarifs & factures**).
- Sur l'hébergement gratuit Render (système de fichiers éphémère), les éditions OKF et clés saisies dans l'interface s'appliquent immédiatement en session active, mais sont réinitialisées au redémarrage du conteneur (pour figer en production : commit des `.md` dans Git et variables d'environnement Render).