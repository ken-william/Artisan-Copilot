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

- **Socle V1 retenu (Option 1 — 0 à 3 €/mois)** : `FastAPI` + `Google ADK` (`5 FunctionTools` métier, sans RAG vectoriel) + `SQLAlchemy` (SQLite local / PostgreSQL Supabase) + `Graphe OKF` (`NetworkX` + export `Cypher` Neo4j) + `PDF 3 pages` + sync `Airtable` optionnelle.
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
- Sans `AIRTABLE_API_KEY`, la synchronisation Airtable fonctionne en mode `dry_run` (aperçu JSON structuré).
- Sans `OPENROUTESERVICE_API_KEY`, le temps de trajet depuis Le Lion-d'Angers s'appuie sur le barème communal Maine-et-Loire intégré (surchargeable manuellement).