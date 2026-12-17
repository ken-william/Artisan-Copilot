from pathlib import Path
import pytest
from app.config import settings
from app.etl.clean import clean, date_iso, number
from app.etl.ingest import SqlDataRepository, create_data_repository

def test_normalization():
    assert number("16 845€") == 16845
    assert number("5,5 RGE") == 5.5
    assert date_iso("11/10") == "2026-10-11"
    assert date_iso("20261022") == "2026-10-22"

def test_fallback_is_explicit(tmp_path):
    assert create_data_repository(tmp_path).get_kpis().data_source == "demo"

@pytest.mark.skipif(not settings.data_raw_dir.exists(), reason="Corpus absent")
def test_real_data():
    tables = clean(settings.data_raw_dir)
    assert len(tables["quotes"]) == 95
    assert len({q["quote_number"] for q in tables["quotes"]}) == 95
    assert len(tables["installations"]) == 109
    assert len(tables["accounting_entries"]) == 219
    assert len(tables["bruno_tariffs"]) == 8
    assert len(tables["supplier_invoices"]) == 6
    assert len(tables["supplier_invoice_lines"]) == 19
    assert len(tables["anomalies"]) == 28
    repo = SqlDataRepository(settings.data_raw_dir)
    kpi = repo.get_kpis()
    assert kpi.data_source == "sql"
    assert kpi.devis_total == 95
    assert kpi.devis_signes == 30
    assert kpi.pose_heures_prevues == 908
    assert kpi.pose_heures_reelles == 1005
    assert kpi.pose_depassement_heures == 97
    assert kpi.pose_chantiers_depasses == 42
    assert kpi.alertes_actives == 28
    assert len(repo.list_alerts()) == 28
    assert len(repo.list_alerts(category="Marges & Factures")) == 17
    assert len(repo.list_quotes(status="signe")) == 30
    assert len(repo.list_installations()) == 109
    assert len(repo.list_invoices()) == 6
    assert len(kpi.monthly_series) == 12
    assert sum(m.signe_ht for m in kpi.monthly_series) == pytest.approx(kpi.ca_signe_ht)
    assert sum(m.facture_ht for m in kpi.monthly_series) == pytest.approx(kpi.ca_facture_compta_ht)
    assert sum(m.previsionnel_ht for m in kpi.monthly_series) == pytest.approx(kpi.ca_attente_ht)
