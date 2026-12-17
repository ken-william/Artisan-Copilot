"""Écriture propre et sûre des fiches de gouvernance OKF (Markdown + YAML frontmatter) dans `data/okf/`."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from app.contracts import OkfAgreement, OkfProduct, OkfRule


def safe_slug(text: str) -> str:
    """Slug stable sans traversée de répertoire."""
    cleaned = re.sub(r"[^a-z0-9-]+", "_", (text or "").strip().lower()).strip("_-")
    if not cleaned:
        raise ValueError("Identifiant OKF vide ou invalide pour le nom de fichier.")
    return cleaned


def _resolve_target_path(okf_dir: Path, subdir: str, fallback_slug: str, okf_file: str = "") -> Path:
    folder = (okf_dir / subdir).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    if okf_file:
        candidate_name = Path(okf_file).name
        if candidate_name.endswith(".md") and "/" not in candidate_name and "\\" not in candidate_name and ".." not in candidate_name:
            resolved = (folder / candidate_name).resolve()
            if resolved.parent == folder:
                return resolved
    return (folder / f"{fallback_slug}.md").resolve()


def _dump_frontmatter(meta: dict[str, Any]) -> str:
    return "---\n" + yaml.dump(meta, allow_unicode=True, sort_keys=False, default_flow_style=False) + "---\n\n"


def save_okf_rule(okf_dir: Path, rule: OkfRule) -> Path:
    """Écrit ou met à jour une fiche règle dans `data/okf/rules/`."""
    slug = safe_slug(rule.id.lower())
    target = _resolve_target_path(okf_dir, "rules", slug, rule.okf_file)
    meta: dict[str, Any] = {
        "id": rule.id,
        "concept": "RegleRGE",
        "category_rule": rule.category_rule,
        "trigger_condition": rule.trigger_condition,
        "threshold_text": rule.threshold_text,
        "tva_rate": float(rule.tva_rate),
        "labor_surcharge_pct": float(rule.labor_surcharge_pct),
        "mandatory_mention": rule.mandatory_mention,
        "regulatory_source": rule.regulatory_source,
        "kind": rule.kind,
    }
    if rule.perf_kind:
        meta["perf_kind"] = rule.perf_kind
    if rule.perf_op:
        meta["perf_op"] = rule.perf_op
    if rule.perf_threshold is not None:
        meta["perf_threshold"] = float(rule.perf_threshold)
    if rule.applies_to:
        meta["applies_to"] = list(rule.applies_to)
    if rule.min_building_age_years is not None:
        meta["min_building_age_years"] = int(rule.min_building_age_years)
    if rule.trigger:
        meta["trigger"] = rule.trigger
    if rule.min_floor is not None:
        meta["min_floor"] = int(rule.min_floor)

    body = (
        f"# {rule.id} — {rule.category_rule}\n\n"
        f"- **Condition** : {rule.trigger_condition}\n"
        f"- **Seuil technique** : {rule.threshold_text or 'N/A'}\n"
        f"- **TVA applicable** : {rule.tva_rate:g} %\n"
        f"- **Majoration pose** : +{rule.labor_surcharge_pct:g} %\n"
        f"- **Mention obligatoire** : {rule.mandatory_mention or 'Aucune'}\n"
        f"- **Base légale** : {rule.regulatory_source or 'Référentiel interne'}\n"
    )
    target.write_text(_dump_frontmatter(meta) + body, encoding="utf-8")
    return target


def save_okf_agreement(okf_dir: Path, agreement: OkfAgreement) -> Path:
    """Écrit ou met à jour une fiche accord-cadre dans `data/okf/agreements/`."""
    slug = safe_slug(agreement.id or agreement.supplier)
    target = _resolve_target_path(okf_dir, "agreements", slug, agreement.okf_file)
    meta: dict[str, Any] = {
        "id": agreement.id or slug,
        "concept": "AccordCadre",
        "supplier": agreement.supplier,
        "active": bool(agreement.active),
        "discount_pct": float(agreement.discount_pct),
        "end_date": str(agreement.end_date or ""),
        "note": str(agreement.note or ""),
        "links": [f"fournisseur:{slug}"],
    }
    status_txt = "ACTIF" if agreement.active else "EXPIRÉ / INACTIF"
    body = (
        f"# Accord {agreement.supplier}\n\n"
        f"- **Statut** : {status_txt}\n"
        f"- **Remise négociée** : -{agreement.discount_pct:g} %\n"
        f"- **Date de fin** : {agreement.end_date or 'Non précisée'}\n"
        f"- **Note** : {agreement.note or 'Aucune'}\n"
    )
    target.write_text(_dump_frontmatter(meta) + body, encoding="utf-8")
    return target


def save_okf_product(okf_dir: Path, product: OkfProduct) -> Path:
    """Écrit ou met à jour une fiche produit dans `data/okf/products/`."""
    slug = safe_slug(product.id.lower())
    target = _resolve_target_path(okf_dir, "products", slug, product.okf_file)
    cat_slug = safe_slug(product.category or "menuiserie")
    sup_slug = safe_slug(product.supplier or "fournisseur")
    meta: dict[str, Any] = {
        "id": product.id,
        "concept": "Produit",
        "category": product.category,
        "supplier": product.supplier,
        "designation": product.designation,
        "standard_dimensions": product.standard_dimensions,
        "purchase_price_ht": float(product.purchase_price_ht),
        "margin_coeff": float(product.margin_coeff),
        "sale_price_ht": float(product.sale_price_ht),
        "install_hours": float(product.install_hours),
        "hourly_rate_ht": float(product.hourly_rate_ht),
        "uw_or_delta_r": float(product.uw_or_delta_r) if product.uw_or_delta_r is not None else None,
        "catalog_source": product.catalog_source,
        "links": [f"fournisseur:{sup_slug}", f"categorie:{cat_slug}"],
    }
    body = (
        f"# {product.id} — {product.designation}\n\n"
        f"- **Catégorie** : [[categorie:{cat_slug}|{product.category}]]\n"
        f"- **Fournisseur** : [[fournisseur:{sup_slug}|{product.supplier}]]\n"
        f"- **Tarif** : PA {product.purchase_price_ht:.2f} € HT × {product.margin_coeff:.2f} = {product.sale_price_ht:.2f} € HT\n"
        f"- **Pose** : {product.install_hours:g} h à {product.hourly_rate_ht:.2f} €/h HT\n"
        f"- **Performance thermique** : {product.uw_or_delta_r if product.uw_or_delta_r is not None else 'N/A'}\n"
        f"- **Source** : {product.catalog_source or 'Catalogue atelier'}\n"
    )
    target.write_text(_dump_frontmatter(meta) + body, encoding="utf-8")
    return target
