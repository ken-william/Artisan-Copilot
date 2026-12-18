"""Contrats d'architecture partagés entre Linda (#2), Harald (#3, #4) et Théophane (#5).

Règle d'équipe : l'API FastAPI et l'agent Google ADK consomment uniquement ces interfaces
(`DataRepository`, `KnowledgeGraphProvider`, `PricingEngine`). Chacun implémente son module
dans sa propre branche sans jamais casser le contrat partagé.
"""
from __future__ import annotations

from typing import Any, Protocol

from pydantic import BaseModel, Field


class MonthlyPoint(BaseModel):
    month: str
    signe_ht: float
    facture_ht: float
    previsionnel_ht: float = 0.0


class KpiSummary(BaseModel):
    ca_signe_ht: float
    ca_facture_compta_ht: float
    devis_total: int
    devis_signes: int
    devis_en_attente: int
    ca_attente_ht: float
    taux_signature_pct: float
    pose_heures_prevues: float
    pose_heures_reelles: float
    pose_depassement_heures: float
    pose_chantiers_depasses: int
    marge_moyenne_reelle_pct: float
    alertes_actives: int
    data_source: str = "demo"
    monthly_series: list[MonthlyPoint] = Field(default_factory=list)


class AlertItem(BaseModel):
    id: int
    category: str
    severity: str
    title: str
    detail: str
    source_ref: str = ""
    metric_value: str = ""


class OkfProduct(BaseModel):
    id: str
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
    catalog_source: str = ""
    okf_file: str = ""


class OkfRule(BaseModel):
    id: str
    category_rule: str
    trigger_condition: str
    threshold_text: str = ""
    tva_rate: float
    labor_surcharge_pct: float = 0.0
    mandatory_mention: str = ""
    regulatory_source: str = ""
    okf_file: str = ""
    # Logique chiffrée lue par le graphe (Issue #3) : plus aucun seuil écrit en dur dans le code.
    kind: str = ""  # eligibility | fallback | normal_rate | majoration
    perf_kind: str = ""  # Uw | Ud | DeltaR
    perf_op: str = ""  # "<=" ou ">" (le volet exige strictement > 0,22)
    perf_threshold: float | None = None
    applies_to: list[str] = Field(default_factory=list)  # catégories de produits concernées
    min_building_age_years: int | None = None
    trigger: str = ""  # majorations : depose_totale | etage_sans_ascenseur | hyper_centre
    min_floor: int | None = None


class OkfAgreement(BaseModel):
    id: str
    supplier: str
    active: bool
    discount_pct: float = 0.0
    end_date: str = ""
    note: str = ""
    okf_file: str = ""


class RuleResolution(BaseModel):
    product_ref: str | None = None
    rule_code: str
    tva_rate: float
    eligible_rge: bool
    mandatory_mention: str = ""
    regulatory_source: str = ""
    okf_source: str = ""
    proof_chain: str
    warnings: list[str] = Field(default_factory=list)


class SupplierAgreementStatus(BaseModel):
    supplier: str
    active: bool
    discount_pct: float = 0.0
    end_date: str | None = None
    status_label: str
    alert: str | None = None


class QuoteLineInput(BaseModel):
    ref_product: str | None = None
    designation: str
    dimensions: str = ""
    quantity: int = Field(default=1, ge=1)
    is_commercial_local: bool = False
    custom_uw: float | None = None


class QuoteCalculationRequest(BaseModel):
    client_name: str = "Client à confirmer"
    city: str = "Angers"
    building_over_2y: bool | None = True
    is_commercial_local: bool = False
    depose_totale: bool = False
    etage: int = 0
    sans_ascenseur: bool = False
    hyper_centre: bool = False
    nb_poseurs: int = 2
    travel_minutes_override: int | None = None
    travel_km_override: float | None = None
    lines: list[QuoteLineInput] = Field(default_factory=list)


class QuoteLineResult(BaseModel):
    ref_product: str | None = None
    designation: str
    supplier: str = ""
    dimensions: str = ""
    quantity: int
    unit_sale_ht: float
    line_sale_ht: float
    labor_ht: float = 0.0
    tva_rate: float
    rule_code: str
    proof_chain: str


class TvaBucket(BaseModel):
    tva_rate: float
    base_ht: float
    tva_amount: float


class QuoteCalculationResponse(BaseModel):
    client_name: str
    city: str
    supplies_ht: float
    labor_ht: float
    travel_fee_ht: float
    total_ht: float
    total_ttc: float
    acompte_30_ttc: float
    gross_margin_eur: float
    gross_margin_pct: float
    tva_buckets: list[TvaBucket] = Field(default_factory=list)
    lines: list[QuoteLineResult] = Field(default_factory=list)
    alerts: list[str] = Field(default_factory=list)
    graph_proofs: list[str] = Field(default_factory=list)
    # Ajouts de l'Issue #4 : garde-fou « aucun prix sans validation de Bruno » et détail du calcul.
    meals_ht: float = 0.0
    travel_minutes: int | None = None
    labor_surcharge_pct: float = 0.0
    blocking_alerts: list[str] = Field(default_factory=list)
    requires_human_validation: bool = True


class DataRepository(Protocol):
    """Contrat #2 (Linda) : accès aux données nettoyées (SQL / ETL 5 sources)."""

    def get_kpis(self) -> KpiSummary: ...

    def list_alerts(self, category: str | None = None, limit: int = 50) -> list[AlertItem]: ...

    def list_quotes(self, status: str | None = None, limit: int = 120) -> list[dict[str, Any]]: ...

    def list_installations(self, limit: int = 120) -> list[dict[str, Any]]: ...

    def list_invoices(self) -> list[dict[str, Any]]: ...


class KnowledgeGraphProvider(Protocol):
    """Contrat #3 (Harald) : graphe OKF / Neo4j + requêtes Cypher."""

    def load(self) -> None: ...

    def list_products(self) -> list[OkfProduct]: ...

    def list_rules(self) -> list[OkfRule]: ...

    def list_agreements(self) -> list[OkfAgreement]: ...

    def resolve_rge_tva(
        self,
        product_ref: str | None,
        building_over_2y: bool | None = True,
        is_commercial_local: bool = False,
        custom_uw: float | None = None,
    ) -> RuleResolution: ...

    def check_supplier_agreement(self, supplier: str) -> SupplierAgreementStatus: ...

    def export_cypher(self) -> str: ...

    def to_graph_summary(self) -> dict[str, Any]: ...


class PricingEngine(Protocol):
    """Contrat #4 (Harald) : moteur déterministe Multi-TVA, trajets, accès et marges."""

    def calculate_quote(
        self,
        req: QuoteCalculationRequest,
        graph: KnowledgeGraphProvider,
    ) -> QuoteCalculationResponse: ...
