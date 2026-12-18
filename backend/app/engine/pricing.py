"""Moteur déterministe de chiffrage (Issue #4).

Règle d'or : le LLM ne calcule jamais un prix. Il structure la demande ; ce moteur calcule, et chaque
chiffre est rejouable (mêmes entrées -> mêmes sorties) et justifié (`proof_chain`, `graph_proofs`).

Ce qui vient du graphe de connaissances (donc des fiches OKF, jamais écrit ici) :
  taux de TVA et éligibilité RGE (seuils Uw / Ud / DeltaR), majorations de chantier (dépose, étage sans
  ascenseur, hyper-centre), remises des accords-cadres fournisseurs.

Ce qui est une HYPOTHÈSE de gestion fournie par l'équipe (constantes ci-dessous, hors feuille de règles du
référentiel Excel, à faire valider par Bruno) : seuil de trajet offert, coût km, indemnité poseur,
panier repas, barème de distances des villes, 7 h de travail par jour et par poseur.

Limites assumées (non modélisées) : location nacelle / échafaudage, supplément énergie, remise commerciale,
dérive des factures fournisseurs, condition Sw >= 0,3 de RGE-FEN-01, génération PDF.
"""
from __future__ import annotations

import math
import unicodedata

from app.contracts import (
    KnowledgeGraphProvider,
    OkfRule,
    QuoteCalculationRequest,
    QuoteCalculationResponse,
    QuoteLineResult,
    TvaBucket,
)

# --- Hypothèses de trajet (source : cadrage équipe, à valider avec Bruno) ---
DEPART_SITE = "Le Lion-d'Angers"
FREE_TRAVEL_MAX_MIN = 45
VEHICLE_COST_PER_KM = 0.65
INSTALLER_TRAVEL_DAY_EUR = 12.50
MEAL_EUR_PER_HOUR_PERSON = 2.00
HOURS_PER_DAY_PERSON = 7.0
DEFAULT_TRAVEL = (25, 25.0)  # ville inconnue : estimation signalée en alerte
ACOMPTE_RATE = 0.30

# Minutes et km (aller simple) depuis Le Lion-d'Angers.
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


def _norm(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()


def resolve_travel(city: str, minutes_override: int | None, km_override: float | None) -> tuple[int, float, bool]:
    """Renvoie (minutes, km aller simple, ville_connue)."""
    nc = _norm(city)
    known = next((v for k, v in LOCAL_TRAVEL_TABLE.items() if k in nc), None)
    base = known or DEFAULT_TRAVEL
    minutes = minutes_override if minutes_override is not None else base[0]
    km = km_override if km_override is not None else base[1]
    return minutes, km, known is not None or (minutes_override is not None and km_override is not None)


def _active_surcharges(req: QuoteCalculationRequest, rules: list[OkfRule]) -> list[OkfRule]:
    """Majorations de chantier déclenchées par la demande, lues dans les fiches du graphe."""
    active = []
    for r in rules:
        if r.kind != "majoration" or r.labor_surcharge_pct is None:
            continue
        if r.trigger == "depose_totale" and req.depose_totale:
            active.append(r)
        elif r.trigger == "etage_sans_ascenseur" and req.sans_ascenseur and req.etage >= (r.min_floor or 0):
            active.append(r)
        elif r.trigger == "hyper_centre" and req.hyper_centre:
            active.append(r)
    return active


class RulesPricingEngine:
    """Implémentation du contrat `PricingEngine` (règles métier + preuves)."""

    def calculate_quote(
        self,
        req: QuoteCalculationRequest,
        graph: KnowledgeGraphProvider,
    ) -> QuoteCalculationResponse:
        products = {p.id: p for p in graph.list_products()}
        surcharges = _active_surcharges(req, graph.list_rules())
        surcharge_pct = float(sum(r.labor_surcharge_pct or 0.0 for r in surcharges))

        alerts: list[str] = []
        blocking: list[str] = []
        proofs: list[str] = []
        for r in surcharges:
            proofs.append(f"{r.id} : +{r.labor_surcharge_pct:g} % sur le temps de pose (source : {r.okf_file})")
        if req.building_over_2y is None:
            blocking.append("Âge du logement inconnu : TVA 10 % provisoire, à confirmer avant tout envoi.")

        lines: list[QuoteLineResult] = []
        line_bases: list[float] = []
        line_rates: list[float] = []
        supplies = labor = cost = total_hours = 0.0

        for item in req.lines:
            res = graph.resolve_rge_tva(
                item.ref_product,
                building_over_2y=req.building_over_2y,
                is_commercial_local=item.is_commercial_local or req.is_commercial_local,
                custom_uw=item.custom_uw,
            )
            proofs.append(res.proof_chain)
            alerts.extend(res.warnings)
            prod = products.get(item.ref_product or "")

            if prod is None:
                blocking.append(f"'{item.designation}' : ouvrage sur-mesure ou référence inconnue, prix à établir par Bruno.")
                lines.append(QuoteLineResult(
                    ref_product=item.ref_product, designation=item.designation,
                    dimensions=item.dimensions or "À métrer", quantity=item.quantity,
                    unit_sale_ht=0.0, line_sale_ht=0.0, labor_ht=0.0,
                    tva_rate=res.tva_rate, rule_code=res.rule_code, proof_chain=res.proof_chain,
                ))
                line_bases.append(0.0)
                line_rates.append(res.tva_rate)
                continue

            agr = graph.check_supplier_agreement(prod.supplier)
            if agr.alert:
                alerts.append(agr.alert)

            hours = prod.install_hours * item.quantity
            line_supply = round(prod.sale_price_ht * item.quantity, 2)
            line_labor = round(hours * (1 + surcharge_pct / 100.0) * prod.hourly_rate_ht, 2)
            supplies += line_supply
            labor += line_labor
            total_hours += hours
            cost += prod.purchase_price_ht * (1 - agr.discount_pct / 100.0) * item.quantity
            lines.append(QuoteLineResult(
                ref_product=prod.id, designation=item.designation or prod.designation, supplier=prod.supplier,
                dimensions=item.dimensions or prod.standard_dimensions, quantity=item.quantity,
                unit_sale_ht=prod.sale_price_ht, line_sale_ht=line_supply, labor_ht=line_labor,
                tva_rate=res.tva_rate, rule_code=res.rule_code, proof_chain=res.proof_chain,
            ))
            line_bases.append(round(line_supply + line_labor, 2))
            line_rates.append(res.tva_rate)

        # --- trajet et repas (hypothèses configurables depuis Paramètres, défauts atelier Bruno) ---
        from app.services.runtime_config import runtime_config

        free_travel_max = int(runtime_config.free_travel_max_min)
        vehicle_km_cost = float(runtime_config.vehicle_cost_per_km)
        installer_day_eur = float(runtime_config.installer_travel_day_eur)
        meal_hour_eur = float(runtime_config.meal_eur_per_hour_person)
        hours_day_person = max(1.0, float(runtime_config.hours_per_day_person))
        acompte_ratio = float(runtime_config.acompte_rate_pct) / 100.0

        minutes, km, city_known = resolve_travel(req.city, req.travel_minutes_override, req.travel_km_override)
        if not city_known:
            alerts.append(f"Ville '{req.city}' absente du barème : trajet estimé à {minutes} min / {km:g} km, à confirmer.")
        nb_jours = max(1, math.ceil(total_hours / (hours_day_person * max(req.nb_poseurs, 1)))) if total_hours else 1
        travel = meals = 0.0
        if minutes > free_travel_max and total_hours:
            travel = round(km * 2 * nb_jours * vehicle_km_cost + req.nb_poseurs * nb_jours * installer_day_eur, 2)
            travel_hours = minutes * 2 / 60.0 * nb_jours * req.nb_poseurs
            meals = round((total_hours + travel_hours) * meal_hour_eur, 2)
            proofs.append(
                f"TRAJET : {minutes} min > {free_travel_max} min depuis {DEPART_SITE} -> facturé "
                f"({km:g} km AR x {nb_jours} j + panier repas)"
            )
        elif total_hours:
            proofs.append(f"TRAJET : {minutes} min <= {free_travel_max} min depuis {DEPART_SITE} -> offert")

        # --- TVA par ligne : frais de déplacement répartis au prorata, reste sur le dernier taux ---
        extras = round(travel + meals, 2)
        grouped: dict[float, float] = {}
        total_base = sum(line_bases)
        allocated = 0.0
        priced = [i for i, b in enumerate(line_bases) if b > 0]
        for idx, i in enumerate(priced):
            share = round(extras - allocated, 2) if idx == len(priced) - 1 else round(extras * line_bases[i] / total_base, 2)
            allocated += share
            grouped[line_rates[i]] = grouped.get(line_rates[i], 0.0) + line_bases[i] + share
        buckets = [
            TvaBucket(tva_rate=rate, base_ht=round(base, 2), tva_amount=round(base * rate / 100.0, 2))
            for rate, base in sorted(grouped.items())
        ]
        total_ht = round(sum(b.base_ht for b in buckets), 2)
        total_ttc = round(total_ht + sum(b.tva_amount for b in buckets), 2)
        margin = round(supplies - cost, 2)

        return QuoteCalculationResponse(
            client_name=req.client_name,
            city=req.city,
            supplies_ht=round(supplies, 2),
            labor_ht=round(labor, 2),
            travel_fee_ht=travel,
            meals_ht=meals,
            travel_minutes=minutes,
            labor_surcharge_pct=surcharge_pct,
            total_ht=total_ht,
            total_ttc=total_ttc,
            acompte_30_ttc=round(total_ttc * acompte_ratio, 2),
            gross_margin_eur=margin,
            gross_margin_pct=round(margin / supplies * 100, 1) if supplies else 0.0,
            tva_buckets=buckets,
            lines=lines,
            alerts=list(dict.fromkeys(alerts)),
            blocking_alerts=list(dict.fromkeys(blocking)),
            graph_proofs=list(dict.fromkeys(proofs)),
            requires_human_validation=True,  # aucun prix n'est envoyé sans la validation de Bruno
        )


# Compatibilité : `api/main.py` instancie ce nom depuis le socle.
StarterPricingEngine = RulesPricingEngine
