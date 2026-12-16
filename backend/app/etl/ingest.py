"""Repository de données et pipeline ETL (Issue #2 — Linda).

Ce socle implémente le contrat `DataRepository` avec des données de démarrage cohérentes
pour permettre à l'API (#5), au Frontend (#6) et à l'Agent ADK de fonctionner dès maintenant.

TODO (#2 — Linda) :
1. Lire et nettoyer les 5 sources brutes de `data/raw/` (Excel Devis, Planning Poses, Grand Livre FEC,
   Tarifs perso Bruno, Factures fournisseurs).
2. Charger les tables PostgreSQL/SQLite via SQLAlchemy (`app/db/models.py`).
3. Calculer dynamiquement `get_kpis()` et `list_alerts()` depuis SQL (détection des doublons devis,
   attestations TVA 5,5 % manquantes, dépassements d'heures pose, dérives tarifs factures, avoirs FEC).

Référence complète disponible dans `sandbox/poc-complet` (`backend/app/etl/ingest.py`).
"""
from __future__ import annotations

from typing import Any

from app.contracts import AlertItem, KpiSummary, MonthlyPoint


class StarterDataRepository:
    """Implémentation socle de `DataRepository` en attendant le pipeline SQL complet de Linda (#2)."""

    def get_kpis(self) -> KpiSummary:
        return KpiSummary(
            ca_signe_ht=148250.0,
            ca_facture_compta_ht=124680.0,
            devis_total=98,
            devis_signes=49,
            devis_en_attente=18,
            ca_attente_ht=48400.0,
            taux_signature_pct=50.0,
            pose_heures_prevues=386.0,
            pose_heures_reelles=483.0,
            pose_depassement_heures=97.0,
            pose_chantiers_depasses=42,
            marge_moyenne_reelle_pct=34.2,
            alertes_actives=6,
            monthly_series=[
                MonthlyPoint(month="Janvier", signe_ht=22400, facture_ht=18900),
                MonthlyPoint(month="Février", signe_ht=25100, facture_ht=21200),
                MonthlyPoint(month="Mars", signe_ht=29800, facture_ht=24600),
                MonthlyPoint(month="Avril", signe_ht=21900, facture_ht=19400),
                MonthlyPoint(month="Mai", signe_ht=26450, facture_ht=22380),
                MonthlyPoint(month="Juin", signe_ht=22600, facture_ht=18200),
            ],
        )

    def list_alerts(self, category: str | None = None, limit: int = 50) -> list[AlertItem]:
        alerts = [
            AlertItem(
                id=1,
                category="TVA & RGE",
                severity="critical",
                title="Attestation TVA 5,5 % manquante · Mme Bertrand-Lemoine",
                detail="Logement > 2 ans déclaré mais attestation Cerfa non jointe au dossier (15 682 € HT).",
                source_ref="Devis B2C",
                metric_value="15 682 €",
            ),
            AlertItem(
                id=2,
                category="Marges & Factures",
                severity="warning",
                title="Hausse tarif fournisseur +9,8 % · Facture FA5369 (MENUIZ'OUEST)",
                detail="FEN-ALU-1V facturée 367,68 € HT vs tarif Bruno 334,80 € HT — marge chute de 38,0 % à 31,9 %.",
                source_ref="Facture FA5369",
                metric_value="+9,8 %",
            ),
            AlertItem(
                id=3,
                category="Fournisseurs",
                severity="warning",
                title="Accord-cadre Millet expiré depuis le 30/06/2026",
                detail="Aucune remise applicable automatiquement — tarification standard ou renégociation requise.",
                source_ref="data/okf/agreements/millet_portes_fen_tres.md",
                metric_value="Expiré",
            ),
            AlertItem(
                id=4,
                category="Chantiers & Poses",
                severity="warning",
                title="+97 h d'écart cumulé sur 42 chantiers de pose",
                detail="Les déposes totales non chiffrées (+25 % temps) et accès difficiles expliquent 74 % des dérives.",
                source_ref="Planning Poses S01–S35",
                metric_value="+97 h",
            ),
            AlertItem(
                id=5,
                category="Comptabilité",
                severity="info",
                title="Doublons & avoirs FEC à rapprocher (export cabinet)",
                detail="Contrôle croisé Grand Livre / tableau devis à finaliser dans le pipeline ETL (#2).",
                source_ref="Grand Livre 2026",
                metric_value="À auditer (#2)",
            ),
        ]
        if category:
            alerts = [a for a in alerts if a.category.lower() == category.lower()]
        return alerts[:limit]

    def list_quotes(self, status: str | None = None, limit: int = 120) -> list[dict[str, Any]]:
        quotes = [
            {
                "id": 1,
                "quote_number": "DEV-2026-0041",
                "quote_date": "2026-06-12",
                "client_name": "M. et Mme Gaudin",
                "city": "Les Ponts-de-Cé",
                "object_summary": "1× Baie alu RAL 7016 + 1× Fenêtre PVC 2V + 3× VR Somfy",
                "total_ht": 4895.0,
                "total_ttc": 5164.23,
                "tva_rate": 5.5,
                "gross_margin_pct": 35.4,
                "status": "envoye",
            },
            {
                "id": 2,
                "quote_number": "DEV-2026-0038",
                "quote_date": "2026-06-08",
                "client_name": "Mme Bertrand-Lemoine",
                "city": "Angers",
                "object_summary": "6× Fenêtre PVC confort + 2× Baies coulissantes alu",
                "total_ht": 15682.0,
                "total_ttc": 16544.51,
                "tva_rate": 5.5,
                "gross_margin_pct": 36.1,
                "status": "relance",
            },
            {
                "id": 3,
                "quote_number": "DEV-2026-0034",
                "quote_date": "2026-05-28",
                "client_name": "SCI Les Tilleuls",
                "city": "Beaucouzé",
                "object_summary": "3× Baie alu logement + 2× Dressing sur-mesure agencement",
                "total_ht": 9410.0,
                "total_ttc": 10722.10,
                "tva_rate": None,
                "gross_margin_pct": 34.8,
                "status": "signe",
            },
            {
                "id": 4,
                "quote_number": "DEV-2026-0029",
                "quote_date": "2026-05-19",
                "client_name": "M. Delacroix",
                "city": "Cholet",
                "object_summary": "4× Fenêtre bois chêne + dépose totale (trajet > 45 min)",
                "total_ht": 6120.0,
                "total_ttc": 6456.60,
                "tva_rate": 5.5,
                "gross_margin_pct": 31.2,
                "status": "signe",
            },
        ]
        if status:
            quotes = [q for q in quotes if q["status"] == status]
        return quotes[:limit]

    def list_installations(self, limit: int = 120) -> list[dict[str, Any]]:
        rows = [
            {
                "id": 1,
                "week": "S24",
                "day_of_week": "Mardi",
                "team": "Équipe A (Kévin & Léo)",
                "client_name": "M. Delacroix",
                "city": "Cholet",
                "work_item": "4× Fenêtre bois chêne (dépose totale)",
                "planned_hours": 14.0,
                "actual_hours": 18.5,
                "overrun_hours": 4.5,
                "note": "Dormant ancien scellé + trajet 62 min",
            },
            {
                "id": 2,
                "week": "S24",
                "day_of_week": "Jeudi",
                "team": "Équipe B (Thomas & Lucas)",
                "client_name": "SCI Les Tilleuls",
                "city": "Beaucouzé",
                "work_item": "3× Baie alu RAL 7016 + 2× Dressing",
                "planned_hours": 16.0,
                "actual_hours": 16.0,
                "overrun_hours": 0.0,
                "note": "Conforme au temps prévu",
            },
            {
                "id": 3,
                "week": "S25",
                "day_of_week": "Lundi",
                "team": "Équipe A (Kévin & Léo)",
                "client_name": "Mme Renaud",
                "city": "Angers (hyper-centre)",
                "work_item": "5× Fenêtre PVC 2V · 3e étage sans ascenseur",
                "planned_hours": 12.0,
                "actual_hours": 15.0,
                "overrun_hours": 3.0,
                "note": "Accès étroit + portage 3 étages non prévu initialement",
            },
        ]
        return rows[:limit]

    def list_invoices(self) -> list[dict[str, Any]]:
        return [
            {
                "invoice_number": "FA5369",
                "supplier": "MENUIZ'OUEST",
                "invoice_date": "2026-04-27",
                "total_ht": 9818.19,
                "total_ttc": 11781.83,
                "payment_note": "voir avoir",
                "max_drift_pct": 9.8,
                "lines": [
                    {
                        "canonical_ref": "FEN-ALU-1V",
                        "designation": "Fenêtre alu 1 vantail",
                        "quantity": 2,
                        "invoiced_pu_ht": 367.68,
                        "bruno_pu_ht": 334.80,
                        "drift_pct": 9.8,
                        "real_margin_pct": 31.9,
                    },
                    {
                        "canonical_ref": "PF-PVC",
                        "designation": "Porte-fenêtre PVC",
                        "quantity": 8,
                        "invoiced_pu_ht": 567.58,
                        "bruno_pu_ht": 551.80,
                        "drift_pct": 2.9,
                        "real_margin_pct": 36.2,
                    },
                ],
            },
            {
                "invoice_number": "2026/5758",
                "supplier": "KPRO Menuiseries",
                "invoice_date": "2026-09-01",
                "total_ht": 7317.10,
                "total_ttc": 8780.52,
                "payment_note": "payé chq 12/03",
                "max_drift_pct": 8.7,
                "lines": [
                    {
                        "canonical_ref": "PF-PVC",
                        "designation": "Porte-fenêtre PVC",
                        "quantity": 7,
                        "invoiced_pu_ht": 600.02,
                        "bruno_pu_ht": 551.80,
                        "drift_pct": 8.7,
                        "real_margin_pct": 32.6,
                    }
                ],
            },
            {
                "invoice_number": "FA9615",
                "supplier": "FENÊTRALU SAS",
                "invoice_date": "2026-09-26",
                "total_ht": 5637.37,
                "total_ttc": 6764.84,
                "payment_note": "voir avoir",
                "max_drift_pct": 3.8,
                "lines": [
                    {
                        "canonical_ref": "PF-PVC",
                        "designation": "Porte-fenêtre PVC",
                        "quantity": 6,
                        "invoiced_pu_ht": 572.65,
                        "bruno_pu_ht": 551.80,
                        "drift_pct": 3.8,
                        "real_margin_pct": 35.6,
                    }
                ],
            },
        ]
