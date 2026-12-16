"""Fournisseur de graphe de connaissances OKF -> Neo4j & Cypher (Issue #3 — Harald).

- `OkfGraphProvider` lit directement les fiches `data/okf/` pour alimenter l'API, l'Agent ADK
  et l'écran `Règles & transparence` dès maintenant (mode zéro dépendance Neo4j).
- `Neo4jKnowledgeGraphProvider` expose la structure cible à compléter par Harald avec le
  driver Python `neo4j` (`NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`) et des requêtes Cypher réelles.

Référence complète d'inspiration sur `sandbox/poc-complet`.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from app.config import settings
from app.contracts import (
    OkfAgreement,
    OkfProduct,
    OkfRule,
    RuleResolution,
    SupplierAgreementStatus,
)
from app.graph.okf_loader import OkfBundle, generate_cypher_seed, load_okf_bundle


class OkfGraphProvider:
    """Socle actif lu depuis les fiches OKF (compatible avec le protocole `KnowledgeGraphProvider`)."""

    def __init__(self, okf_dir: Path | None = None):
        self.okf_dir = okf_dir or settings.okf_dir
        self.bundle = OkfBundle()

    def load(self) -> None:
        self.bundle = load_okf_bundle(self.okf_dir, settings.root_dir)

    def list_products(self) -> list[OkfProduct]:
        return list(self.bundle.products.values())

    def list_rules(self) -> list[OkfRule]:
        return list(self.bundle.rules.values())

    def list_agreements(self) -> list[OkfAgreement]:
        return list(self.bundle.agreements.values())

    def resolve_rge_tva(
        self,
        product_ref: str | None,
        building_over_2y: bool | None = True,
        is_commercial_local: bool = False,
        custom_uw: float | None = None,
    ) -> RuleResolution:
        prod = self.bundle.products.get(product_ref or "") if product_ref else None
        category = prod.category if prod else "Fenêtres"
        uw = custom_uw if custom_uw is not None else (prod.uw_or_delta_r if prod else None)
        warnings: list[str] = []

        if is_commercial_local or "agencement" in category.lower() or building_over_2y is False:
            rule_code = "TVA-NEUF-AGENC-06"
            eligible = False
        elif building_over_2y is None:
            rule_code = "TVA-RENO-STD-05"
            eligible = False
            warnings.append("Âge du logement à confirmer (> 2 ans ?) : TVA 10 % provisoire appliquée.")
        else:
            cat_l = category.lower()
            if "baie" in cat_l:
                eligible = uw is not None and uw <= 1.40
                rule_code = "RGE-BAIE-02" if eligible else "TVA-RENO-STD-05"
            elif "volet" in cat_l:
                eligible = uw is not None and uw > 0.22
                if uw == 0.22:
                    warnings.append(
                        f"{product_ref} : ΔR = 0,22 m²K/W exactement égal au seuil (RGE-VOLET-04 exige strictement > 0,22)."
                    )
                rule_code = "RGE-VOLET-04" if eligible else "TVA-RENO-STD-05"
            else:
                eligible = uw is not None and uw <= 1.30
                rule_code = "RGE-FEN-01" if eligible else "TVA-RENO-STD-05"

        rule = self.bundle.rules.get(rule_code)
        tva_rate = rule.tva_rate if rule else (20.0 if rule_code == "TVA-NEUF-AGENC-06" else (10.0 if rule_code == "TVA-RENO-STD-05" else 5.5))
        source = rule.regulatory_source if rule else "CGI Art. 278-0 bis A"
        mention = rule.mandatory_mention if rule else ""
        okf_src = rule.okf_file if rule else f"data/okf/rules/{rule_code.lower()}.md"
        proof = (
            f"{product_ref or 'Sur-mesure'} ({category}, perf={uw if uw is not None else 'N/A'}) "
            f"-> {rule_code} (TVA {tva_rate:.1f} %, source: {source} | {okf_src})"
        )
        return RuleResolution(
            product_ref=product_ref,
            rule_code=rule_code,
            tva_rate=tva_rate,
            eligible_rge=eligible,
            mandatory_mention=mention,
            regulatory_source=source,
            okf_source=okf_src,
            proof_chain=proof,
            warnings=warnings,
        )

    def check_supplier_agreement(self, supplier: str) -> SupplierAgreementStatus:
        agr = self.bundle.agreements.get(supplier)
        if not agr:
            for k, v in self.bundle.agreements.items():
                if k.lower() in supplier.lower() or supplier.lower() in k.lower():
                    agr = v
                    break
        if not agr:
            return SupplierAgreementStatus(
                supplier=supplier,
                active=False,
                discount_pct=0.0,
                status_label="Hors accord-cadre",
                alert=f"{supplier} : aucun accord-cadre référencé.",
            )
        if not agr.active:
            return SupplierAgreementStatus(
                supplier=supplier,
                active=False,
                discount_pct=0.0,
                end_date=agr.end_date,
                status_label=f"EXPIRÉ ({agr.end_date})",
                alert=f"Accord-cadre {supplier} expiré le {agr.end_date} — tarification hors remise.",
            )
        return SupplierAgreementStatus(
            supplier=supplier,
            active=True,
            discount_pct=agr.discount_pct,
            end_date=agr.end_date,
            status_label=f"Actif (-{agr.discount_pct:.0f} %, fin {agr.end_date})",
            alert=None,
        )

    def export_cypher(self) -> str:
        return generate_cypher_seed(self.bundle)

    def to_graph_summary(self) -> dict[str, Any]:
        nodes: list[dict[str, Any]] = []
        edges: list[dict[str, Any]] = []
        for r in self.bundle.rules.values():
            nodes.append({"id": f"RegleRGE:{r.id}", "label": "RegleRGE", "name": r.id, "tva_rate": r.tva_rate})
        for a in self.bundle.agreements.values():
            nodes.append({"id": f"Fournisseur:{a.supplier}", "label": "Fournisseur", "name": a.supplier})
            nodes.append({"id": f"AccordCadre:{a.id}", "label": "AccordCadre", "name": f"Accord {a.supplier}", "active": a.active, "discount_pct": a.discount_pct})
            edges.append({"source": f"Fournisseur:{a.supplier}", "target": f"AccordCadre:{a.id}", "relation": "A_NEGOCIE"})
        for p in self.bundle.products.values():
            nodes.append({"id": f"Produit:{p.id}", "label": "Produit", "name": p.id, "designation": p.designation, "category": p.category})
            res = self.resolve_rge_tva(p.id, building_over_2y=True)
            edges.append({"source": f"Produit:{p.id}", "target": f"Fournisseur:{p.supplier}", "relation": "FOURNI_PAR"})
            edges.append({"source": f"Produit:{p.id}", "target": f"RegleRGE:{res.rule_code}", "relation": "REGLE_PAR_DEFAUT"})
        return {
            "backend": "okf-markdown",
            "nodes": nodes,
            "edges": edges,
            "stats": {
                "products": len(self.bundle.products),
                "rules": len(self.bundle.rules),
                "agreements": len(self.bundle.agreements),
                "node_count": len(nodes),
                "edge_count": len(edges),
            },
        }


class Neo4jKnowledgeGraphProvider(OkfGraphProvider):
    """Squelette Neo4j prêt pour l'Issue #3 (Harald).

    TODO (#3 — Harald) :
    1. Installer le groupe optionnel `uv pip install -e .[neo4j]` (driver `neo4j`).
    2. Dans `load()`, ouvrir `GraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password))`
       et exécuter les requêtes Cypher de `generate_cypher_seed(self.bundle)`.
    3. Surcharger `resolve_rge_tva()` et `check_supplier_agreement()` avec des requêtes `MATCH (...) RETURN ...` Cypher.
    """

    def __init__(self, okf_dir: Path | None = None):
        super().__init__(okf_dir=okf_dir)
        self.neo4j_uri = settings.neo4j_uri
        self.neo4j_configured = bool(settings.neo4j_password)
