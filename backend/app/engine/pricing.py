"""Moteur déterministe de chiffrage (Issue #4 — Harald).

Ce socle implémente le contrat `PricingEngine` avec un calcul de base propre utilisant les fiches
OKF pour que l'API et le front fonctionnent déjà.

TODO (#4 — Harald) : Compléter les règles métier pièges + écrire les 10+ tests unitaires
dans `backend/tests/test_business_rules.py` :
- TVA mixte par ligne (jamais une TVA moyenne sur le devis, ex: SCI Les Tilleuls 5,5 % + 20 %),
- Seuil ΔR strictement > 0,22 pour les volets (`RGE-VOLET-04`),
- Majorations chantier : dépose totale (+25 % temps pose), 3e étage sans ascenseur (+10 %), hyper-centre (+150 € HT),
- Règle trajet 45 min depuis Le Lion-d'Angers (offert <= 45 min, facturation km + panier repas si > 45 min),
- Bloquants devis : produit sur-mesure sans prix (`ref_product=None`) et logement d'âge inconnu,
- Avertissement accord fournisseur expiré (`Millet Portes & Fenêtres`).

Référence complète disponible sur la branche `sandbox/poc-complet`.
"""
from __future__ import annotations

from collections import defaultdict

from app.contracts import (
    KnowledgeGraphProvider,
    QuoteCalculationRequest,
    QuoteCalculationResponse,
    QuoteLineResult,
    TvaBucket,
)


class StarterPricingEngine:
    """Implémentation socle du contrat `PricingEngine` en attendant l'Issue #4 de Harald."""

    def calculate_quote(
        self,
        req: QuoteCalculationRequest,
        graph: KnowledgeGraphProvider,
    ) -> QuoteCalculationResponse:
        products_by_id = {p.id: p for p in graph.list_products()}
        supplies_ht = 0.0
        labor_ht = 0.0
        cost_ht = 0.0
        tva_groups: dict[float, float] = defaultdict(float)
        result_lines: list[QuoteLineResult] = []
        alerts: list[str] = []
        proofs: list[str] = []

        for item in req.lines:
            prod = products_by_id.get(item.ref_product or "")
            res = graph.resolve_rge_tva(
                item.ref_product,
                building_over_2y=req.building_over_2y,
                is_commercial_local=item.is_commercial_local or req.is_commercial_local,
                custom_uw=item.custom_uw,
            )
            proofs.append(res.proof_chain)
            alerts.extend(res.warnings)

            if prod is None:
                alerts.append(f"'{item.designation}' : référence sur-mesure à chiffrer (#4 Harald).")
                result_lines.append(
                    QuoteLineResult(
                        ref_product=item.ref_product,
                        designation=item.designation,
                        dimensions=item.dimensions or "À métrer",
                        quantity=item.quantity,
                        unit_sale_ht=0.0,
                        line_sale_ht=0.0,
                        tva_rate=res.tva_rate,
                        rule_code=res.rule_code,
                        proof_chain=res.proof_chain,
                    )
                )
                continue

            agr = graph.check_supplier_agreement(prod.supplier)
            if agr.alert and agr.alert not in alerts:
                alerts.append(agr.alert)

            line_supply_ht = round(prod.sale_price_ht * item.quantity, 2)
            # TODO (#4 Harald) : appliquer ici dépose totale (+25 %), étage sans ascenseur (+10 %),
            # hyper-centre (+150 €) et barème trajet > 45 min depuis Le Lion-d'Angers.
            depose_coeff = 1.25 if req.depose_totale else 1.0
            line_labor_ht = round(prod.install_hours * item.quantity * prod.hourly_rate_ht * depose_coeff, 2)
            line_total_ht = round(line_supply_ht + line_labor_ht, 2)

            supplies_ht += line_supply_ht
            labor_ht += line_labor_ht
            cost_ht += round(prod.purchase_price_ht * item.quantity, 2)
            tva_groups[res.tva_rate] += line_total_ht

            result_lines.append(
                QuoteLineResult(
                    ref_product=prod.id,
                    designation=item.designation or prod.designation,
                    supplier=prod.supplier,
                    dimensions=item.dimensions or prod.standard_dimensions,
                    quantity=item.quantity,
                    unit_sale_ht=prod.sale_price_ht,
                    line_sale_ht=line_supply_ht,
                    tva_rate=res.tva_rate,
                    rule_code=res.rule_code,
                    proof_chain=res.proof_chain,
                )
            )

        total_ht = round(supplies_ht + labor_ht, 2)
        tva_buckets = [
            TvaBucket(tva_rate=rate, base_ht=round(base, 2), tva_amount=round(base * (rate / 100.0), 2))
            for rate, base in sorted(tva_groups.items())
        ]
        total_ttc = round(total_ht + sum(b.tva_amount for b in tva_buckets), 2)
        gross_margin_eur = round(supplies_ht - cost_ht, 2)
        gross_margin_pct = round((gross_margin_eur / supplies_ht) * 100, 1) if supplies_ht else 0.0

        return QuoteCalculationResponse(
            client_name=req.client_name,
            city=req.city,
            supplies_ht=round(supplies_ht, 2),
            labor_ht=round(labor_ht, 2),
            travel_fee_ht=0.0,
            total_ht=total_ht,
            total_ttc=total_ttc,
            acompte_30_ttc=round(total_ttc * 0.30, 2),
            gross_margin_eur=gross_margin_eur,
            gross_margin_pct=gross_margin_pct,
            tva_buckets=tva_buckets,
            lines=result_lines,
            alerts=list(dict.fromkeys(alerts)),
            graph_proofs=list(dict.fromkeys(proofs)),
        )
