from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import networkx as nx
import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import (
    AuditLog,
    Installation,
    Product,
    Quote,
    RgeRule,
    SupplierAgreement,
    SupplierInvoice,
    SupplierInvoiceLine,
)
from app.etl.ingest import write_okf_bundle


CORE_CONCEPTS = [
    "Chantier",
    "Ouvrage",
    "Produit",
    "Categorie",
    "Fournisseur",
    "AccordCadre",
    "RegleRGE",
    "Devis",
    "Commercial",
    "FactureFournisseur",
    "PoseChantier",
]


def _slug(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", text.strip()).strip("_").lower() or "item"


def _parse_okf_file(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    if not raw.startswith("---"):
        return {}
    parts = raw.split("---", 2)
    if len(parts) < 3:
        return {}
    data = yaml.safe_load(parts[1]) or {}
    data["_okf_file"] = str(path.relative_to(settings.root_dir))
    return data


class ArtisanKnowledgeGraph:
    """Explicit business governance graph compiled from OKF Markdown+YAML files + SQL facts (zero vector RAG)."""

    def __init__(self, okf_dir: Path | None = None):
        self.okf_dir = okf_dir or settings.okf_dir
        self.graph = nx.DiGraph()
        self.products: dict[str, dict[str, Any]] = {}
        self.rules: dict[str, dict[str, Any]] = {}
        self.agreements: dict[str, dict[str, Any]] = {}

    def load(self, db: Session | None = None) -> None:
        self.graph.clear()
        self.products.clear()
        self.rules.clear()
        self.agreements.clear()

        for pfile in sorted((self.okf_dir / "products").glob("*.md")):
            data = _parse_okf_file(pfile)
            if data.get("id"):
                self.products[data["id"]] = data
        for rfile in sorted((self.okf_dir / "rules").glob("*.md")):
            data = _parse_okf_file(rfile)
            if data.get("id"):
                self.rules[data["id"]] = data
        for afile in sorted((self.okf_dir / "agreements").glob("*.md")):
            data = _parse_okf_file(afile)
            if data.get("supplier"):
                self.agreements[data["supplier"]] = data

        # Fallback from SQL if OKF files haven't been written yet
        if not self.products and db is not None:
            write_okf_bundle(db, self.okf_dir)
            self.load(db=None)
            return

        # 1. Core commercial actors
        for rep, role in [
            ("Bruno Lemétayer", "Co-dirigeant & Métreur"),
            ("Anaïs Beucher", "Chargée d'affaires B2C"),
            ("Nicolas Hibert", "Chargé d'affaires B2C"),
            ("Diego Verger", "Chargé d'affaires B2B"),
            ("Laurent Laisis", "Chargé d'affaires B2B"),
        ]:
            cid = f"Commercial:{_slug(rep)}"
            self.graph.add_node(cid, label="Commercial", name=rep, role=role)

        # 2. Rules
        for code, r in self.rules.items():
            rid = f"RegleRGE:{code}"
            self.graph.add_node(rid, label="RegleRGE", name=code, **r)

        # 3. Suppliers & Agreements
        for sup, a in self.agreements.items():
            sid = f"Fournisseur:{_slug(sup)}"
            aid = f"AccordCadre:{_slug(sup)}"
            self.graph.add_node(sid, label="Fournisseur", name=sup)
            self.graph.add_node(aid, label="AccordCadre", name=f"Accord {sup}", **a)
            self.graph.add_edge(sid, aid, relation="A_NEGOCIE")

        # 4. Products, Categories & Rule links
        for ref, p in self.products.items():
            pid = f"Produit:{ref}"
            cat = p.get("category", "Autre")
            cat_id = f"Categorie:{_slug(cat)}"
            sup = p.get("supplier", "Atelier Michel")
            sup_id = f"Fournisseur:{_slug(sup)}"

            self.graph.add_node(pid, label="Produit", name=ref, **p)
            if not self.graph.has_node(cat_id):
                self.graph.add_node(cat_id, label="Categorie", name=cat)
            if not self.graph.has_node(sup_id):
                self.graph.add_node(sup_id, label="Fournisseur", name=sup)

            self.graph.add_edge(pid, cat_id, relation="APPARTIENT_A")
            self.graph.add_edge(pid, sup_id, relation="FOURNI_PAR")

            # Link applicable RGE / TVA rule
            res = self.resolve_rge_tva(ref, building_over_2y=True)
            rid = f"RegleRGE:{res['rule_code']}"
            if self.graph.has_node(rid):
                self.graph.add_edge(pid, rid, relation="REGLE_PAR_DEFAUT")
                self.graph.add_edge(rid, cat_id, relation="S_APPLIQUE_A")

        # 5. Representative SQL operational extensions (FactureFournisseur, PoseChantier, Devis, Chantier, Ouvrage)
        if db is not None:
            for inv in db.scalars(select(SupplierInvoice)).all():
                fid = f"FactureFournisseur:{inv.invoice_number}"
                self.graph.add_node(
                    fid,
                    label="FactureFournisseur",
                    name=inv.invoice_number,
                    supplier=inv.supplier,
                    invoice_date=inv.invoice_date,
                    total_ht=inv.total_ht,
                )
                sup_id = f"Fournisseur:{_slug(inv.supplier)}"
                if not self.graph.has_node(sup_id):
                    self.graph.add_node(sup_id, label="Fournisseur", name=inv.supplier)
                self.graph.add_edge(fid, sup_id, relation="EMISE_PAR")
                for line in db.scalars(
                    select(SupplierInvoiceLine).where(
                        SupplierInvoiceLine.invoice_number == inv.invoice_number
                    )
                ).all():
                    # Link invoice line to canonical product family if matched
                    for ref in self.products:
                        if (
                            ("FEN-PVC-2V" == line.canonical_ref and "PVC-FEN" in ref)
                            or ("FEN-ALU-1V" == line.canonical_ref and "KL-FEN-ALU" in ref)
                            or ("BAIE-ALU-240" == line.canonical_ref and "KL-BAIE-ALU-02" == ref)
                            or ("PF-PVC" == line.canonical_ref and "PVC-PORTE-FEN" in ref)
                            or ("PE-ALU" == line.canonical_ref and "KL-PORTE-ALU" in ref)
                            or ("VR-ELEC" == line.canonical_ref and "VR-ELEC-SOMFY" in ref)
                            or ("FEN-BOIS-2V" == line.canonical_ref and "BOIS-FEN" in ref)
                        ):
                            self.graph.add_edge(
                                fid,
                                f"Produit:{ref}",
                                relation="CONSTATE_PRIX",
                                drift_pct=line.drift_pct,
                            )

            for q in db.scalars(select(Quote).limit(8)).all():
                qid = f"Devis:{q.quote_number or q.id}"
                chid = f"Chantier:{_slug(q.client_name + '_' + q.city)}"
                oid = f"Ouvrage:{_slug((q.object_summary or 'menuiserie')[:40])}_{q.id}"
                self.graph.add_node(qid, label="Devis", name=q.quote_number, status=q.status, total_ht=q.total_ht)
                self.graph.add_node(chid, label="Chantier", name=f"{q.client_name} ({q.city})")
                self.graph.add_node(oid, label="Ouvrage", name=q.object_summary[:80])
                self.graph.add_edge(qid, chid, relation="CHIFFRE")
                self.graph.add_edge(chid, oid, relation="CONTIENT")
                self.graph.add_edge("Commercial:bruno_lem_tayer" if self.graph.has_node("Commercial:bruno_lem_tayer") else "Commercial:bruno_lemetayer", qid, relation="VALIDE")

            for inst in db.scalars(select(Installation).where(Installation.overrun_hours > 0).limit(6)).all():
                pid_pose = f"PoseChantier:{inst.id}"
                chid = f"Chantier:{_slug(inst.client_name + '_' + inst.city)}"
                self.graph.add_node(
                    pid_pose,
                    label="PoseChantier",
                    name=f"{inst.week} · {inst.client_name}",
                    planned=inst.planned_hours,
                    actual=inst.actual_hours,
                    overrun=inst.overrun_hours,
                    note=inst.note,
                )
                if not self.graph.has_node(chid):
                    self.graph.add_node(chid, label="Chantier", name=f"{inst.client_name} ({inst.city})")
                self.graph.add_edge(pid_pose, chid, relation="REALISE_SUR")

    def resolve_rge_tva(
        self,
        product_ref: str | None,
        building_over_2y: bool | None,
        is_commercial_local: bool = False,
        custom_uw: float | None = None,
        category_override: str | None = None,
    ) -> dict[str, Any]:
        prod = self.products.get(product_ref or "") if product_ref else None
        category = (prod.get("category") if prod else category_override) or "Fenêtres"
        uw = custom_uw if custom_uw is not None else (prod.get("uw_or_delta_r") if prod else None)
        warnings: list[str] = []

        if is_commercial_local or "agencement" in category.lower():
            rule_code = "TVA-NEUF-AGENC-06"
            eligible = False
        elif building_over_2y is False:
            rule_code = "TVA-NEUF-AGENC-06"
            eligible = False
        elif building_over_2y is None:
            rule_code = "TVA-RENO-STD-05"
            eligible = False
            warnings.append("Âge du logement non précisé (> 2 ans ?) : TVA 10 % provisoire appliquée.")
        else:
            cat_l = category.lower()
            if "baie" in cat_l:
                eligible = uw is not None and uw <= 1.40
                rule_code = "RGE-BAIE-02" if eligible else "TVA-RENO-STD-05"
            elif "porte" in cat_l and "fen" not in cat_l:
                eligible = uw is not None and uw <= 1.40
                rule_code = "RGE-PORTE-03" if eligible else "TVA-RENO-STD-05"
            elif "volet" in cat_l:
                eligible = uw is not None and uw > 0.22
                if uw == 0.22:
                    warnings.append(
                        f"{product_ref} : ΔR = 0,22 m²K/W exactement égal au seuil (RGE-VOLET-04 exige strictement > 0,22) — TVA 10 % retenue par prudence."
                    )
                rule_code = "RGE-VOLET-04" if eligible else "TVA-RENO-STD-05"
            else:
                eligible = uw is not None and uw <= 1.30
                rule_code = "RGE-FEN-01" if eligible else "TVA-RENO-STD-05"

        rule = self.rules.get(rule_code, {})
        tva_rate = float(rule.get("tva_rate", 20.0 if rule_code == "TVA-NEUF-AGENC-06" else (10.0 if rule_code == "TVA-RENO-STD-05" else 5.5)))
        source = rule.get("regulatory_source", "CGI")
        mention = rule.get("mandatory_mention", "")
        okf_src = rule.get("_okf_file", f"data/okf/rules/{_slug(rule_code)}.md")
        proof = (
            f"{product_ref or 'Sur-mesure'} ({category}, perf={uw if uw is not None else 'N/A'}) "
            f"→ {rule_code} (TVA {tva_rate:.1f} %, source: {source} | {okf_src})"
        )
        return {
            "rule_code": rule_code,
            "tva_rate": tva_rate,
            "eligible_rge": eligible,
            "mandatory_mention": mention,
            "regulatory_source": source,
            "okf_source": okf_src,
            "proof_chain": proof,
            "warnings": warnings,
        }

    def check_supplier_agreement(self, supplier: str) -> dict[str, Any]:
        if "atelier michel" in supplier.lower():
            return {
                "supplier": supplier,
                "active": True,
                "discount_pct": 0.0,
                "end_date": None,
                "status_label": "Fabrication interne",
                "alert": None,
            }
        # Exact or fuzzy match
        agreement = self.agreements.get(supplier)
        if not agreement:
            for k, v in self.agreements.items():
                if k.lower() in supplier.lower() or supplier.lower() in k.lower():
                    agreement = v
                    break
        if not agreement:
            return {
                "supplier": supplier,
                "active": False,
                "discount_pct": 0.0,
                "end_date": None,
                "status_label": "Hors accord-cadre",
                "alert": f"{supplier} : aucun accord-cadre référencé.",
            }
        active = bool(agreement.get("active", False))
        disc = float(agreement.get("discount_pct", 0.0))
        end_date = str(agreement.get("end_date", ""))
        if not active:
            return {
                "supplier": supplier,
                "active": False,
                "discount_pct": 0.0,
                "end_date": end_date,
                "status_label": f"Accord EXPIRÉ ({end_date})",
                "alert": f"{supplier} : accord-cadre expiré depuis le {end_date} (remise 0 %).",
            }
        return {
            "supplier": supplier,
            "active": True,
            "discount_pct": disc,
            "end_date": end_date,
            "status_label": f"Accord actif (-{disc:.0f} % jusqu'au {end_date})",
            "alert": None,
        }

    def upsert_product_okf(self, db: Session, payload: dict[str, Any]) -> dict[str, Any]:
        ref = payload["ref_product"].strip()
        prod = db.get(Product, ref)
        if prod is None:
            prod = Product(
                ref_product=ref,
                category=payload["category"],
                supplier=payload["supplier"],
                designation=payload["designation"],
                standard_dimensions=payload.get("standard_dimensions", ""),
                purchase_price_ht=float(payload["purchase_price_ht"]),
                margin_coeff=float(payload.get("margin_coeff", 1.5)),
                sale_price_ht=float(payload["sale_price_ht"]),
                install_hours=float(payload.get("install_hours", 2.0)),
                hourly_rate_ht=float(payload.get("hourly_rate_ht", 55.0)),
                uw_or_delta_r=payload.get("uw_or_delta_r"),
                catalog_source=payload.get("catalog_source", "Admin Copilote"),
            )
            db.add(prod)
        else:
            for field in (
                "category",
                "supplier",
                "designation",
                "standard_dimensions",
                "purchase_price_ht",
                "margin_coeff",
                "sale_price_ht",
                "install_hours",
                "hourly_rate_ht",
                "uw_or_delta_r",
                "catalog_source",
            ):
                if field in payload and payload[field] is not None:
                    setattr(prod, field, payload[field])
        db.add(
            AuditLog(
                action="admin_upsert_product_okf",
                actor=payload.get("actor", "Bruno"),
                target=ref,
                detail=f"PA={prod.purchase_price_ht}€, PV={prod.sale_price_ht}€, Uw={prod.uw_or_delta_r}",
            )
        )
        db.commit()
        write_okf_bundle(db, self.okf_dir)
        self.load(db)
        return self.products[ref]

    def upsert_rule_okf(self, db: Session, payload: dict[str, Any]) -> dict[str, Any]:
        code = payload["code"].strip()
        rule = db.get(RgeRule, code)
        if rule is None:
            rule = RgeRule(
                code=code,
                category_rule=payload["category_rule"],
                trigger_condition=payload["trigger_condition"],
                threshold_text=payload.get("threshold_text", ""),
                tva_rate=float(payload["tva_rate"]),
                labor_surcharge_pct=float(payload.get("labor_surcharge_pct", 0.0)),
                mandatory_mention=payload.get("mandatory_mention", ""),
                regulatory_source=payload.get("regulatory_source", "Gouvernance Admin"),
            )
            db.add(rule)
        else:
            for field in (
                "category_rule",
                "trigger_condition",
                "threshold_text",
                "tva_rate",
                "labor_surcharge_pct",
                "mandatory_mention",
                "regulatory_source",
            ):
                if field in payload and payload[field] is not None:
                    setattr(rule, field, payload[field])
        db.add(
            AuditLog(
                action="admin_upsert_rule_okf",
                actor=payload.get("actor", "Bruno"),
                target=code,
                detail=f"TVA={rule.tva_rate}%, Seuil={rule.threshold_text}",
            )
        )
        db.commit()
        write_okf_bundle(db, self.okf_dir)
        self.load(db)
        return self.rules[code]

    def export_cypher(self) -> str:
        stmts: list[str] = ["// Export Cypher Neo4j — Graphe OKF Les Ateliers Michel"]
        for nid, attrs in self.graph.nodes(data=True):
            label = attrs.get("label", "Concept")
            name = str(attrs.get("name", nid)).replace("'", "\\'")
            safe_id = nid.replace("'", "\\'")
            stmts.append(f"MERGE (n:{label} {{id: '{safe_id}', name: '{name}'}});")
        for u, v, attrs in self.graph.edges(data=True):
            rel = attrs.get("relation", "RELIE_A")
            u_safe = u.replace("'", "\\'")
            v_safe = v.replace("'", "\\'")
            stmts.append(
                f"MATCH (a {{id: '{u_safe}'}}), (b {{id: '{v_safe}'}}) MERGE (a)-[:{rel}]->(b);"
            )
        return "\n".join(stmts)

    def to_json(self) -> dict[str, Any]:
        nodes = [
            {
                "id": nid,
                "label": attrs.get("label", "Concept"),
                "name": attrs.get("name", nid),
                "meta": {k: v for k, v in attrs.items() if k not in ("label", "name") and isinstance(v, (str, int, float, bool))},
            }
            for nid, attrs in self.graph.nodes(data=True)
        ]
        edges = [
            {"source": u, "target": v, "relation": attrs.get("relation", "RELIE_A")}
            for u, v, attrs in self.graph.edges(data=True)
        ]
        concepts_present = sorted({n["label"] for n in nodes})
        return {
            "nodes": nodes,
            "edges": edges,
            "stats": {
                "node_count": len(nodes),
                "edge_count": len(edges),
                "concepts": concepts_present,
            },
        }
