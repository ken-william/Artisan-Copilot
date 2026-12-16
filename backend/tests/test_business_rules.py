from __future__ import annotations

import pytest
from sqlalchemy import func, select

from app.db.models import (
    AccountingEntry,
    Anomaly,
    Installation,
    Product,
    Quote,
    SupplierInvoice,
    SupplierInvoiceLine,
)
from app.db.session import SessionLocal
from app.engine.pricing import QuoteCalculationRequest, QuoteLineInput, calculate_quote
from app.etl.ingest import run_etl
from app.graph.okf_graph import CORE_CONCEPTS, ArtisanKnowledgeGraph


@pytest.fixture(scope="module")
def db_and_graph():
    with SessionLocal() as db:
        summary = run_etl(db, reset=True)
        graph = ArtisanKnowledgeGraph()
        graph.load(db)
        yield db, graph, summary


def test_01_baie_uw_140_rge_5_5(db_and_graph):
    _, graph, _ = db_and_graph
    res = graph.resolve_rge_tva("KL-BAIE-ALU-02", building_over_2y=True)
    assert res["rule_code"] == "RGE-BAIE-02"
    assert res["tva_rate"] == 5.5
    assert res["eligible_rge"] is True
    assert "data/okf/" in res["okf_source"]


def test_02_fenetre_uw_140_fails_rge_to_10(db_and_graph):
    _, graph, _ = db_and_graph
    res = graph.resolve_rge_tva("KL-FEN-ALU-01", building_over_2y=True, custom_uw=1.40)
    assert res["rule_code"] == "TVA-RENO-STD-05"
    assert res["tva_rate"] == 10.0
    assert res["eligible_rge"] is False


def test_03_volet_delta_r_boundary_022_vs_025(db_and_graph):
    _, graph, _ = db_and_graph
    res_somfy = graph.resolve_rge_tva("VR-ELEC-SOMFY-09", building_over_2y=True)
    assert res_somfy["rule_code"] == "RGE-VOLET-04"
    assert res_somfy["tva_rate"] == 5.5

    # Exact 0.22 boundary on VR-SOLAIRE-BUB-08 (RGE-VOLET-04 requires > 0.22)
    res_bub = graph.resolve_rge_tva("VR-SOLAIRE-BUB-08", building_over_2y=True)
    assert res_bub["rule_code"] == "TVA-RENO-STD-05"
    assert res_bub["tva_rate"] == 10.0
    assert any("strictement > 0,22" in w for w in res_bub["warnings"])


def test_04_agencement_dressing_always_20_even_old_home(db_and_graph):
    _, graph, _ = db_and_graph
    res = graph.resolve_rge_tva("AGENC-DRESSING-10", building_over_2y=True)
    assert res["rule_code"] == "TVA-NEUF-AGENC-06"
    assert res["tva_rate"] == 20.0


def test_05_sci_tilleuls_mixed_multi_tva(db_and_graph):
    db, graph, _ = db_and_graph
    req = QuoteCalculationRequest(
        client_name="SCI Les Tilleuls",
        city="Les Ponts-de-Cé",
        building_over_2y=True,
        lines=[
            QuoteLineInput(ref_product="KL-FEN-ALU-01", designation="Fenêtres logements", quantity=10, is_commercial_local=False),
            QuoteLineInput(ref_product="KL-PORTE-ALU-03", designation="Portes d'entrée logements", quantity=5, is_commercial_local=False),
            QuoteLineInput(ref_product="KL-FEN-ALU-01", designation="Fenêtres local commercial RDC", quantity=2, is_commercial_local=True),
        ],
    )
    res = calculate_quote(req, db, graph)
    rates = {b.tva_rate: b for b in res.tva_buckets}
    assert set(rates.keys()) == {5.5, 20.0}
    assert round(sum(b.base_ht for b in res.tva_buckets), 2) == res.total_ht
    assert round(res.total_ht + res.total_tva, 2) == res.total_ttc


def test_06_millet_expired_agreement_alert(db_and_graph):
    db, graph, _ = db_and_graph
    req = QuoteCalculationRequest(
        client_name="M. Rouxel",
        city="Avrillé",
        building_over_2y=True,
        lines=[QuoteLineInput(ref_product="BOIS-FEN-MELEZE-13", designation="Fenêtre Mélèze Millet", quantity=2)],
    )
    res = calculate_quote(req, db, graph)
    assert "EXPIRÉ" in res.lines[0].agreement_status
    assert any("expiré" in w.lower() for w in res.warnings)


def test_07_floor_access_total_removal_hyper_centre(db_and_graph):
    db, graph, _ = db_and_graph
    req = QuoteCalculationRequest(
        client_name="Mme Pasquier",
        city="Angers",
        building_over_2y=True,
        depose_totale=True,
        etage=3,
        sans_ascenseur=True,
        hyper_centre=True,
        lines=[QuoteLineInput(ref_product="PVC-FEN-CONF-04", designation="Fenêtre PVC 2V", quantity=4)],
    )
    res = calculate_quote(req, db, graph)
    # 4 * 2.0h = 8.0h base. Pose = 8 * (1 + 0.15 + 0.10) = 10.0h; Depose = 8 * 0.25 = 2.0h; Total = 12.0h
    assert res.pose_hours == 10.0
    assert res.depose_hours == 2.0
    assert res.total_hours == 12.0
    assert res.labor_ht == 660.0


def test_08_travel_threshold_45_min_angers_vs_cholet(db_and_graph):
    db, graph, _ = db_and_graph
    line = QuoteLineInput(ref_product="KL-FEN-ALU-01", designation="Fenêtre Alu", quantity=2)

    res_angers = calculate_quote(
        QuoteCalculationRequest(client_name="Test Angers", city="Angers", building_over_2y=True, lines=[line]),
        db,
        graph,
    )
    assert res_angers.travel_minutes == 22
    assert res_angers.travel_ht == 0.0

    res_cholet = calculate_quote(
        QuoteCalculationRequest(client_name="Test Cholet", city="Cholet", building_over_2y=True, nb_poseurs=2, lines=[line]),
        db,
        graph,
    )
    assert res_cholet.travel_minutes == 62
    # 1 day, 74 km * 2 * 0.65 + 2 * 1 * 12.50 = 96.2 + 25.0 = 121.20
    assert res_cholet.travel_ht == 121.20


def test_09_custom_cintree_and_unknown_age_blocking(db_and_graph):
    db, graph, _ = db_and_graph
    req = QuoteCalculationRequest(
        client_name="Mme Pasquier",
        city="Angers",
        building_over_2y=None,
        lines=[
            QuoteLineInput(ref_product=None, designation="Fenêtre PVC 2V cintrée sur-mesure", quantity=1),
        ],
    )
    res = calculate_quote(req, db, graph)
    assert res.requires_human_validation is True
    assert len(res.blocking_alerts) >= 2
    assert any("hors grille" in a.lower() for a in res.blocking_alerts)
    assert any("âge du logement" in a.lower() for a in res.blocking_alerts)


def test_10_note_01_gaudin_multi_supplier_and_dims_alert(db_and_graph):
    db, graph, _ = db_and_graph
    req = QuoteCalculationRequest(
        client_name="M. et Mme Gaudin",
        city="Les Ponts-de-Cé",
        building_over_2y=True,
        depose_totale=True,
        lines=[
            QuoteLineInput(ref_product="KL-BAIE-ALU-02", designation="Baie alu 240 RAL 7016", dimensions="240 x 210 cm", quantity=1),
            QuoteLineInput(ref_product="PVC-FEN-CONF-04", designation="Fenêtre cuisine PVC 2V", dimensions="115 x 125 cm", quantity=1),
            QuoteLineInput(ref_product="VR-ELEC-SOMFY-09", designation="Volet roulant Somfy", quantity=3),
        ],
    )
    res = calculate_quote(req, db, graph)
    suppliers = {l.supplier for l in res.lines}
    assert len(suppliers) == 3
    assert any("métré définitif" in w.lower() for w in res.warnings)
    assert res.gross_margin_eur > 0


def test_11_etl_anomalies_exact_audit_counts(db_and_graph):
    db, _, summary = db_and_graph
    assert summary["products"] == 14
    assert summary["rules"] == 9
    assert summary["agreements"] == 5
    assert summary["invoices"] == 6

    exact_dups = db.scalar(select(func.count(Quote.id)).where(Quote.is_duplicate.is_(True)))
    assert exact_dups == 3

    overruns = db.scalar(select(func.count(Installation.id)).where(Installation.overrun_hours > 0))
    assert overruns == 42

    avoir_debit = db.scalar(
        select(func.count(AccountingEntry.id)).where(AccountingEntry.anomaly_flag == "avoir_au_debit")
    )
    bank_both = db.scalar(
        select(func.count(AccountingEntry.id)).where(AccountingEntry.anomaly_flag == "debit_credit_simultan")
    )
    assert avoir_debit == 28
    assert bank_both == 10

    drifts = db.scalar(
        select(func.count(SupplierInvoiceLine.id)).where(
            (SupplierInvoiceLine.drift_pct > 1.0) | (SupplierInvoiceLine.drift_pct < -1.0)
        )
    )
    assert drifts == 17

    pdf_anoms = db.scalar(
        select(func.count(Anomaly.id)).where(Anomaly.category == "conformite_devis_pdf")
    )
    assert pdf_anoms == 3


def test_12_dynamic_okf_governance_and_cypher_concepts(db_and_graph):
    db, graph, _ = db_and_graph
    cypher = graph.export_cypher()
    graph_json = graph.to_json()
    for concept in CORE_CONCEPTS:
        assert concept in graph_json["stats"]["concepts"], f"Missing concept {concept}"
        assert f":{concept} " in cypher

    updated = graph.upsert_product_okf(
        db,
        {
            "ref_product": "KL-FEN-ALU-01",
            "category": "Fenêtres Alu",
            "supplier": "K-Line",
            "designation": "Fenêtre 2 vantaux ouvrant caché KL-AIR",
            "purchase_price_ht": 430.0,
            "margin_coeff": 1.45,
            "sale_price_ht": 623.5,
            "uw_or_delta_r": 1.30,
        },
    )
    assert updated["sale_price_ht"] == 623.5
    assert graph.products["KL-FEN-ALU-01"]["purchase_price_ht"] == 430.0
    # Restore original baseline so subsequent tests stay deterministic
    graph.upsert_product_okf(
        db,
        {
            "ref_product": "KL-FEN-ALU-01",
            "category": "Fenêtres Alu",
            "supplier": "K-Line",
            "designation": "Fenêtre 2 vantaux ouvrant caché KL-AIR",
            "purchase_price_ht": 420.0,
            "margin_coeff": 1.45,
            "sale_price_ht": 609.0,
            "uw_or_delta_r": 1.30,
        },
    )
