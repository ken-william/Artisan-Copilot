"""API FastAPI documentée — Artisan-Copilot (Les Ateliers Michel).

Consomme les 3 contrats dans `app/contracts.py` (`DataRepository`, `KnowledgeGraphProvider`,
`PricingEngine`) ainsi que les services d'édition OKF, configuration runtime et connecteur Airtable.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from app.agent.adk_agent import extract_notes_structured, run_copilot_chat
from app.config import settings
from app.contracts import OkfAgreement, OkfProduct, OkfRule, QuoteCalculationRequest
from app.engine.pricing import StarterPricingEngine
from app.etl.ingest import create_data_repository
from app.graph.neo4j_provider import Neo4jKnowledgeGraphProvider
from app.graph.okf_writer import save_okf_agreement, save_okf_product, save_okf_rule
from app.services.airtable_sync import (
    bootstrap_airtable_tables,
    sync_quote_to_airtable,
    test_airtable_connection,
)
from app.services.runtime_config import runtime_config


data_repo = create_data_repository()
graph_provider = Neo4jKnowledgeGraphProvider()
pricing_engine = StarterPricingEngine()


@asynccontextmanager
async def lifespan(_: FastAPI):
    graph_provider.load()
    yield


app = FastAPI(
    title="Artisan-Copilot API — Les Ateliers Michel",
    version="1.1.0",
    description="API métier FastAPI + Socle OKF/Neo4j + Gouvernance éditable + Agent Google ADK + Airtable.",
    lifespan=lifespan,
)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_origin_regex=settings.cors_origin_regex or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class NotesExtractRequest(BaseModel):
    notes: str


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"


class RuntimeSettingsUpdate(BaseModel):
    airtable_api_key: str | None = None
    clear_airtable_api_key: bool = False
    airtable_base_id: str | None = None
    airtable_quotes_table: str | None = None
    airtable_lines_table: str | None = None
    google_api_key: str | None = None
    clear_google_api_key: bool = False
    gemini_model: str | None = None
    neo4j_uri: str | None = None
    neo4j_user: str | None = None
    neo4j_password: str | None = None
    clear_neo4j_password: bool = False
    margin_target_pct: float | None = Field(default=None, ge=5.0, le=80.0)
    free_travel_max_min: int | None = Field(default=None, ge=0, le=240)
    vehicle_cost_per_km: float | None = Field(default=None, ge=0.0, le=10.0)
    installer_travel_day_eur: float | None = Field(default=None, ge=0.0, le=200.0)
    meal_eur_per_hour_person: float | None = Field(default=None, ge=0.0, le=50.0)
    hours_per_day_person: float | None = Field(default=None, ge=1.0, le=14.0)
    acompte_rate_pct: float | None = Field(default=None, ge=0.0, le=100.0)


class AirtableAuthRequest(BaseModel):
    api_key: str | None = None
    base_id: str | None = None
    quotes_table: str | None = None
    lines_table: str | None = None


class AirtableSyncQuoteRequest(BaseModel):
    quote_number: str | None = None
    client_name: str = "Client atelier"
    city: str = "Angers"
    status: str | None = None
    human_validated: bool = False
    supplies_ht: float = 0.0
    labor_ht: float = 0.0
    total_ht: float = 0.0
    total_ttc: float = 0.0
    gross_margin_eur: float = 0.0
    gross_margin_pct: float = 0.0
    alerts: list[str] = Field(default_factory=list)
    blocking_alerts: list[str] = Field(default_factory=list)
    lines: list[dict[str, Any]] = Field(default_factory=list)
    api_key: str | None = None
    base_id: str | None = None


def _okf_payload() -> dict[str, Any]:
    return {
        "products": [p.model_dump() for p in graph_provider.list_products()],
        "rules": [r.model_dump() for r in graph_provider.list_rules()],
        "agreements": [a.model_dump() for a in graph_provider.list_agreements()],
    }


@app.get("/")
def root() -> dict[str, Any]:
    return {
        "service": "Artisan-Copilot API",
        "status": "ok",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
def health() -> dict[str, Any]:
    summary = graph_provider.to_graph_summary()
    return {
        "status": "ok",
        "gemini_model": runtime_config.effective_gemini_model(),
        "adk_live": bool(runtime_config.effective_google_api_key()),
        "neo4j_configured": bool(runtime_config.effective_neo4j_password()),
        "airtable_configured": bool(runtime_config.effective_airtable_api_key()),
        "margin_target_pct": runtime_config.margin_target_pct,
        "graph_backend": summary["backend"],
        "okf_products": summary["stats"]["products"],
        "okf_rules": summary["stats"]["rules"],
        "okf_agreements": summary["stats"]["agreements"],
        "graph_nodes": summary["stats"]["node_count"],
    }


@app.get("/api/dashboard/kpis")
def dashboard_kpis() -> dict[str, Any]:
    return data_repo.get_kpis().model_dump()


@app.get("/api/alerts")
def list_alerts(
    category: str | None = None,
    limit: int = Query(default=50, le=200),
) -> list[dict[str, Any]]:
    return [a.model_dump() for a in data_repo.list_alerts(category=category, limit=limit)]


@app.get("/api/okf")
def get_okf_referentiel() -> dict[str, Any]:
    return _okf_payload()


@app.post("/api/okf/reload")
def reload_okf_referentiel() -> dict[str, Any]:
    graph_provider.load()
    return {"reloaded": True, "okf": _okf_payload(), "graph": graph_provider.to_graph_summary()}


@app.post("/api/okf/rules")
@app.put("/api/okf/rules/{rule_id}")
def upsert_okf_rule(rule: OkfRule, rule_id: str | None = None) -> dict[str, Any]:
    target = rule.model_copy(update={"id": rule_id or rule.id})
    existing = next((r for r in graph_provider.list_rules() if r.id == target.id), None)
    if existing and not target.okf_file:
        target.okf_file = existing.okf_file
    try:
        saved_path = save_okf_rule(graph_provider.okf_dir, target)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    graph_provider.load()
    updated = next((r for r in graph_provider.list_rules() if r.id == target.id), target)
    return {"saved_file": str(saved_path.name), "rule": updated.model_dump(), "okf": _okf_payload()}


@app.post("/api/okf/agreements")
@app.put("/api/okf/agreements/{agreement_id}")
def upsert_okf_agreement(agreement: OkfAgreement, agreement_id: str | None = None) -> dict[str, Any]:
    target = agreement.model_copy(update={"id": agreement_id or agreement.id})
    existing = next(
        (a for a in graph_provider.list_agreements() if a.id == target.id or a.supplier == target.supplier),
        None,
    )
    if existing and not target.okf_file:
        target.okf_file = existing.okf_file
    try:
        saved_path = save_okf_agreement(graph_provider.okf_dir, target)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    graph_provider.load()
    updated = next((a for a in graph_provider.list_agreements() if a.id == target.id), target)
    return {"saved_file": str(saved_path.name), "agreement": updated.model_dump(), "okf": _okf_payload()}


@app.post("/api/okf/products")
@app.put("/api/okf/products/{product_id}")
def upsert_okf_product(product: OkfProduct, product_id: str | None = None) -> dict[str, Any]:
    target = product.model_copy(update={"id": product_id or product.id})
    existing = next((p for p in graph_provider.list_products() if p.id == target.id), None)
    if existing and not target.okf_file:
        target.okf_file = existing.okf_file
    try:
        saved_path = save_okf_product(graph_provider.okf_dir, target)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    graph_provider.load()
    updated = next((p for p in graph_provider.list_products() if p.id == target.id), target)
    return {"saved_file": str(saved_path.name), "product": updated.model_dump(), "okf": _okf_payload()}


@app.get("/api/graph")
def get_graph() -> dict[str, Any]:
    return graph_provider.to_graph_summary()


@app.get("/api/graph/cypher", response_class=PlainTextResponse)
def get_graph_cypher() -> str:
    return graph_provider.export_cypher()


@app.get("/api/graph/resolve")
def resolve_rule(
    ref_product: str,
    building_over_2y: bool = True,
    is_commercial_local: bool = False,
) -> dict[str, Any]:
    res = graph_provider.resolve_rge_tva(
        ref_product,
        building_over_2y=building_over_2y,
        is_commercial_local=is_commercial_local,
    )
    products = {p.id: p for p in graph_provider.list_products()}
    prod = products.get(ref_product)
    agr = graph_provider.check_supplier_agreement(prod.supplier).model_dump() if prod else None
    return {"rge_tva": res.model_dump(), "agreement": agr}


@app.get("/api/quotes")
def list_quotes(status: str | None = None, limit: int = Query(default=120, le=500)) -> list[dict[str, Any]]:
    return data_repo.list_quotes(status=status, limit=limit)


@app.get("/api/installations")
def list_installations(limit: int = Query(default=120, le=500)) -> list[dict[str, Any]]:
    return data_repo.list_installations(limit=limit)


@app.get("/api/invoices")
def list_invoices() -> list[dict[str, Any]]:
    return data_repo.list_invoices()


@app.post("/api/predevis/extract")
def predevis_extract(req: NotesExtractRequest) -> dict[str, Any]:
    return extract_notes_structured(req.notes, graph_provider)


@app.post("/api/predevis/calculate")
def predevis_calculate(req: QuoteCalculationRequest) -> dict[str, Any]:
    return pricing_engine.calculate_quote(req, graph_provider).model_dump()


@app.post("/api/chat")
async def chat_copilot(req: ChatRequest) -> dict[str, Any]:
    return await run_copilot_chat(req.message, req.session_id, data_repo, graph_provider, pricing_engine)


@app.get("/api/settings")
def get_runtime_settings() -> dict[str, Any]:
    summary = graph_provider.to_graph_summary()
    return {
        **runtime_config.public_snapshot(),
        "status": {
            "adk_live": bool(runtime_config.effective_google_api_key()),
            "graph_backend": summary["backend"],
            "airtable_live": bool(runtime_config.effective_airtable_api_key()),
            "data_source": data_repo.get_kpis().data_source,
        },
    }


@app.put("/api/settings")
def update_runtime_settings(req: RuntimeSettingsUpdate) -> dict[str, Any]:
    neo4j_changed = runtime_config.update(req.model_dump(exclude_unset=True))
    if neo4j_changed:
        graph_provider.load()
    return get_runtime_settings()


@app.post("/api/settings/reset-pricing")
def reset_runtime_pricing() -> dict[str, Any]:
    runtime_config.reset_pricing_defaults()
    return get_runtime_settings()


@app.post("/api/integrations/airtable/test")
def airtable_test(req: AirtableAuthRequest) -> dict[str, Any]:
    return test_airtable_connection(api_key=req.api_key, base_id=req.base_id)


@app.post("/api/integrations/airtable/bootstrap")
def airtable_bootstrap(req: AirtableAuthRequest) -> dict[str, Any]:
    return bootstrap_airtable_tables(
        api_key=req.api_key,
        base_id=req.base_id,
        quotes_table=req.quotes_table,
        lines_table=req.lines_table,
    )


@app.post("/api/integrations/airtable/sync-quote")
def airtable_sync_quote(req: AirtableSyncQuoteRequest) -> dict[str, Any]:
    return sync_quote_to_airtable(req.model_dump(), api_key=req.api_key, base_id=req.base_id)
