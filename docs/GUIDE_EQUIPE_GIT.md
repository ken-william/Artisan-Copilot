# Guide de Collaboration Équipe — Artisan-Copilot

## 1. Règles Git (Zéro conflit, zéro commit sur `main`)
1. **`main` est protégée** : ne jamais commiter dessus avant la PR finale de soutenance (`develop → main`).
2. **`develop` est la branche d'intégration** : chaque merge sur `develop` lance les tests CI et **redéploie automatiquement le site** sur GitHub Pages.
3. **1 Issue = 1 Branche depuis `develop` → Pull Request → Merge vers `develop`** :
   - **Linda** : `feat/issue-2-etl-accueil` (Issue `#2`)
   - **Harald** : `feat/issue-3-neo4j-cypher` (Issue `#3`), `feat/issue-4-moteur-regles` (Issue `#4`)
   - **Théophane** : `#1`, `#5` (API + ADK), `#6` (Squelette Front v2), `#9` (CI/Deploy)

> 💡 **Branche bac à sable (`sandbox/poc-complet`)** : une implémentation complète de référence (ETL 5 sources, graphe NetworkX, 12 tests pièges, PDF, OCR, Airtable) y est sauvegardée si vous voulez comparer une approche ou reprendre `#2` rapidement.

---

## 2. Qui modifie quoi (Zéro chevauchement de fichiers)

| Membre | Issues | Fichiers dédiés (Backend) | Fichiers dédiés (Frontend) |
| :--- | :--- | :--- | :--- |
| **Théophane** | `#1`, `#5`, `#6`, `#9` | `app/contracts.py`, `app/agent/adk_agent.py`, `app/api/main.py` | `src/App.tsx`, `src/lib/api.ts`, `src/components/*` |
| **Linda** | `#2` | `app/db/models.py`, `app/etl/ingest.py` (`DataRepository`) | `src/pages/HomePage.tsx` |
| **Harald** | `#3`, `#4` | `app/graph/neo4j_provider.py` (`KnowledgeGraphProvider`), `app/engine/pricing.py` (`PricingEngine`), `tests/test_business_rules.py` | `src/pages/RulesPage.tsx` |
| **Suite (après socle)** | `#7`, `#8` | Extensions API si besoin | `src/pages/QuotesPage.tsx`, `src/pages/InvoicesPage.tsx` |

---

## 3. Commandes locales rapides

```bash
# 1. Partir d'une branche propre
git checkout develop && git pull origin develop
git checkout -b feat/issue-<N>-mon-sujet

# 2. Backend (Python 3.12)
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# Optionnel pour Harald (#3) : pip install neo4j
uvicorn app.api.main:app --reload --port 8000
pytest tests -v

# 3. Frontend (Node 22)
cd frontend
npm ci && npm run dev   # http://localhost:5173 (proxy automatique vers :8000)
```
