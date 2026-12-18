"""Chargeur des fiches OKF Markdown + YAML (`data/okf/`) et générateur de seed Cypher pour Neo4j."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from app.config import settings
from app.contracts import OkfAgreement, OkfProduct, OkfRule


@dataclass
class OkfBundle:
    products: dict[str, OkfProduct] = field(default_factory=dict)
    rules: dict[str, OkfRule] = field(default_factory=dict)
    agreements: dict[str, OkfAgreement] = field(default_factory=dict)


def _parse_frontmatter(path: Path, root_dir: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    if not raw.startswith("---"):
        return {}
    parts = raw.split("---", 2)
    if len(parts) < 3:
        return {}
    data = yaml.safe_load(parts[1]) or {}
    try:
        data["okf_file"] = str(path.relative_to(root_dir))
    except ValueError:
        data["okf_file"] = str(path)
    return data


def load_okf_bundle(okf_dir: Path | None = None, root_dir: Path | None = None) -> OkfBundle:
    base = okf_dir or settings.okf_dir
    root = root_dir or settings.root_dir
    bundle = OkfBundle()

    for pfile in sorted((base / "products").glob("*.md")):
        raw = _parse_frontmatter(pfile, root)
        if raw.get("id"):
            prod = OkfProduct(
                id=str(raw["id"]),
                category=str(raw.get("category", "")),
                supplier=str(raw.get("supplier", "")),
                designation=str(raw.get("designation", "")),
                standard_dimensions=str(raw.get("standard_dimensions", "")),
                purchase_price_ht=float(raw.get("purchase_price_ht", 0.0)),
                margin_coeff=float(raw.get("margin_coeff", 1.5)),
                sale_price_ht=float(raw.get("sale_price_ht", 0.0)),
                install_hours=float(raw.get("install_hours", 2.0)),
                hourly_rate_ht=float(raw.get("hourly_rate_ht", 55.0)),
                uw_or_delta_r=float(raw["uw_or_delta_r"]) if raw.get("uw_or_delta_r") is not None else None,
                catalog_source=str(raw.get("catalog_source", "")),
                okf_file=str(raw.get("okf_file", "")),
            )
            bundle.products[prod.id] = prod

    for rfile in sorted((base / "rules").glob("*.md")):
        raw = _parse_frontmatter(rfile, root)
        if raw.get("id"):
            rule = OkfRule(
                id=str(raw["id"]),
                category_rule=str(raw.get("category_rule", "")),
                trigger_condition=str(raw.get("trigger_condition", "")),
                threshold_text=str(raw.get("threshold_text", "")),
                tva_rate=float(raw.get("tva_rate", 20.0)),
                labor_surcharge_pct=float(raw.get("labor_surcharge_pct", 0.0)),
                mandatory_mention=str(raw.get("mandatory_mention", "")),
                regulatory_source=str(raw.get("regulatory_source", "")),
                okf_file=str(raw.get("okf_file", "")),
                kind=str(raw.get("kind", "")),
                perf_kind=str(raw.get("perf_kind", "")),
                perf_op=str(raw.get("perf_op", "")),
                perf_threshold=float(raw["perf_threshold"]) if raw.get("perf_threshold") is not None else None,
                applies_to=[str(c) for c in (raw.get("applies_to") or [])],
                min_building_age_years=(
                    int(raw["min_building_age_years"]) if raw.get("min_building_age_years") is not None else None
                ),
                trigger=str(raw.get("trigger", "")),
                min_floor=int(raw["min_floor"]) if raw.get("min_floor") is not None else None,
            )
            bundle.rules[rule.id] = rule

    for afile in sorted((base / "agreements").glob("*.md")):
        raw = _parse_frontmatter(afile, root)
        if raw.get("supplier"):
            agr = OkfAgreement(
                id=str(raw.get("id", raw["supplier"])),
                supplier=str(raw["supplier"]),
                active=bool(raw.get("active", False)),
                discount_pct=float(raw.get("discount_pct", 0.0)),
                end_date=str(raw.get("end_date", "")),
                note=str(raw.get("note", "")),
                okf_file=str(raw.get("okf_file", "")),
            )
            bundle.agreements[agr.supplier] = agr

    return bundle


def generate_cypher_seed(bundle: OkfBundle) -> str:
    """Génère les instructions Cypher `MERGE` prêtes à charger dans Neo4j (#3 — Harald)."""
    lines = ["// Seed Neo4j généré depuis les fiches OKF (data/okf/) — Issue #3 (Harald)"]
    for r in bundle.rules.values():
        cat = r.category_rule.replace("'", "\\'")
        lines.append(
            f"MERGE (r:RegleRGE {{id: '{r.id}'}}) "
            f"SET r.category_rule = '{cat}', r.tva_rate = {r.tva_rate};"
        )
    for a in bundle.agreements.values():
        sup = a.supplier.replace("'", "\\'")
        lines.append(
            f"MERGE (f:Fournisseur {{name: '{sup}'}}) "
            f"MERGE (a:AccordCadre {{id: '{a.id}'}}) "
            f"SET a.active = {'true' if a.active else 'false'}, a.discount_pct = {a.discount_pct}, a.end_date = '{a.end_date}' "
            f"MERGE (f)-[:A_NEGOCIE]->(a);"
        )
    for p in bundle.products.values():
        des = p.designation.replace("'", "\\'")
        cat = p.category.replace("'", "\\'")
        sup = p.supplier.replace("'", "\\'")
        lines.append(
            f"MERGE (p:Produit {{id: '{p.id}'}}) "
            f"SET p.designation = '{des}', p.sale_price_ht = {p.sale_price_ht}, "
            f"p.uw_or_delta_r = {p.uw_or_delta_r if p.uw_or_delta_r is not None else 'null'} "
            f"MERGE (c:Categorie {{name: '{cat}'}}) "
            f"MERGE (f:Fournisseur {{name: '{sup}'}}) "
            f"MERGE (p)-[:APPARTIENT_A]->(c) "
            f"MERGE (p)-[:FOURNI_PAR]->(f);"
        )
    return "\n".join(lines)
