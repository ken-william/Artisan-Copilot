# Artisan-Copilot — Les Ateliers Michel

Copilote d'atelier pour PME de menuiserie RGE (cas fictif **Les Ateliers Michel**, Le Lion-d'Angers / Angers) : pré-devis multi-fournisseurs et multi-TVA, graphe de gouvernance **OKF** sans RAG vectoriel, contrôle de marge sur factures scannées, détection d'anomalies et assistant **Google ADK**.

> [!IMPORTANT]
> **Règle métier** : l'IA extrait et explique en citant ses sources ; le moteur Python + Graphe calcule à 100 % ; aucun devis ni tarif ne part sans validation humaine explicite.

## Démarrage rapide (3 commandes)

```bash
# 1. Backend (ETL + Graphe OKF + API FastAPI + Google ADK)
cd backend && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
python -m app.etl.ingest && uvicorn app.api.main:app --reload --port 8000

# 2. Frontend (React + Vite + Tailwind)
cd frontend && npm install && npm run dev
```

- Interface web : `http://localhost:5173`
- Documentation OpenAPI : `http://localhost:8000/docs`
- Tests unitaires & API : `cd backend && pytest tests -v`

## Architecture & Gouvernance

- **Socle V1 retenu (Option 1 — 0 à 3 €/mois)** : `FastAPI` + `Google ADK` (`5 FunctionTools` métier, sans RAG vectoriel) + `SQLAlchemy` (SQLite local / PostgreSQL Supabase) + `Graphe OKF` chargé dans `Neo4j` (requêtes `Cypher`, repli automatique sur les fiches sans base) + `PDF 3 pages` + sync `Airtable` optionnelle.
- **Graphe de connaissances** : 14 produits, 9 règles (RGE, TVA, majorations), 5 accords fournisseurs. Les seuils (Uw, Ud, DeltaR, majorations) sont des champs des fiches `data/okf/`, jamais du code : modifier une fiche change la décision. Export complet : `GET /api/graph/cypher`.
- **Moteur de prix déterministe** : TVA par ligne (jamais de TVA moyenne), majorations lues dans le graphe, trajet offert jusqu'à 45 min, marge avec remise d'accord, alertes bloquantes. `requires_human_validation` est toujours vrai.
- **Secrets** : `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` uniquement en variables d'environnement (`.env`, Render), jamais dans le dépôt. Sans mot de passe, le graphe tourne sur les fiches en mémoire.
- **Évolution Phase 2 (Option 2)** : branchement `BigQuery` (`ObjectRef` multimodal) + `Google Cloud Conversational Analytics API` + `MCP` (`~16–30 €/mois` dès 2027).
- Détails complets, coûts et banc d'essai comparatif : [`docs/ARCHITECTURE_ET_COUTS.md`](docs/ARCHITECTURE_ET_COUTS.md).

## Structure du dépôt

```text
data/raw/         # Données fictives brutes (référentiels, devis, poses, compta, factures JPG, notes)
data/okf/         # Fiches de gouvernance OKF (Markdown + YAML) compilées dans le graphe
backend/app/      # ETL, modèles SQL, graphe OKF, moteur déterministe, agent ADK, PDF, Airtable, FastAPI
backend/tests/    # 12+ cas pièges RGE/Multi-TVA/ETL + tests API
frontend/         # Squelette React + TypeScript + Tailwind aligné charte v2 (#FAF9F6 / #222221 / #F26100)
```

## Limites connues (V1)

- Les cotes spéciales hors grille standard (ex. fenêtre cintrée) bloquent le chiffrage automatique et exigent une saisie manuelle fournisseur par le commercial.
- Connexion à une instance Neo4j réelle non couverte par les tests automatiques (faux driver) : à vérifier en conditions réelles.
- Hypothèses de trajet (45 min, 0,65 €/km, 12,50 € par poseur et par jour, 2 €/h de panier repas, 7 h par jour et par poseur, barème de villes) fournies par l'équipe, absentes de la feuille de règles, à valider avec Bruno.
- Non modélisés : location de nacelle ou d'échafaudage, supplément énergie, remise commerciale, dérive des factures fournisseurs, condition Sw >= 0,3 de RGE-FEN-01.
- Sans `AIRTABLE_API_KEY`, la synchronisation Airtable fonctionne en mode `dry_run` (aperçu JSON structuré).
- Sans `OPENROUTESERVICE_API_KEY`, le temps de trajet depuis Le Lion-d'Angers s'appuie sur le barème communal Maine-et-Loire intégré (surchargeable manuellement).