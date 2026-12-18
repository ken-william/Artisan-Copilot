# Guide de Collaboration Équipe — Artisan-Copilot

## 1. Règles Git (Zéro conflit, zéro commit sur `main`)
1. **`main` est protégée** : tout le développement passe par des Pull Requests vers `develop`, puis la PR finale `develop → main` pour la livraison.
2. **CI & Déploiements automatiques depuis `develop`** :
   - Chaque PR vérifie automatiquement **Pytest (30 tests)** et le **double build React/Vite** (`.github/workflows/ci-checks.yml`).
   - Chaque merge sur `develop` redéploie automatiquement le **Frontend Vercel** (`https://artisan-copilot.vercel.app/`), **GitHub Pages** (`https://ken-william.github.io/Artisan-Copilot/`) et l'**API Render** (`https://artisan-copilot-api.onrender.com`).
3. **1 Issue = 1 Branche depuis `develop` → Pull Request → Merge vers `develop`** :
   - **Linda (`#2`)** : `feat/issue-2-data-dashboard` — ETL 5 sources, SQLite/SQL, KPIs, page Accueil.
   - **Harald (`#3`, `#4`)** : `feat/issue-3-neo4j-cypher`, `feat/issue-4-moteur-regles` — Neo4j/Cypher, 28 fiches OKF, moteur déterministe et tests pièges.
   - **Théophane (`#1`, `#5`, `#6`, `#7`, `#8`, `#9` + gouvernance/Airtable)** : structure, API FastAPI, Google ADK, 6 écrans front, éditeur OKF, connecteur Airtable & déploiement.

> 💡 **Branche bac à sable (`sandbox/poc-complet`)** : conservée en archive de référence (contient les premiers prototypes PDF serveur 3 pages, OCR tesseract brut et graphe NetworkX).

---

## 2. Répartition des modules

| Membre | Périmètre (Issues) | Modules Backend | Modules Frontend |
| :--- | :--- | :--- | :--- |
| **Théophane** | `#1`, `#5`, `#6`, `#7`, `#8`, `#9` + gouvernance/Airtable | `app/contracts.py`, `app/agent/adk_agent.py`, `app/api/main.py`, `app/graph/okf_writer.py`, `app/services/*` | `src/App.tsx`, `src/lib/api.ts`, `src/components/*`, `QuotesPage.tsx`, `InvoicesPage.tsx`, `SettingsPage.tsx` |
| **Linda** | `#2` | `app/db/models.py`, `app/etl/ingest.py` (`SqlDataRepository`) | `src/pages/HomePage.tsx` |
| **Harald** | `#3`, `#4` | `app/graph/neo4j_provider.py`, `app/engine/pricing.py`, `tests/test_business_rules.py` | `src/pages/RulesPage.tsx` (socle + simulateur/Cypher) |

---

## 3. Commandes locales rapides

```bash
# 1. Partir d'une branche propre
git checkout develop && git pull origin develop
git checkout -b feat/mon-sujet

# 2. Backend (Python 3.12)
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# Optionnel pour Neo4j distant : pip install neo4j
uvicorn app.api.main:app --reload --port 8000
pytest tests -v

# 3. Frontend (Node 22)
cd frontend
npm ci && npm run dev   # http://localhost:5173 (proxy automatique vers :8000)
```
