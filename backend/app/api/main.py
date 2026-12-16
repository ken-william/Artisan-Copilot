"""API FastAPI documentée (Issue #5 — Théophane).

L'API consomme uniquement les 3 contrats dans `app/contracts.py` :
- `data_repo` (`DataRepository` — socle prêt, puis implémentation SQL complète de Linda #2)
- `graph_provider` (`KnowledgeGraphProvider` — socle OKF prêt, puis Neo4j/Cypher de Harald #3)
- `pricing_engine` (`PricingEngine` — socle prêt, puis règles pièges de Harald #4)
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from app.agent.adk_agent import extract_notes_structured, run_copilot_chat
from app.config import settings
from app.contracts import QuoteCalculationRequest
from app.engine.pricing import StarterPricingEngine
from app.etl.ingest import StarterDataRepository
from app.graph.neo4j_provider import Neo4jKnowledgeGraphProvider


data_repo = StarterDataRepository()
graph_provider = Neo4jKnowledgeGraphProvider()
pricing_engine = StarterPricingEngine()


@asynccontextmanager
async def lifespan(_: FastAPI):
    graph_provider.load()
    yield


app = FastAPI(
    title="Artisan-Copilot API — Les Ateliers Michel",
    version="1.0.0",
    description="API métier FastAPI + Socle OKF/Neo4j + Agent Google ADK (Issue #5).",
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
        "gemini_model": settings.gemini_model,
        "adk_live": bool(settings.google_api_key),
        "neo4j_configured": bool(settings.neo4j_password),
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
    return {
        "products": [p.model_dump() for p in graph_provider.list_products()],
        "rules": [r.model_dump() for r in graph_provider.list_rules()],
        "agreements": [a.model_dump() for a in graph_provider.list_agreements()],
    }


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
