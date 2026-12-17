# Architecture, Choix Techniques & Projection des Coûts

## 1. Synthèse : 3 architectures explorées → 2 retenues → Option 1 prioritaire

| Option | Stack (Zéro RAG Vectoriel) | Complexité & Stabilité | Coût PME (~450 appels/mois) | Statut |
| :--- | :--- | :--- | :--- | :--- |
| **Option 1 (V1 Prioritaire)** | `FastAPI` + `Google ADK` (`5 FunctionTools`) + `SQLite / Supabase Postgres` + `Graphe OKF (Neo4j + Cypher / repli mémoire)` + connecteur `Airtable` | **Faible · Très stable (3+ ans)** — SQL & Python standards, zéro setup IAM GCP | **0 €** (démo)<br>**1–3 €/mois** (prod Gemini Flash) | **Livrée en V1** |
| **Option 2 (Évolution Phase 2)** | `FastAPI` + `Google ADK` + `BigQuery / Cloud SQL` + `Conversational Analytics API` (`geminidataanalytics`) + `ObjectRef` multimodal + `McpToolset` | **Élevée** — exige projet GCP, facturation, rôles IAM et pipeline ETL BigQuery | **0 €** jusqu'au 31/12/2026<br>**~16–30 €/mois** dès janv. 2027 (`3 $/20 $` par M tokens) | **Roadmap Phase 2** |
| **Option 3 (Écartée en base)** | `Airtable` pur (*Prodevis simulé*) via `Airtable MCP` / REST | **Moyenne** — limite API `5 req/s`, pas de jointures SQL ni de graphe multi-sauts | ~20 €/siège Airtable | **Connecteur CRM externe activable** |

### Pourquoi zéro RAG vectoriel et pourquoi pas de MCP en V1 ?
- **Zéro RAG vectoriel** : sur des seuils exacts (`Uw ≤ 1,30` fenêtre vs `≤ 1,40` baie, `ΔR > 0,22` volet, remise `-8 %`), une recherche vectorielle risque la confusion. Le **Graphe OKF** garantit une résolution exacte avec citation de la règle et de l'article CGI.
- **Position sur MCP** : en **V1**, nos 5 outils métier tournent dans le même process Python que Google ADK via `FunctionTool` (0 ms de latence réseau, 0 surcoût). `McpToolset` prend tout son sens en **Phase 2** pour fédérer BigQuery / Conversational Analytics API ou des sources SaaS externes.
- **Note sur l'historique technique** : un premier prototype en mémoire utilisait `NetworkX` (`sandbox/poc-complet`) ; le socle final sur `develop`/`main` le remplace par [`Neo4jKnowledgeGraphProvider`](../backend/app/graph/neo4j_provider.py) avec requêtes Cypher natives, repli déterministe sans base Neo4j et écriture directe dans `data/okf/` via l'interface **Éditer & gouverner**.

## 2. Hypothèse de volumétrie & coût mensuel (PME 20 personnes)
- Volume mensuel estimé : **100 devis** + **300 questions analytiques** + **50 factures scannées** = **~450 appels/mois** (~0,35 M tokens de sortie/mois).
- **Option 1** : `< 3 €/mois` (API Gemini Flash) + `0 €` hébergement palier gratuit (Render + Vercel + GitHub Pages / Supabase).
- **Option 2** (dès janv. 2027) : ~0,35 M tokens sortie × `20 $/M` + entrées `3 $/M` ≈ **16–30 €/mois** (compute BigQuery `0 €` sous 1 To/mois).

## 3. Protocole de preuves & comparatif de performance

| Critère mesuré | Bruno manuel (avant) | Prototype n8n CMO5 | Artisan-Copilot (V1) |
| :--- | :---: | :---: | :---: |
| **Temps par devis** | ~75 min (jusqu'à 4–5 h multi-lots) | ~10 min (4 outils éclatés) | **< 90 s** (1 écran Split-View) |
| **Multi-fournisseurs / Multi-TVA par ligne** | Manuel (tableurs) | Non (global au dossier) | **Oui, natif par ligne** |
| **Gouvernance règles RGE & accords** | Tête de Bruno + prompt 2 200 car. | JS figé dans n8n | **Fiches OKF + Éditeur graphique + Neo4j** |
| **Détection anomalies (compta, poses, factures)** | Aucune | Aucune | **28 alertes calculées automatiquement au chargement** |
