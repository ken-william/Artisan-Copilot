from __future__ import annotations

import shutil
from datetime import date

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.main import app, graph_provider
from app.config import settings
from app.contracts import OkfAgreement, OkfProduct
from app.graph.neo4j_provider import Neo4jKnowledgeGraphProvider
from app.graph.okf_writer import safe_slug, save_okf_agreement, save_okf_product, save_okf_rule
from app.services import airtable_sync
from app.services.runtime_config import RuntimeConfig, mask_secret, runtime_config


def test_mask_secret_never_leaks_raw_token():
    token = "patFAKE1234567890.abcdef999xyz"
    masked = mask_secret(token)
    assert masked.startswith("patF")
    assert masked.endswith("xyz")
    assert "abcdef999" not in masked
    assert mask_secret("") == ""


def test_okf_writer_roundtrip_changes_graph_decisions(tmp_path):
    okf = tmp_path / "okf"
    shutil.copytree(settings.okf_dir, okf)

    g = Neo4jKnowledgeGraphProvider(okf_dir=okf, today=date(2026, 12, 17))
    g.load()
    assert g.resolve_rge_tva("KL-FEN-ALU-01", True).tva_rate == 5.5
    assert g.check_supplier_agreement("Millet Portes & Fenêtres").active is False

    # Modifier un seuil RGE sans toucher au code
    fen_rule = next(r for r in g.list_rules() if r.id == "RGE-FEN-01").model_copy(
        update={"perf_threshold": 1.1, "threshold_text": "<= 1.10 W/m²K"}
    )
    save_okf_rule(okf, fen_rule)

    # Renouveler l'accord Millet
    millet = next(a for a in g.list_agreements() if "Millet" in a.supplier).model_copy(
        update={"active": True, "discount_pct": 6.0, "end_date": "2027-12-31"}
    )
    save_okf_agreement(okf, millet)

    # Ajouter un produit catalogue
    new_prod = OkfProduct(
        id="KL-VERRIERE-99",
        category="Baies Vitrées",
        supplier="K-Line",
        designation="Verrière atelier isolante",
        standard_dimensions="240 x 215 cm",
        purchase_price_ht=1200.0,
        margin_coeff=1.55,
        sale_price_ht=1860.0,
        install_hours=5.0,
        hourly_rate_ht=55.0,
        uw_or_delta_r=1.3,
        catalog_source="Test gouvernance",
    )
    save_okf_product(okf, new_prod)

    g.load()
    assert g.resolve_rge_tva("KL-FEN-ALU-01", True).tva_rate == 10.0
    agr = g.check_supplier_agreement("Millet Portes & Fenêtres")
    assert agr.active is True and agr.discount_pct == 6.0
    assert any(p.id == "KL-VERRIERE-99" for p in g.list_products())

    with pytest.raises(ValueError):
        safe_slug("../..")


def test_api_okf_upsert_isolated_in_tmp_path(tmp_path, monkeypatch):
    tmp_okf = tmp_path / "okf"
    shutil.copytree(settings.okf_dir, tmp_okf)
    monkeypatch.setattr(graph_provider, "okf_dir", tmp_okf)
    graph_provider.load()
    try:
        with TestClient(app) as client:
            r_list = client.get("/api/okf")
            assert r_list.status_code == 200
            baie_rule = next(r for r in r_list.json()["rules"] if r["id"] == "RGE-BAIE-02")
            baie_rule["perf_threshold"] = 1.2
            r_put = client.put("/api/okf/rules/RGE-BAIE-02", json=baie_rule)
            assert r_put.status_code == 200
            assert r_put.json()["rule"]["perf_threshold"] == 1.2

            # KL-BAIE-ALU-02 (Uw=1.4 > 1.2) passe maintenant à 10 %
            r_res = client.get("/api/graph/resolve?ref_product=KL-BAIE-ALU-02&building_over_2y=true")
            assert r_res.status_code == 200
            assert r_res.json()["rge_tva"]["tva_rate"] == 10.0
    finally:
        monkeypatch.undo()
        graph_provider.load()


def test_api_settings_masks_secrets_and_pricing_override():
    try:
        with TestClient(app) as client:
            r_put = client.put(
                "/api/settings",
                json={
                    "airtable_api_key": "patSECRET999888777.tokenXYZ",
                    "airtable_base_id": "appTestBase123",
                    "free_travel_max_min": 15,
                    "margin_target_pct": 40.0,
                },
            )
            assert r_put.status_code == 200
            body = r_put.json()
            assert body["airtable_api_key"]["configured"] is True
            assert body["airtable_api_key"]["masked"].startswith("patS")
            assert "999888777" not in str(body)
            assert body["pricing"]["free_travel_max_min"] == 15

            # Angers (22 min > 15 min) doit maintenant facturer du déplacement
            r_calc = client.post(
                "/api/predevis/calculate",
                json={
                    "client_name": "Test Param",
                    "city": "Angers",
                    "building_over_2y": True,
                    "lines": [{"ref_product": "KL-BAIE-ALU-02", "designation": "Baie", "quantity": 1}],
                },
            )
            assert r_calc.status_code == 200
            assert r_calc.json()["travel_fee_ht"] > 0

            # Reset des hypothèses atelier
            r_reset = client.post("/api/settings/reset-pricing")
            assert r_reset.status_code == 200
            assert r_reset.json()["pricing"]["free_travel_max_min"] == 45

            r_calc_after = client.post(
                "/api/predevis/calculate",
                json={
                    "client_name": "Test Param",
                    "city": "Angers",
                    "building_over_2y": True,
                    "lines": [{"ref_product": "KL-BAIE-ALU-02", "designation": "Baie", "quantity": 1}],
                },
            )
            assert r_calc_after.status_code == 200
            assert r_calc_after.json()["travel_fee_ht"] == 0.0
    finally:
        runtime_config.update({"clear_airtable_api_key": True})
        runtime_config.reset_pricing_defaults()


def test_airtable_dry_run_and_mocked_live_flow(monkeypatch):
    cfg = RuntimeConfig()
    cfg.update({"clear_airtable_api_key": True})
    monkeypatch.setattr(airtable_sync, "runtime_config", cfg)
    monkeypatch.setattr(settings, "airtable_api_key", "")

    dry = airtable_sync.sync_quote_to_airtable(
        {
            "quote_number": "DEV-TEST-01",
            "client_name": "SCI Tilleuls",
            "city": "Angers",
            "total_ht": 1200.0,
            "total_ttc": 1266.0,
            "lines": [{"ref_product": "KL-BAIE-ALU-02", "designation": "Baie", "quantity": 1, "tva_rate": 5.5}],
        }
    )
    assert dry["dry_run"] is True and dry["synced"] is False
    assert dry["payload_preview"]["devis"]["N° devis"] == "DEV-TEST-01"

    class FakeResp:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload

        def json(self):
            return self._payload

    created_tables: list[str] = []

    class FakeHttpxClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def get(self, url, headers=None):
            if url.endswith("/meta/bases"):
                return FakeResp(200, {"bases": [{"id": "appTest123", "name": "Atelier Test", "permissionLevel": "create"}]})
            if url.endswith("/tables"):
                tbls = [{"id": f"tbl_{n}", "name": n, "fields": [{}]} for n in created_tables]
                return FakeResp(200, {"tables": tbls})
            return FakeResp(404, {})

        def post(self, url, headers=None, json=None):
            if url.endswith("/tables"):
                created_tables.append(json["name"])
                return FakeResp(200, {"id": "tblNew"})
            if "records" in (json or {}):
                return FakeResp(200, {"records": [{"id": "recLine1"}]})
            return FakeResp(200, {"id": "recDevis1"})

    monkeypatch.setattr(httpx, "Client", FakeHttpxClient)
    cfg.update({"airtable_api_key": "patMOCK1234567890", "airtable_base_id": "appTest123"})

    conn = airtable_sync.test_airtable_connection()
    assert conn["connected"] is True and conn["base_id"] == "appTest123"

    synced = airtable_sync.sync_quote_to_airtable(
        {
            "quote_number": "DEV-LIVE-01",
            "client_name": "M. Gaudin",
            "city": "Angers",
            "total_ht": 1700.0,
            "total_ttc": 1793.5,
            "lines": [{"ref_product": "KL-BAIE-ALU-02", "designation": "Baie", "quantity": 1, "tva_rate": 5.5}],
        }
    )
    assert synced["synced"] is True
    assert synced["record_id"] == "recDevis1"
    assert synced["lines_synced"] == 1
    assert "Devis Copilote" in created_tables and "Lignes de devis" in created_tables
