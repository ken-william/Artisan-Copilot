from __future__ import annotations

from app.contracts import QuoteCalculationRequest, QuoteLineInput
from app.engine.pricing import StarterPricingEngine
from app.etl.ingest import StarterDataRepository
from app.graph.neo4j_provider import OkfGraphProvider


def test_okf_bundle_loads_and_generates_cypher():
    graph = OkfGraphProvider()
    graph.load()

    products = graph.list_products()
    rules = graph.list_rules()
    agreements = graph.list_agreements()

    assert len(products) == 14
    assert len(rules) == 9
    assert len(agreements) == 5

    cypher = graph.export_cypher()
    assert "MERGE (p:Produit" in cypher
    assert "MERGE (r:RegleRGE" in cypher
    assert "MERGE (a:AccordCadre" in cypher


def test_starter_contracts_work_together():
    repo = StarterDataRepository()
    kpis = repo.get_kpis()
    assert kpis.devis_total == 98
    assert len(repo.list_alerts()) >= 4

    graph = OkfGraphProvider()
    graph.load()
    res_baie = graph.resolve_rge_tva("KL-BAIE-ALU-02", building_over_2y=True)
    assert res_baie.rule_code == "RGE-BAIE-02"
    assert res_baie.tva_rate == 5.5

    millet = graph.check_supplier_agreement("Millet Portes & Fenêtres")
    assert millet.active is False

    engine = StarterPricingEngine()
    quote = engine.calculate_quote(
        QuoteCalculationRequest(
            client_name="M. Gaudin",
            city="Les Ponts-de-Cé",
            building_over_2y=True,
            lines=[QuoteLineInput(ref_product="KL-BAIE-ALU-02", designation="Baie alu", quantity=1)],
        ),
        graph=graph,
    )
    assert quote.total_ttc > quote.total_ht > 0
    assert quote.tva_buckets[0].tva_rate == 5.5
