from __future__ import annotations

import json
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agent.adk_agent import (
    analyze_invoice_bytes,
    extract_notes_structured,
    run_copilot_chat,
)
from app.config import settings
from app.db.models import (
    AccountingEntry,
    Anomaly,
    AuditLog,
    BrunoTariff,
    Installation,
    Product,
    Quote,
    QuoteLine,
    RgeRule,
    SupplierAgreement,
    SupplierInvoice,
    SupplierInvoiceLine,
)
from app.db.session import SessionLocal, get_db, init_db
from app.engine.pricing import QuoteCalculationRequest, calculate_quote
from app.etl.ingest import run_etl
from app.graph.okf_graph import ArtisanKnowledgeGraph
from app.services.airtable_sync import sync_quote_to_airtable
from app.services.pdf_generator import generate_quote_pdf


knowledge_graph = ArtisanKnowledgeGraph()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with SessionLocal() as db:
        run_etl(db, reset=False)
        knowledge_graph.load(db)
    yield


app = FastAPI(
    title="Artisan-Copilot API — Les Ateliers Michel",
    version="1.0.0",
    description="API métier déterministe + Graphe de gouvernance OKF + Agent Google ADK (sans RAG vectoriel).",
    lifespan=lifespan,
)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class NotesExtractRequest(BaseModel):
    notes: str


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"


class ValidateQuoteRequest(BaseModel):
    validated_by: str = "Bruno Lemétayer"
    comment: str = ""


class ProductUpsertRequest(BaseModel):
    ref_product: str
    category: str
    supplier: str
    designation: str
    standard_dimensions: str = ""
    purchase_price_ht: float
    margin_coeff: float = 1.5
    sale_price_ht: float
    install_hours: float = 2.0
    hourly_rate_ht: float = 55.0
    uw_or_delta_r: float | None = None
    catalog_source: str = "Admin Copilote"


class RuleUpsertRequest(BaseModel):
    code: str
    category_rule: str
    trigger_condition: str
    threshold_text: str = ""
    tva_rate: float
    labor_surcharge_pct: float = 0.0
    mandatory_mention: str = ""
    regulatory_source: str = "Gouvernance Admin"


@app.get("/health")
def health(db: Session = Depends(get_db)) -> dict[str, Any]:
    return {
        "status": "ok",
        "db_backend": "postgresql" if "postgres" in settings.resolved_database_url else "sqlite",
        "products_count": db.scalar(select(func.count(Product.ref_product))) or 0,
        "quotes_count": db.scalar(select(func.count(Quote.id))) or 0,
        "anomalies_count": db.scalar(select(func.count(Anomaly.id))) or 0,
        "graph_nodes": knowledge_graph.graph.number_of_nodes(),
        "adk_live": bool(settings.google_api_key),
    }


@app.get("/api/dashboard/kpis")
def dashboard_kpis(db: Session = Depends(get_db)) -> dict[str, Any]:
    all_quotes = db.scalars(select(Quote).where(Quote.is_duplicate.is_(False))).all()
    signed = [q for q in all_quotes if q.status in ("signe", "valide")]
    pending = [q for q in all_quotes if q.status in ("envoye", "relance", "en_attente")]
    lost = [q for q in all_quotes if q.status == "perdu"]
    decided = len(signed) + len(lost)
    signature_rate = round((len(signed) / len(all_quotes)) * 100, 1) if all_quotes else 0.0

    ca_signe_ht = round(sum(q.total_ht for q in signed), 2)
    ca_attente_ht = round(sum(q.total_ht for q in pending), 2)
    ca_facture_compta = round(
        db.scalar(
            select(func.sum(AccountingEntry.credit)).where(AccountingEntry.account_num == "706000")
        )
        or 0.0,
        2,
    )

    installs = db.scalars(select(Installation).where(Installation.actual_hours.is_not(None))).all()
    planned_h = sum(i.planned_hours for i in installs)
    actual_h = sum(i.actual_hours or 0.0 for i in installs)
    overrun_sites = sum(1 for i in installs if (i.overrun_hours or 0.0) > 0)
    overrun_delta_h = round(actual_h - planned_h, 1)

    inv_lines = db.scalars(
        select(SupplierInvoiceLine).where(SupplierInvoiceLine.real_margin_pct.is_not(None))
    ).all()
    avg_margin_pct = round(
        sum(l.real_margin_pct or 0.0 for l in inv_lines) / len(inv_lines), 1
    ) if inv_lines else 38.0

    # Monthly breakdown (2026-01 .. 2026-06 + resto)
    months = [
        ("2026-01", "Janvier"),
        ("2026-02", "Février"),
        ("2026-03", "Mars"),
        ("2026-04", "Avril"),
        ("2026-05", "Mai"),
        ("2026-06", "Juin"),
    ]
    monthly_series = []
    for ym, label in months:
        m_signed = round(
            sum(q.total_ht for q in signed if (q.quote_date or "").startswith(ym)), 2
        )
        ym_compact = ym.replace("-", "")
        m_fact = round(
            db.scalar(
                select(func.sum(AccountingEntry.credit)).where(
                    AccountingEntry.account_num == "706000",
                    AccountingEntry.entry_date.startswith(ym_compact),
                )
            )
            or 0.0,
            2,
        )
        monthly_series.append({"month": label, "signe_ht": m_signed, "facture_ht": m_fact})

    return {
        "ca_signe_ht": ca_signe_ht,
        "ca_facture_compta_ht": ca_facture_compta,
        "devis_total": len(all_quotes),
        "devis_signes": len(signed),
        "devis_en_attente": len(pending),
        "ca_attente_ht": ca_attente_ht,
        "taux_signature_pct": signature_rate,
        "decided_ratio_pct": round((len(signed) / decided) * 100, 1) if decided else 0.0,
        "pose_heures_prevues": round(planned_h, 1),
        "pose_heures_reelles": round(actual_h, 1),
        "pose_depassement_heures": overrun_delta_h,
        "pose_chantiers_depasses": overrun_sites,
        "marge_moyenne_reelle_pct": avg_margin_pct,
        "alertes_actives": db.scalar(select(func.count(Anomaly.id))) or 0,
        "monthly_series": monthly_series,
    }


@app.get("/api/alerts")
def list_alerts(
    category: str | None = None,
    severity: str | None = None,
    limit: int = Query(default=50, le=200),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = select(Anomaly)
    if category:
        stmt = stmt.where(Anomaly.category == category)
    if severity:
        stmt = stmt.where(Anomaly.severity == severity)
    rows = db.scalars(stmt.order_by(Anomaly.id).limit(limit)).all()
    return [
        {
            "id": a.id,
            "category": a.category,
            "severity": a.severity,
            "title": a.title,
            "detail": a.detail,
            "source_ref": a.source_ref,
            "metric_value": a.metric_value,
        }
        for a in rows
    ]


@app.get("/api/quotes")
def list_quotes(
    status: str | None = None,
    limit: int = Query(default=120, le=500),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = select(Quote)
    if status:
        stmt = stmt.where(Quote.status == status)
    rows = db.scalars(stmt.order_by(Quote.id.desc()).limit(limit)).all()
    return [
        {
            "id": q.id,
            "quote_number": q.quote_number,
            "quote_date": q.quote_date,
            "client_name": q.client_name,
            "city": q.city,
            "object_summary": q.object_summary,
            "total_ht": q.total_ht,
            "total_ttc": q.total_ttc,
            "tva_rate": q.tva_rate,
            "gross_margin_eur": q.gross_margin_eur,
            "gross_margin_pct": q.gross_margin_pct,
            "status": q.status,
            "is_duplicate": q.is_duplicate,
            "source": q.source,
            "validated_by": q.validated_by,
        }
        for q in rows
    ]


@app.get("/api/installations")
def list_installations(limit: int = Query(default=120, le=500), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = db.scalars(select(Installation).order_by(Installation.id).limit(limit)).all()
    return [
        {
            "id": i.id,
            "week": i.week,
            "day_of_week": i.day_of_week,
            "team": i.team,
            "client_name": i.client_name,
            "city": i.city,
            "work_item": i.work_item,
            "planned_hours": i.planned_hours,
            "actual_hours": i.actual_hours,
            "overrun_hours": i.overrun_hours,
            "note": i.note,
        }
        for i in rows
    ]


@app.get("/api/invoices")
def list_invoices(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    invs = db.scalars(select(SupplierInvoice).order_by(SupplierInvoice.invoice_date.desc())).all()
    out = []
    for inv in invs:
        lines = db.scalars(
            select(SupplierInvoiceLine).where(SupplierInvoiceLine.invoice_number == inv.invoice_number)
        ).all()
        max_drift = max((abs(l.drift_pct or 0.0) for l in lines), default=0.0)
        out.append({
            "invoice_number": inv.invoice_number,
            "supplier": inv.supplier,
            "invoice_date": inv.invoice_date,
            "total_ht": inv.total_ht,
            "total_ttc": inv.total_ttc,
            "payment_note": inv.payment_note,
            "scan_filename": inv.scan_filename,
            "max_drift_pct": max_drift,
            "lines": [
                {
                    "raw_ref": l.raw_ref,
                    "canonical_ref": l.canonical_ref,
                    "designation": l.designation,
                    "quantity": l.quantity,
                    "invoiced_pu_ht": l.invoiced_pu_ht,
                    "bruno_pu_ht": l.bruno_pu_ht,
                    "drift_pct": l.drift_pct,
                    "real_margin_pct": l.real_margin_pct,
                }
                for l in lines
            ],
        })
    return out


@app.post("/api/predevis/extract")
def predevis_extract(req: NotesExtractRequest) -> dict[str, Any]:
    return extract_notes_structured(req.notes, knowledge_graph)


@app.post("/api/predevis/calculate")
def predevis_calculate(req: QuoteCalculationRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    calc = calculate_quote(req, db, knowledge_graph)
    count = db.scalar(select(func.count(Quote.id))) or 0
    qnum = f"DEV-2026-{count + 1:04d}"
    dominant_tva = calc.tva_buckets[0].tva_rate if len(calc.tva_buckets) == 1 else None

    payload_dict = calc.model_dump()
    payload_dict["quote_number"] = qnum
    payload_dict["validated"] = False

    quote = Quote(
        quote_number=qnum,
        quote_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        client_name=req.client_name,
        city=req.city,
        object_summary=", ".join(f"{l.quantity}× {l.designation}" for l in calc.lines),
        total_ht=calc.total_ht,
        total_ttc=calc.total_ttc,
        tva_rate=dominant_tva,
        gross_margin_eur=calc.gross_margin_eur,
        gross_margin_pct=calc.gross_margin_pct,
        status="brouillon",
        source="predevis",
        payload_json=json.dumps(payload_dict, ensure_ascii=False),
    )
    db.add(quote)
    db.flush()

    for ln in calc.lines:
        db.add(
            QuoteLine(
                quote_id=quote.id,
                ref_product=ln.ref_product,
                designation=ln.designation,
                supplier=ln.supplier,
                dimensions=ln.dimensions,
                quantity=ln.quantity,
                unit_price_ht=ln.unit_sale_ht,
                line_total_ht=ln.line_sale_ht,
                tva_rate=ln.tva_rate,
                rule_code=ln.rule_code,
                margin_pct=ln.gross_margin_pct,
            )
        )
    db.commit()
    return {"quote_id": quote.id, "quote_number": qnum, **calc.model_dump()}


@app.post("/api/predevis/{quote_id}/validate")
def predevis_validate(
    quote_id: int,
    body: ValidateQuoteRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    quote = db.get(Quote, quote_id)
    if not quote:
        raise HTTPException(status_code=404, detail="Devis introuvable")

    quote.status = "valide"
    quote.validated_by = body.validated_by
    quote.validated_at = datetime.now(timezone.utc)
    if quote.payload_json:
        pdata = json.loads(quote.payload_json)
        pdata["validated"] = True
        pdata["validated_by"] = body.validated_by
        quote.payload_json = json.dumps(pdata, ensure_ascii=False)

    db.add(
        AuditLog(
            action="validate_quote",
            actor=body.validated_by,
            target=quote.quote_number,
            detail=body.comment or f"Validation humaine TTC={quote.total_ttc:.2f}€",
        )
    )
    db.commit()
    return {
        "quote_id": quote.id,
        "quote_number": quote.quote_number,
        "status": quote.status,
        "validated_by": quote.validated_by,
        "validated_at": quote.validated_at.isoformat() if quote.validated_at else None,
    }


@app.get("/api/predevis/{quote_id}/pdf")
def predevis_pdf(quote_id: int, db: Session = Depends(get_db)) -> Response:
    quote = db.get(Quote, quote_id)
    if not quote:
        raise HTTPException(status_code=404, detail="Devis introuvable")
    if quote.payload_json:
        pdata = json.loads(quote.payload_json)
    else:
        pdata = {
            "quote_number": quote.quote_number,
            "client_name": quote.client_name,
            "city": quote.city,
            "validated": quote.status in ("valide", "signe"),
            "supplies_ht": quote.total_ht,
            "total_ht": quote.total_ht,
            "total_ttc": quote.total_ttc,
            "acompte_30_ttc": round(quote.total_ttc * 0.3, 2),
            "tva_buckets": [{"tva_rate": quote.tva_rate or 20.0, "base_ht": quote.total_ht, "tva_amount": round(quote.total_ttc - quote.total_ht, 2)}],
            "lines": [{"designation": quote.object_summary, "quantity": 1, "unit_sale_ht": quote.total_ht, "line_sale_ht": quote.total_ht, "tva_rate": quote.tva_rate or 20.0}],
        }
    pdf_bytes = generate_quote_pdf(pdata)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{quote.quote_number}.pdf"'},
    )


@app.post("/api/chat")
async def chat_copilot(req: ChatRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    return await run_copilot_chat(req.message, req.session_id, db, knowledge_graph)


@app.get("/api/graph")
def get_graph() -> dict[str, Any]:
    return knowledge_graph.to_json()


@app.get("/api/graph/cypher", response_class=PlainTextResponse)
def get_graph_cypher() -> str:
    return knowledge_graph.export_cypher()


@app.get("/api/graph/resolve")
def resolve_rule(
    ref_product: str,
    building_over_2y: bool = True,
    is_commercial_local: bool = False,
) -> dict[str, Any]:
    tva = knowledge_graph.resolve_rge_tva(
        ref_product,
        building_over_2y=building_over_2y,
        is_commercial_local=is_commercial_local,
    )
    prod = knowledge_graph.products.get(ref_product)
    agr = knowledge_graph.check_supplier_agreement(prod["supplier"]) if prod else None
    return {"rge_tva": tva, "agreement": agr}


@app.get("/api/admin/referentiel")
def admin_referentiel(db: Session = Depends(get_db)) -> dict[str, Any]:
    return {
        "products": [
            {
                "ref_product": p.ref_product,
                "category": p.category,
                "supplier": p.supplier,
                "designation": p.designation,
                "standard_dimensions": p.standard_dimensions,
                "purchase_price_ht": p.purchase_price_ht,
                "margin_coeff": p.margin_coeff,
                "sale_price_ht": p.sale_price_ht,
                "install_hours": p.install_hours,
                "hourly_rate_ht": p.hourly_rate_ht,
                "uw_or_delta_r": p.uw_or_delta_r,
                "catalog_source": p.catalog_source,
            }
            for p in db.scalars(select(Product).order_by(Product.ref_product)).all()
        ],
        "rules": [
            {
                "code": r.code,
                "category_rule": r.category_rule,
                "trigger_condition": r.trigger_condition,
                "threshold_text": r.threshold_text,
                "tva_rate": r.tva_rate,
                "labor_surcharge_pct": r.labor_surcharge_pct,
                "mandatory_mention": r.mandatory_mention,
                "regulatory_source": r.regulatory_source,
            }
            for r in db.scalars(select(RgeRule).order_by(RgeRule.code)).all()
        ],
        "agreements": [
            {
                "supplier": a.supplier,
                "active": a.active,
                "discount_pct": a.discount_pct,
                "end_date": a.end_date,
                "note": a.note,
            }
            for a in db.scalars(select(SupplierAgreement)).all()
        ],
        "bruno_tariffs": [
            {
                "ref_perso": b.ref_perso,
                "designation": b.designation,
                "purchase_price_ht": b.purchase_price_ht,
                "sale_price_ht": b.sale_price_ht,
                "supplier": b.supplier,
                "last_updated": b.last_updated,
            }
            for b in db.scalars(select(BrunoTariff)).all()
        ],
    }


@app.post("/api/admin/referentiel/product")
def admin_upsert_product(req: ProductUpsertRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    updated = knowledge_graph.upsert_product_okf(db, req.model_dump())
    return {"status": "updated", "product": updated, "graph_nodes": knowledge_graph.graph.number_of_nodes()}


@app.post("/api/admin/referentiel/rule")
def admin_upsert_rule(req: RuleUpsertRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    updated = knowledge_graph.upsert_rule_okf(db, req.model_dump())
    return {"status": "updated", "rule": updated, "graph_nodes": knowledge_graph.graph.number_of_nodes()}


@app.post("/api/admin/invoices/ocr")
async def admin_invoice_ocr(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    content = await file.read()
    return analyze_invoice_bytes(content, file.filename or "facture.jpg", db)


@app.post("/api/airtable/sync/{quote_id}")
def airtable_sync(quote_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    quote = db.get(Quote, quote_id)
    if not quote:
        raise HTTPException(status_code=404, detail="Devis introuvable")
    if quote.status not in ("valide", "signe"):
        raise HTTPException(
            status_code=400,
            detail="Garde-fou actif : le devis doit être validé par un humain avant synchronisation Airtable.",
        )
    lines = db.scalars(select(QuoteLine).where(QuoteLine.quote_id == quote.id)).all()
    return sync_quote_to_airtable(quote, lines)
