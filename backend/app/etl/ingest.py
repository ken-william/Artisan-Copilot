"""ETL SQL du jeu fictif et implémentation du contrat DataRepository (#2)."""
from pathlib import Path
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.contracts import AlertItem, KpiSummary, MonthlyPoint
from app.db.models import Base, Quote, Installation, AccountingEntry, BrunoTariff, SupplierInvoice, SupplierInvoiceLine, Anomaly
from app.etl.clean import clean, PENDING
from app.etl.demo import StarterDataRepository

MODELS = {
    "quotes": Quote, "installations": Installation, "accounting_entries": AccountingEntry,
    "bruno_tariffs": BrunoTariff, "supplier_invoices": SupplierInvoice,
    "supplier_invoice_lines": SupplierInvoiceLine, "anomalies": Anomaly,
}
MONTHS = ["Janvier","Février","Mars","Avril","Mai","Juin","Juillet","Août","Septembre","Octobre","Novembre","Décembre"]

def row_dict(row):
    return {col.name:getattr(row,col.name) for col in row.__table__.columns}

class SqlDataRepository:
    """Snapshot SQL isolé, recréé au démarrage depuis les sources versionnées.

    SQLite en mémoire : pas de fichiers privés, de migration destructrice ni de
    dépendance à un serveur externe. Les requêtes API utilisent toutes SQL.
    """
    def __init__(self, raw: Path = settings.data_raw_dir):
        records = clean(raw)
        self.engine = create_engine("sqlite://", poolclass=StaticPool,
                                     connect_args={"check_same_thread":False})
        Base.metadata.create_all(self.engine)
        with Session(self.engine) as db, db.begin():
            for name, model in MODELS.items():
                db.add_all(model(**record) for record in records[name])
                db.flush()

    def get_kpis(self):
        with Session(self.engine) as db:
            def scalar(stmt):
                return db.scalar(stmt) or 0
            def sum_quotes(*conditions):
                return round(scalar(select(func.sum(Quote.total_ht)).where(*conditions)),2)
            total = scalar(select(func.count(Quote.id)))
            signed = scalar(select(func.count(Quote.id)).where(Quote.status=="signe"))
            pending = scalar(select(func.count(Quote.id)).where(Quote.status.in_(PENDING)))
            completed = Installation.actual_hours.is_not(None)
            planned = scalar(select(func.sum(Installation.planned_hours)).where(completed))
            actual = scalar(select(func.sum(Installation.actual_hours)).where(completed))
            revenue = AccountingEntry.credit - AccountingEntry.debit
            sales = AccountingEntry.account_num=="706000"
            invoiced = scalar(select(func.sum(revenue)).where(sales))
            monthly = []
            for i, month in enumerate(MONTHS,1):
                prefix = f"2026-{i:02d}%"
                qmonth = Quote.quote_date.like(prefix)
                amonth = AccountingEntry.entry_date.like(prefix)
                monthly.append(MonthlyPoint(month=month, signe_ht=sum_quotes(qmonth, Quote.status=="signe"),
                    facture_ht=round(scalar(select(func.sum(revenue)).where(sales, amonth)),2),
                    previsionnel_ht=sum_quotes(qmonth,Quote.status.in_(PENDING))))
            # Estimation de marge produit : moyenne des taux par ligne rapprochée,
            # pas la marge nette de l'atelier (coûts de pose non disponibles).
            margin = db.scalar(select(func.avg(SupplierInvoiceLine.real_margin_pct)))
            return KpiSummary(ca_signe_ht=sum_quotes(Quote.status=="signe"),
                ca_facture_compta_ht=round(invoiced,2), devis_total=total, devis_signes=signed,
                devis_en_attente=pending, ca_attente_ht=sum_quotes(Quote.status.in_(PENDING)),
                taux_signature_pct=round(signed/total*100,1) if total else 0,
                pose_heures_prevues=planned, pose_heures_reelles=actual,
                pose_depassement_heures=round(actual-planned,2),
                pose_chantiers_depasses=scalar(select(func.count(Installation.id)).where(Installation.overrun_hours>0)),
                marge_moyenne_reelle_pct=round(margin,1) if margin is not None else 0,
                alertes_actives=scalar(select(func.count(Anomaly.id))), monthly_series=monthly,
                data_source="sql")

    def list_alerts(self, category=None, limit=50):
        with Session(self.engine) as db:
            query = select(Anomaly)
            if category:
                query = query.where(func.lower(Anomaly.category)==category.lower())
            from sqlalchemy import case
            query = query.order_by(case((Anomaly.severity=="critical",0),(Anomaly.severity=="warning",1),else_=2), Anomaly.id)
            return [AlertItem(**row_dict(r)) for r in db.scalars(query.limit(limit))]

    def list_quotes(self, status=None, limit=120):
        with Session(self.engine) as db:
            query = select(Quote)
            if status:
                query = query.where(Quote.status==status)
            return [row_dict(r) for r in db.scalars(query.order_by(Quote.quote_date.desc(),Quote.id).limit(limit))]

    def list_installations(self, limit=120):
        with Session(self.engine) as db:
            return [row_dict(r) for r in db.scalars(select(Installation).order_by(Installation.id).limit(limit))]

    def list_invoices(self):
        with Session(self.engine) as db:
            result = []
            for invoice in db.scalars(select(SupplierInvoice).order_by(SupplierInvoice.invoice_date)):
                lines = [row_dict(r) for r in db.scalars(select(SupplierInvoiceLine)
                        .where(SupplierInvoiceLine.invoice_number==invoice.invoice_number).order_by(SupplierInvoiceLine.id))]
                result.append({**row_dict(invoice), "lines":lines,
                    "max_drift_pct":max((r["drift_pct"] for r in lines if r["drift_pct"] is not None),default=0)})
            return result

def create_data_repository(raw: Path = settings.data_raw_dir):
    # Fallback explicite seulement si le corpus n'est pas installé. Un fichier
    # présent mais invalide doit échouer plutôt que masquer les erreurs ETL.
    if not raw.exists() or not any(raw.iterdir()):
        return StarterDataRepository()
    return SqlDataRepository(raw)

if __name__ == "__main__":
    repo = create_data_repository()
    print(repo.get_kpis().model_dump_json(indent=2))
