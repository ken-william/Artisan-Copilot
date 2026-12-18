"""Tests pièges du métier (Issues #3 et #4) : chaque test énonce une règle de Bruno et la prouve.

Les dates sont figées (`today`) pour que les alertes d'accord fournisseur ne dépendent pas du jour du test.
"""
from __future__ import annotations

import math
import shutil
from datetime import date
from pathlib import Path

import pytest

from app.config import settings
from app.contracts import QuoteCalculationRequest, QuoteLineInput
from app.engine.pricing import RulesPricingEngine
from app.graph import neo4j_provider as np_
from app.graph.neo4j_provider import (
    Neo4jKnowledgeGraphProvider,
    OkfGraphProvider,
    Q_ELIGIBILITY_RULE,
)

TODAY = date(2026, 11, 1)  # K-Line, Deceuninck... finissent le 31/12 : hors fenêtre d'alerte (30 jours)


@pytest.fixture()
def graph() -> OkfGraphProvider:
    g = OkfGraphProvider(today=TODAY)
    g.load()
    return g


@pytest.fixture()
def engine() -> RulesPricingEngine:
    return RulesPricingEngine()


def line(ref: str | None, qty: int = 1, **kw) -> QuoteLineInput:
    return QuoteLineInput(ref_product=ref, designation=kw.pop("designation", ref or "Ouvrage"), quantity=qty, **kw)


def quote(engine, graph, lines, **kw):
    kw.setdefault("city", "Angers")
    kw.setdefault("building_over_2y", True)
    return engine.calculate_quote(QuoteCalculationRequest(lines=lines, **kw), graph=graph)


# ---------------------------------------------------------------- Graphe : seuils et TVA ----
def test_01_baie_uw_140_est_eligible_seuil_inclus(graph):
    res = graph.resolve_rge_tva("KL-BAIE-ALU-02", building_over_2y=True)
    assert (res.rule_code, res.tva_rate, res.eligible_rge) == ("RGE-BAIE-02", 5.5, True)
    assert "1.4 <= 1.4" in res.proof_chain  # la chaîne de preuve montre la comparaison


def test_02_fenetre_135_hors_seuil_donne_10_pourcent_et_130_reste_a_5_5(graph):
    assert graph.resolve_rge_tva("KL-FEN-ALU-01", True, custom_uw=1.35).tva_rate == 10.0
    assert graph.resolve_rge_tva("KL-FEN-ALU-01", True, custom_uw=1.30).tva_rate == 5.5


def test_03_volet_delta_r_strictement_superieur_a_022(graph):
    ok = graph.resolve_rge_tva("VR-ELEC-SOMFY-09", True)  # DeltaR 0,25
    assert (ok.rule_code, ok.tva_rate) == ("RGE-VOLET-04", 5.5)
    edge = graph.resolve_rge_tva("VR-SOLAIRE-BUB-08", True)  # DeltaR 0,22 pile : PAS éligible
    assert (edge.rule_code, edge.tva_rate) == ("TVA-RENO-STD-05", 10.0)
    assert any("exactement égal au seuil" in w for w in edge.warnings)


def test_04_porte_entree_suit_sa_propre_regle_et_non_celle_des_fenetres(graph):
    res = graph.resolve_rge_tva("KL-PORTE-ALU-03", True)  # Ud 1,10
    assert res.rule_code == "RGE-PORTE-03"
    assert graph.resolve_rge_tva("KL-PORTE-ALU-03", True, custom_uw=1.40).rule_code == "RGE-PORTE-03"
    assert graph.resolve_rge_tva("KL-PORTE-ALU-03", True, custom_uw=1.45).tva_rate == 10.0


def test_05_agencement_et_local_commercial_toujours_a_20_pourcent(graph):
    assert graph.resolve_rge_tva("AGENC-DRESSING-10", building_over_2y=True).tva_rate == 20.0
    assert graph.resolve_rge_tva("KL-FEN-ALU-01", True, is_commercial_local=True).tva_rate == 20.0


def test_06_logement_recent_20_pourcent_et_age_inconnu_10_provisoire(graph):
    assert graph.resolve_rge_tva("KL-FEN-ALU-01", building_over_2y=False).tva_rate == 20.0
    unknown = graph.resolve_rge_tva("KL-FEN-ALU-01", building_over_2y=None)
    assert unknown.tva_rate == 10.0 and unknown.warnings


# ---------------------------------------------------------------- Moteur : devis ----
def test_07_chantier_mixte_deux_taux_jamais_une_tva_moyenne(engine, graph):
    q = quote(engine, graph, [line("KL-FEN-ALU-01"), line("AGENC-DRESSING-10")])
    assert sorted(b.tva_rate for b in q.tva_buckets) == [5.5, 20.0]
    products = {p.id: p for p in graph.list_products()}
    fen, dress = products["KL-FEN-ALU-01"], products["AGENC-DRESSING-10"]
    base_55 = fen.sale_price_ht + fen.install_hours * fen.hourly_rate_ht
    base_20 = dress.sale_price_ht + dress.install_hours * dress.hourly_rate_ht
    buckets = {b.tva_rate: b for b in q.tva_buckets}
    assert buckets[5.5].base_ht == pytest.approx(base_55, abs=0.02)
    assert buckets[20.0].base_ht == pytest.approx(base_20, abs=0.02)
    assert q.total_ttc == pytest.approx(base_55 * 1.055 + base_20 * 1.20, abs=0.03)


def test_08_majorations_de_chantier_lues_dans_le_graphe(engine, graph):
    base = 2.5 * 55.0  # KL-FEN-ALU-01 : 2,5 h à 55 €/h
    assert quote(engine, graph, [line("KL-FEN-ALU-01")]).labor_surcharge_pct == 0.0
    assert quote(engine, graph, [line("KL-FEN-ALU-01")], depose_totale=True).lines[0].labor_ht == pytest.approx(base * 1.25, abs=0.01)
    assert quote(engine, graph, [line("KL-FEN-ALU-01")], etage=2, sans_ascenseur=True).lines[0].labor_ht == pytest.approx(base * 1.15, abs=0.01)
    assert quote(engine, graph, [line("KL-FEN-ALU-01")], etage=1, sans_ascenseur=True).lines[0].labor_ht == pytest.approx(base, abs=0.01)
    assert quote(engine, graph, [line("KL-FEN-ALU-01")], hyper_centre=True).lines[0].labor_ht == pytest.approx(base * 1.10, abs=0.01)
    cumul = quote(engine, graph, [line("KL-FEN-ALU-01")], depose_totale=True, etage=3, sans_ascenseur=True, hyper_centre=True)
    assert cumul.labor_surcharge_pct == pytest.approx(50.0)
    assert cumul.lines[0].labor_ht == pytest.approx(base * 1.50, abs=0.01)
    assert any("MAJ-CHNT-DEPOSE-07" in p for p in cumul.graph_proofs)


def test_09_trajet_offert_jusqu_a_45_minutes_puis_facture(engine, graph):
    near = quote(engine, graph, [line("KL-FEN-ALU-01", 2)], city="Angers")
    assert near.travel_minutes == 22 and near.travel_fee_ht == 0.0 and near.meals_ht == 0.0
    far = quote(engine, graph, [line("KL-FEN-ALU-01", 2)], city="Cholet", nb_poseurs=2)
    assert far.travel_minutes == 62
    assert far.travel_fee_ht == pytest.approx(74 * 2 * 1 * 0.65 + 2 * 1 * 12.5, abs=0.01)  # 1 jour : 121,20
    assert far.meals_ht == pytest.approx((5.0 + 62 * 2 / 60 * 2) * 2.0, abs=0.01)
    assert far.total_ht == pytest.approx(far.supplies_ht + far.labor_ht + far.travel_fee_ht + far.meals_ht, abs=0.02)
    # la frontière : 45 min pile = offert, 46 min = facturé
    assert quote(engine, graph, [line("KL-FEN-ALU-01")], travel_minutes_override=45, travel_km_override=40).travel_fee_ht == 0.0
    assert quote(engine, graph, [line("KL-FEN-ALU-01")], travel_minutes_override=46, travel_km_override=40).travel_fee_ht > 0.0


def test_10_accord_millet_expire_alerte_sans_remise_et_remise_k_line_appliquee(engine, graph):
    millet = quote(engine, graph, [line("BOIS-FEN-MELEZE-13")])
    assert any("expiré" in a for a in millet.alerts)
    products = {p.id: p for p in graph.list_products()}
    m = products["BOIS-FEN-MELEZE-13"]
    assert millet.gross_margin_eur == pytest.approx(m.sale_price_ht - m.purchase_price_ht, abs=0.01)  # pas de remise
    kline = quote(engine, graph, [line("KL-FEN-ALU-01")])
    assert not any("expiré" in a for a in kline.alerts)
    assert kline.gross_margin_eur == pytest.approx(609.0 - 420.0 * 0.92, abs=0.01)  # remise 8 % sur l'achat
    interne = quote(engine, graph, [line("BOIS-FEN-CHENE-06")])
    assert not any("accord" in a.lower() for a in interne.alerts)  # fabrication maison : pas d'accord attendu


def test_11_ouvrage_hors_catalogue_ou_age_inconnu_bloque_et_validation_toujours_requise(engine, graph):
    cintree = quote(engine, graph, [line(None, designation="Fenêtre cintrée")])
    assert cintree.blocking_alerts and cintree.lines[0].line_sale_ht == 0.0
    inconnu = quote(engine, graph, [line("KL-FEN-ALU-01")], building_over_2y=None)
    assert inconnu.blocking_alerts
    ok = quote(engine, graph, [line("KL-FEN-ALU-01")])
    assert ok.blocking_alerts == [] and ok.requires_human_validation is True  # aucun prix sans Bruno


def test_12_les_totaux_sont_coherents(engine, graph):
    q = quote(engine, graph, [line("KL-BAIE-ALU-02", 2), line("AGENC-DRESSING-10")], city="Saumur", depose_totale=True)
    assert sum(b.base_ht for b in q.tva_buckets) == pytest.approx(q.total_ht, abs=0.02)
    assert q.total_ttc == pytest.approx(q.total_ht + sum(b.tva_amount for b in q.tva_buckets), abs=0.02)
    assert q.acompte_30_ttc == pytest.approx(q.total_ttc * 0.30, abs=0.02)
    assert not math.isnan(q.gross_margin_pct)


# ---------------------------------------------------------------- Graphe : fiches, gouvernance, Neo4j ----
def test_13_les_fiches_couvrent_tout_le_referentiel_excel(graph):
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.load_workbook(settings.data_raw_dir / "2-Referentiels-Ateliers-Michel.xlsx", data_only=True)
    assert len(graph.list_products()) == wb["Grille_Tarifs_Fournisseurs"].max_row - 1 == 14
    assert len(graph.list_rules()) == wb["Regles_RGE_2026"].max_row - 1 == 9
    assert len(graph.list_agreements()) == wb["Accords_Fournisseurs"].max_row - 1 == 5


def test_14_modifier_un_seuil_dans_la_fiche_change_la_decision_sans_toucher_au_code(tmp_path):
    okf = tmp_path / "okf"
    shutil.copytree(settings.okf_dir, okf)
    rule = okf / "rules" / "rge-fen-01.md"
    rule.write_text(rule.read_text(encoding="utf-8").replace("perf_threshold: 1.3", "perf_threshold: 1.1"), encoding="utf-8")
    g = OkfGraphProvider(okf_dir=okf, today=TODAY)
    g.load()
    assert g.resolve_rge_tva("KL-FEN-ALU-01", True).tva_rate == 10.0  # Uw 1,30 > 1,10 : n'est plus RGE


def test_15_export_cypher_complet_et_reproductible(graph):
    cypher = graph.export_cypher()
    assert cypher == graph.export_cypher()
    assert cypher.count("MERGE (p:Produit") == 14
    assert cypher.count("MERGE (r:RegleRGE") == 9
    assert cypher.count("MERGE (a:AccordCadre") == 5
    assert "S_APPLIQUE_A" in cypher and "CREATE CONSTRAINT" in cypher
    assert "'Portes d\\'entrée'" in cypher  # apostrophes échappées


class FakeResult:
    def __init__(self, rows):
        self._rows = rows

    def consume(self):
        return None

    def data(self):
        return self._rows


class FakeSession:
    def __init__(self, driver):
        self.driver = driver

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def run(self, cypher, params=None):
        self.driver.calls.append((cypher, dict(params or {})))
        if self.driver.broken_after is not None and len(self.driver.calls) > self.driver.broken_after:
            raise ConnectionError("réseau coupé")
        if cypher == Q_ELIGIBILITY_RULE:
            return FakeResult(self.driver.eligibility_rows)
        return FakeResult([])


class FakeDriver:
    def __init__(self, eligibility_rows=None, broken_after=None):
        self.calls: list[tuple[str, dict]] = []
        self.eligibility_rows = eligibility_rows if eligibility_rows is not None else []
        self.broken_after = broken_after

    def verify_connectivity(self):
        return None

    def session(self):
        return FakeSession(self)


def neo4j_graph(monkeypatch, driver, password="secret-test"):
    monkeypatch.setattr(settings, "neo4j_password", password)
    g = Neo4jKnowledgeGraphProvider(today=TODAY, driver_factory=lambda uri, auth: driver)
    g.load()
    return g


def test_16_neo4j_charge_les_fiches_puis_decide_en_cypher(monkeypatch):
    driver = FakeDriver(eligibility_rows=[{"id": "RGE-BAIE-02"}])
    g = neo4j_graph(monkeypatch, driver)
    assert g.backend == "neo4j"
    loaded = [c for c, _ in driver.calls]
    assert sum(1 for c in loaded if c.startswith("MERGE (p:Produit")) == 14
    assert sum(1 for c in loaded if c.startswith("CREATE CONSTRAINT")) == len(np_.CONSTRAINTS)
    res = g.resolve_rge_tva("KL-BAIE-ALU-02", True)
    assert res.rule_code == "RGE-BAIE-02"
    cypher, params = driver.calls[-1]
    assert cypher == Q_ELIGIBILITY_RULE and params == {"category": "Baies Vitrées", "perf": 1.4}
    # le graphe fait foi : s'il ne trouve aucune règle, la TVA est celle du taux intermédiaire
    driver.eligibility_rows = []
    assert g.resolve_rge_tva("KL-BAIE-ALU-02", True).rule_code == "TVA-RENO-STD-05"


def test_17_sans_mot_de_passe_ou_si_neo4j_tombe_on_retombe_sur_les_fiches(monkeypatch):
    sans = neo4j_graph(monkeypatch, FakeDriver(), password="")
    assert sans.backend == "okf-markdown"
    assert sans.resolve_rge_tva("KL-BAIE-ALU-02", True).rule_code == "RGE-BAIE-02"
    en_panne = neo4j_graph(monkeypatch, FakeDriver(broken_after=0))
    assert "indisponible" in en_panne.backend and en_panne.last_error == "ConnectionError"
    assert en_panne.resolve_rge_tva("KL-BAIE-ALU-02", True).rule_code == "RGE-BAIE-02"
    assert "secret-test" not in str(en_panne.last_error)
