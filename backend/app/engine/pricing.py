from __future__ import annotations

import math
import re
import unicodedata
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import BrunoTariff, SupplierInvoiceLine
from app.graph.okf_graph import ArtisanKnowledgeGraph


DEPART_SITE = "ZI La Sablonnière, 49220 Le Lion-d'Angers"
FREE_TRAVEL_MAX_MIN = 45
VEHICLE_COST_PER_KM = 0.65
INSTALLER_TRAVEL_DAY_EUR = 12.50
MEAL_EUR_PER_HOUR_PERSON = 2.00
ENERGY_SURCHARGE_PCT = 0.035
HOURS_PER_DAY_PERSON = 7.0
EQUIPMENT_COSTS = {"aucun": 0.0, "echafaudage": 280.0, "nacelle": 450.0}

# Deterministic driving distance & duration from Le Lion-d'Angers (49220)
LOCAL_TRAVEL_TABLE: dict[str, tuple[int, float]] = {
    "le lion-d'angers": (5, 3.0),
    "angers": (22, 23.0),
    "avrille": (18, 19.0),
    "montreuil-juigne": (16, 16.0),
    "beaucouze": (21, 22.0),
    "les ponts-de-ce": (28, 30.0),
    "trelaze": (29, 31.0),
    "saint-barthelemy-d'anjou": (26, 27.0),
    "brissac": (34, 39.0),
    "cholet": (62, 74.0),
    "saumur": (58, 68.0),
    "nantes": (68, 86.0),
    "laval": (54, 58.0),
}

# Link catalog product refs to Bruno's personal ref codes in scanned invoices
REF_TO_BRUNO_CANON = {
    "PVC-FEN-CONF-04": "FEN-PVC-2V",
    "KL-FEN-ALU-01": "FEN-ALU-1V",
    "KL-BAIE-ALU-02": "BAIE-ALU-240",
    "PVC-PORTE-FEN-05": "PF-PVC",
    "KL-PORTE-ALU-03": "PE-ALU",
    "VR-ELEC-SOMFY-09": "VR-ELEC",
    "BOIS-FEN-CHENE-06": "FEN-BOIS-2V",
    "BOIS-FEN-MELEZE-13": "FEN-BOIS-2V",
}


def _norm(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()


def _norm_dims(dims: str) -> str:
    return re.sub(r"\s+", "", _norm(dims)).replace("×", "x").replace("*", "x")


def resolve_travel(city: str, minutes_override: int | None = None, km_override: float | None = None) -> tuple[int, float, str]:
    if minutes_override is not None and km_override is not None:
        return minutes_override, km_override, "Saisie manuelle"
    nc = _norm(city)
    for key, (mins, km) in LOCAL_TRAVEL_TABLE.items():
        if key in nc:
            return (
                minutes_override if minutes_override is not None else mins,
                km_override if km_override is not None else km,
                f"Barème Le Lion-d'Angers → {key.title()}",
            )
    return (
        minutes_override if minutes_override is not None else 25,
        km_override if km_override is not None else 25.0,
        "Estimation secteur Maine-et-Loire (à confirmer)",
    )


class QuoteLineInput(BaseModel):
    ref_product: str | None = None
    designation: str
    category: str | None = None
    supplier: str | None = None
    dimensions: str = ""
    quantity: int = Field(default=1, ge=1, le=200)
    is_commercial_local: bool = False
    custom_uw: float | None = None
    unit_price_override_ht: float | None = None
    install_hours_override: float | None = None


class QuoteCalculationRequest(BaseModel):
    client_name: str
    client_email: str = ""
    client_phone: str = ""
    city: str = "Angers"
    address: str = ""
    building_over_2y: bool | None = True
    depose_totale: bool | None = False
    etage: int = 0
    sans_ascenseur: bool = False
    hyper_centre: bool = False
    nb_poseurs: int = Field(default=2, ge=1, le=8)
    equipment: str = "aucun"
    commercial_discount_pct: float = Field(default=0.0, ge=0.0, le=50.0)
    travel_minutes_override: int | None = None
    travel_km_override: float | None = None
    raw_notes: str = ""
    lines: list[QuoteLineInput] = Field(min_length=1)


class QuoteLineCalculated(BaseModel):
    ref_product: str | None
    designation: str
    category: str
    supplier: str
    dimensions: str
    standard_dimensions: str
    quantity: int
    unit_sale_ht: float
    line_sale_ht: float
    unit_purchase_net_ht: float
    line_purchase_net_ht: float
    gross_margin_eur: float
    gross_margin_pct: float
    install_hours_base: float
    hourly_rate_ht: float
    tva_rate: float
    rule_code: str
    agreement_status: str
    proof_chain: str
    warnings: list[str] = []


class TvaBucket(BaseModel):
    tva_rate: float
    base_ht: float
    tva_amount: float
    total_ttc: float


class QuoteCalculationResponse(BaseModel):
    client_name: str
    city: str
    nb_poseurs: int
    nb_jours: int
    travel_minutes: int
    travel_km: float
    travel_rule_label: str
    equipment: str
    lines: list[QuoteLineCalculated]
    pose_hours: float
    depose_hours: float
    total_hours: float
    supplies_ht: float
    labor_ht: float
    travel_ht: float
    meals_ht: float
    equipment_ht: float
    energy_ht: float
    discount_ht: float
    total_ht: float
    total_tva: float
    total_ttc: float
    acompte_30_ttc: float
    gross_margin_eur: float
    gross_margin_pct: float
    tva_buckets: list[TvaBucket]
    requires_human_validation: bool
    blocking_alerts: list[str]
    warnings: list[str]
    graph_proofs: list[str]


def calculate_quote(
    req: QuoteCalculationRequest,
    db: Session,
    graph: ArtisanKnowledgeGraph,
) -> QuoteCalculationResponse:
    blocking_alerts: list[str] = []
    warnings: list[str] = []
    graph_proofs: list[str] = []

    if req.building_over_2y is None:
        blocking_alerts.append("Âge du logement non précisé (> 2 ans ?) : attestation TVA réduite impossible sans confirmation.")
    if req.depose_totale is None:
        warnings.append("Type de pose non précisé (dépose totale +25 % ou pose en rénovation ?).")

    maj_acces = 0.15 if (req.sans_ascenseur and req.etage >= 2) else 0.0
    maj_centre = 0.10 if req.hyper_centre else 0.0
    maj_depose = 0.25 if req.depose_totale else 0.0
    if maj_acces:
        graph_proofs.append(f"MAJ-CHNT-ACCES-08 : +15 % temps pose (étage {req.etage} sans ascenseur)")
    if maj_centre:
        graph_proofs.append("MAJ-CHNT-CENTRE-09 : +10 % temps pose (hyper-centre / zone ABF)")
    if maj_depose:
        graph_proofs.append("MAJ-CHNT-DEPOSE-07 : +25 % temps dépose totale")

    # Preload invoice drifts & Bruno tariffs for real-margin checks
    latest_invoice_prices: dict[str, float] = {}
    for inv_line in db.scalars(select(SupplierInvoiceLine)).all():
        prev = latest_invoice_prices.get(inv_line.canonical_ref, 0.0)
        if inv_line.invoiced_pu_ht > prev:
            latest_invoice_prices[inv_line.canonical_ref] = inv_line.invoiced_pu_ht

    calculated_lines: list[QuoteLineCalculated] = []
    total_pose_hours = 0.0
    total_depose_hours = 0.0
    total_labor_ht = 0.0

    for item in req.lines:
        prod = graph.products.get(item.ref_product) if item.ref_product else None
        line_warnings: list[str] = []

        if prod is None:
            # Custom / out-of-catalog item (e.g., fenêtre cintrée)
            cat = item.category or "Fenêtres"
            sup = item.supplier or "À sourcer"
            unit_sale = item.unit_price_override_ht or 0.0
            if item.unit_price_override_ht is None:
                blocking_alerts.append(
                    f"Ouvrage hors grille standard (« {item.designation} ») : tarif sur-mesure à confirmer auprès du fournisseur."
                )
            unit_purchase_net = round(unit_sale / 1.5, 2) if unit_sale else 0.0
            install_h_unit = item.install_hours_override or 2.5
            hourly_rate = 55.0
            std_dims = "Sur-mesure"
            agreement_info = graph.check_supplier_agreement(sup) if item.supplier else {
                "active": False, "discount_pct": 0.0, "status_label": "À sourcer", "alert": None
            }
        else:
            cat = prod["category"]
            sup = item.supplier or prod["supplier"]
            std_dims = prod.get("standard_dimensions", "")
            unit_sale = item.unit_price_override_ht if item.unit_price_override_ht is not None else float(prod["sale_price_ht"])
            base_pa = float(prod["purchase_price_ht"])
            agreement_info = graph.check_supplier_agreement(sup)
            if agreement_info["alert"]:
                line_warnings.append(agreement_info["alert"])
                warnings.append(agreement_info["alert"])
            disc = float(agreement_info["discount_pct"]) / 100.0
            unit_purchase_net = round(base_pa * (1.0 - disc), 2)

            # Check scanned invoice drift against Bruno personal tariffs if mapped
            canon = REF_TO_BRUNO_CANON.get(prod["id"])
            if canon and canon in latest_invoice_prices:
                bt = db.get(BrunoTariff, canon)
                inv_pa = latest_invoice_prices[canon]
                if bt and inv_pa > bt.purchase_price_ht * 1.03:
                    drift_pct = round((inv_pa - bt.purchase_price_ht) / bt.purchase_price_ht * 100, 1)
                    msg = f"{prod['id']} ({canon}) : facture fournisseur récente à {inv_pa:.2f} € HT (+{drift_pct:.1f} % vs tarif Bruno) — marge ajustée."
                    line_warnings.append(msg)
                    warnings.append(msg)
                    unit_purchase_net = max(unit_purchase_net, round(inv_pa * (1.0 - disc), 2))

            if item.dimensions and std_dims and _norm_dims(item.dimensions) != _norm_dims(std_dims):
                msg = f"{prod['id']} : cotes relevées {item.dimensions} ≠ standard {std_dims} — métré définitif requis."
                line_warnings.append(msg)
                warnings.append(msg)

            install_h_unit = item.install_hours_override if item.install_hours_override is not None else float(prod["install_hours"])
            hourly_rate = float(prod["hourly_rate_ht"])

        tva_res = graph.resolve_rge_tva(
            product_ref=prod["id"] if prod else None,
            building_over_2y=req.building_over_2y,
            is_commercial_local=item.is_commercial_local,
            custom_uw=item.custom_uw,
            category_override=cat,
        )
        line_warnings.extend(tva_res["warnings"])
        warnings.extend(tva_res["warnings"])
        graph_proofs.append(tva_res["proof_chain"])

        line_sale_ht = round(unit_sale * item.quantity, 2)
        line_purchase_net = round(unit_purchase_net * item.quantity, 2)
        margin_eur = round(line_sale_ht - line_purchase_net, 2)
        margin_pct = round((margin_eur / line_sale_ht) * 100, 1) if line_sale_ht > 0 else 0.0

        h_base_total = round(install_h_unit * item.quantity, 2)
        h_pose = round(h_base_total * (1.0 + maj_acces + maj_centre), 2)
        h_depose = round(h_base_total * maj_depose, 2)
        total_pose_hours += h_pose
        total_depose_hours += h_depose
        total_labor_ht += (h_pose + h_depose) * hourly_rate

        calculated_lines.append(
            QuoteLineCalculated(
                ref_product=prod["id"] if prod else None,
                designation=item.designation or (prod["designation"] if prod else "Ouvrage sur-mesure"),
                category=cat,
                supplier=sup,
                dimensions=item.dimensions or std_dims,
                standard_dimensions=std_dims,
                quantity=item.quantity,
                unit_sale_ht=round(unit_sale, 2),
                line_sale_ht=line_sale_ht,
                unit_purchase_net_ht=unit_purchase_net,
                line_purchase_net_ht=line_purchase_net,
                gross_margin_eur=margin_eur,
                gross_margin_pct=margin_pct,
                install_hours_base=h_base_total,
                hourly_rate_ht=hourly_rate,
                tva_rate=tva_res["tva_rate"],
                rule_code=tva_res["rule_code"],
                agreement_status=agreement_info["status_label"],
                proof_chain=tva_res["proof_chain"],
                warnings=line_warnings,
            )
        )

    total_hours = round(total_pose_hours + total_depose_hours, 2)
    nb_jours = max(1, math.ceil(total_hours / (HOURS_PER_DAY_PERSON * req.nb_poseurs))) if total_hours > 0 else 1

    travel_min, travel_km, travel_src = resolve_travel(
        req.city or req.address,
        req.travel_minutes_override,
        req.travel_km_override,
    )
    if travel_min <= FREE_TRAVEL_MAX_MIN:
        travel_ht = 0.0
        travel_label = f"Absorbé ({travel_min} min ≤ {FREE_TRAVEL_MAX_MIN} min depuis Le Lion-d'Angers · {travel_src})"
    else:
        km_cost = (travel_km * 2.0 * nb_jours) * VEHICLE_COST_PER_KM
        poseur_cost = req.nb_poseurs * nb_jours * INSTALLER_TRAVEL_DAY_EUR
        travel_ht = round(km_cost + poseur_cost, 2)
        travel_label = f"Facturé ({travel_min} min > {FREE_TRAVEL_MAX_MIN} min · {travel_km:.0f} km AR × {nb_jours} j)"

    travel_hours_total = (travel_min * 2.0 / 60.0) * nb_jours * req.nb_poseurs
    meals_ht = round((total_hours + travel_hours_total) * MEAL_EUR_PER_HOUR_PERSON, 2)
    equip_key = req.equipment.lower() if req.equipment.lower() in EQUIPMENT_COSTS else "aucun"
    equipment_ht = EQUIPMENT_COSTS[equip_key]

    supplies_ht = round(sum(l.line_sale_ht for l in calculated_lines), 2)
    labor_ht = round(total_labor_ht, 2)
    energy_ht = round((supplies_ht + travel_ht) * ENERGY_SURCHARGE_PCT, 2)

    discount_ht = round(supplies_ht * (req.commercial_discount_pct / 100.0), 2)
    net_supplies_ht = round(supplies_ht - discount_ht, 2)
    ancillary_ht = round(travel_ht + meals_ht + equipment_ht + energy_ht, 2)

    # Multi-TVA proportional allocation across each line's TVA rate
    bucket_bases: dict[float, float] = {}
    base_weight_total = sum(l.line_sale_ht for l in calculated_lines)
    for l in calculated_lines:
        share = (l.line_sale_ht / base_weight_total) if base_weight_total > 0 else (1.0 / len(calculated_lines))
        line_net_sup = l.line_sale_ht * (1.0 - req.commercial_discount_pct / 100.0)
        line_lab = (l.install_hours_base * (1.0 + maj_acces + maj_centre + maj_depose)) * l.hourly_rate_ht
        line_anc = ancillary_ht * share
        bucket_bases[l.tva_rate] = bucket_bases.get(l.tva_rate, 0.0) + line_net_sup + line_lab + line_anc

    total_ht = round(net_supplies_ht + labor_ht + ancillary_ht, 2)
    tva_buckets: list[TvaBucket] = []
    sorted_rates = sorted(bucket_bases.keys())
    running_base = 0.0
    for idx, rate in enumerate(sorted_rates):
        if idx == len(sorted_rates) - 1:
            base_ht = round(total_ht - running_base, 2)
        else:
            base_ht = round(bucket_bases[rate], 2)
            running_base += base_ht
        tva_amt = round(base_ht * (rate / 100.0), 2)
        tva_buckets.append(
            TvaBucket(
                tva_rate=rate,
                base_ht=base_ht,
                tva_amount=tva_amt,
                total_ttc=round(base_ht + tva_amt, 2),
            )
        )

    total_tva = round(sum(b.tva_amount for b in tva_buckets), 2)
    total_ttc = round(total_ht + total_tva, 2)
    acompte_30_ttc = round(total_ttc * 0.30, 2)

    total_purchase_net = round(sum(l.line_purchase_net_ht for l in calculated_lines), 2)
    gross_margin_eur = round(net_supplies_ht - total_purchase_net, 2)
    gross_margin_pct = round((gross_margin_eur / net_supplies_ht) * 100, 1) if net_supplies_ht > 0 else 0.0

    requires_human_validation = True  # Guardrail: always requires Bruno's explicit validation

    return QuoteCalculationResponse(
        client_name=req.client_name,
        city=req.city,
        nb_poseurs=req.nb_poseurs,
        nb_jours=nb_jours,
        travel_minutes=travel_min,
        travel_km=travel_km,
        travel_rule_label=travel_label,
        equipment=equip_key,
        lines=calculated_lines,
        pose_hours=round(total_pose_hours, 2),
        depose_hours=round(total_depose_hours, 2),
        total_hours=total_hours,
        supplies_ht=supplies_ht,
        labor_ht=labor_ht,
        travel_ht=travel_ht,
        meals_ht=meals_ht,
        equipment_ht=equipment_ht,
        energy_ht=energy_ht,
        discount_ht=discount_ht,
        total_ht=total_ht,
        total_tva=total_tva,
        total_ttc=total_ttc,
        acompte_30_ttc=acompte_30_ttc,
        gross_margin_eur=gross_margin_eur,
        gross_margin_pct=gross_margin_pct,
        tva_buckets=tva_buckets,
        requires_human_validation=requires_human_validation,
        blocking_alerts=list(dict.fromkeys(blocking_alerts)),
        warnings=list(dict.fromkeys(warnings)),
        graph_proofs=list(dict.fromkeys(graph_proofs)),
    )
