"""Graphe de connaissances des Ateliers Michel : fiches OKF -> Neo4j + requêtes Cypher (Issue #3).

Principe : la CONNAISSANCE vit dans les fiches `data/okf/` (Markdown + YAML, versionnées dans Git),
y compris les seuils chiffrés des règles RGE (`perf_op`, `perf_threshold`, `applies_to`...).
Aucun seuil n'est écrit en dur dans ce fichier : si Bruno change `perf_threshold` d'une règle
et recharge le graphe, la décision change sans toucher au code.

- `OkfGraphProvider` : lit les fiches en mémoire (mode sans base, utilisé par la CI et en secours).
- `Neo4jKnowledgeGraphProvider` : charge les mêmes fiches dans Neo4j (`MERGE`, idempotent) et
  pose les questions du métier en Cypher. Sans `NEO4J_PASSWORD`, ou si Neo4j est injoignable,
  il retombe sur le mode mémoire sans planter l'API.
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable

from app.config import settings
from app.contracts import (
    OkfAgreement,
    OkfProduct,
    OkfRule,
    RuleResolution,
    SupplierAgreementStatus,
)
from app.graph.okf_loader import OkfBundle, load_okf_bundle

logger = logging.getLogger("artisan.graph")

# Un accord qui finit dans moins de 30 jours déclenche une alerte (la remise reste appliquée jusque-là).
EXPIRY_WARNING_DAYS = 30
# La fabrication maison n'est pas un fournisseur : pas d'accord-cadre attendu, donc pas d'alerte.
INTERNAL_SUPPLIER_PREFIX = "atelier michel"

# --- Requêtes Cypher du métier (exposées telles quelles dans l'écran « Règles & transparence ») ---
CONSTRAINTS = [
    "CREATE CONSTRAINT produit_id IF NOT EXISTS FOR (p:Produit) REQUIRE p.id IS UNIQUE",
    "CREATE CONSTRAINT regle_id IF NOT EXISTS FOR (r:RegleRGE) REQUIRE r.id IS UNIQUE",
    "CREATE CONSTRAINT accord_id IF NOT EXISTS FOR (a:AccordCadre) REQUIRE a.id IS UNIQUE",
    "CREATE CONSTRAINT fournisseur_nom IF NOT EXISTS FOR (f:Fournisseur) REQUIRE f.name IS UNIQUE",
    "CREATE CONSTRAINT categorie_nom IF NOT EXISTS FOR (c:Categorie) REQUIRE c.name IS UNIQUE",
]

Q_ELIGIBILITY_RULE = """\
MATCH (r:RegleRGE {kind: 'eligibility'})-[:S_APPLIQUE_A]->(:Categorie {name: $category})
WHERE $perf IS NOT NULL
  AND ((r.perf_op = '<=' AND $perf <= r.perf_threshold)
    OR (r.perf_op = '>'  AND $perf >  r.perf_threshold))
RETURN r.id AS id
ORDER BY r.tva_rate ASC, r.id
LIMIT 1"""

Q_AGREEMENT_EXACT = """\
MATCH (f:Fournisseur {name: $supplier})-[:A_NEGOCIE]->(a:AccordCadre)
RETURN a.id AS id, f.name AS supplier, a.active AS active, a.discount_pct AS discount_pct,
       a.end_date AS end_date, a.note AS note
LIMIT 1"""

Q_AGREEMENT_LOOSE = """\
MATCH (f:Fournisseur)-[:A_NEGOCIE]->(a:AccordCadre)
WHERE toLower(f.name) CONTAINS toLower($supplier) OR toLower($supplier) CONTAINS toLower(f.name)
RETURN a.id AS id, f.name AS supplier, a.active AS active, a.discount_pct AS discount_pct,
       a.end_date AS end_date, a.note AS note
LIMIT 1"""

NAMED_QUERIES = {
    "regle_applicable": Q_ELIGIBILITY_RULE,
    "accord_fournisseur": Q_AGREEMENT_EXACT,
}


# --------------------------------------------------------------------------------------------
# Seed Neo4j : une seule source (statements paramétrés), utilisée pour charger ET pour exporter
# --------------------------------------------------------------------------------------------
Statement = tuple[str, dict[str, Any]]


def build_seed(bundle: OkfBundle) -> list[Statement]:
    """Instructions Cypher `MERGE` (idempotentes) qui reconstruisent tout le graphe depuis les fiches."""
    stmts: list[Statement] = []
    for r in bundle.rules.values():
        stmts.append((
            "MERGE (r:RegleRGE {id: $id}) "
            "SET r.category_rule = $category_rule, r.tva_rate = $tva_rate, r.kind = $kind, "
            "r.perf_kind = $perf_kind, r.perf_op = $perf_op, r.perf_threshold = $perf_threshold, "
            "r.min_building_age_years = $min_age, r.labor_surcharge_pct = $labor, r.trigger = $trigger, "
            "r.min_floor = $min_floor, r.regulatory_source = $source, r.okf_file = $okf_file",
            {
                "id": r.id, "category_rule": r.category_rule, "tva_rate": r.tva_rate, "kind": r.kind or None,
                "perf_kind": r.perf_kind or None, "perf_op": r.perf_op or None, "perf_threshold": r.perf_threshold,
                "min_age": r.min_building_age_years, "labor": r.labor_surcharge_pct, "trigger": r.trigger or None,
                "min_floor": r.min_floor, "source": r.regulatory_source, "okf_file": r.okf_file,
            },
        ))
        for cat in r.applies_to:
            stmts.append((
                "MATCH (r:RegleRGE {id: $id}) MERGE (c:Categorie {name: $cat}) MERGE (r)-[:S_APPLIQUE_A]->(c)",
                {"id": r.id, "cat": cat},
            ))
    for a in bundle.agreements.values():
        stmts.append((
            "MERGE (f:Fournisseur {name: $supplier}) MERGE (a:AccordCadre {id: $id}) "
            "SET a.active = $active, a.discount_pct = $discount, a.end_date = $end_date, a.note = $note, "
            "a.okf_file = $okf_file MERGE (f)-[:A_NEGOCIE]->(a)",
            {
                "supplier": a.supplier, "id": a.id, "active": a.active, "discount": a.discount_pct,
                "end_date": a.end_date, "note": a.note, "okf_file": a.okf_file,
            },
        ))
    for p in bundle.products.values():
        stmts.append((
            "MERGE (p:Produit {id: $id}) "
            "SET p.designation = $designation, p.sale_price_ht = $sale, p.purchase_price_ht = $purchase, "
            "p.install_hours = $hours, p.hourly_rate_ht = $rate, p.perf = $perf, p.okf_file = $okf_file "
            "MERGE (c:Categorie {name: $category}) MERGE (f:Fournisseur {name: $supplier}) "
            "MERGE (p)-[:APPARTIENT_A]->(c) MERGE (p)-[:FOURNI_PAR]->(f)",
            {
                "id": p.id, "designation": p.designation, "sale": p.sale_price_ht, "purchase": p.purchase_price_ht,
                "hours": p.install_hours, "rate": p.hourly_rate_ht, "perf": p.uw_or_delta_r,
                "okf_file": p.okf_file, "category": p.category, "supplier": p.supplier,
            },
        ))
    return stmts


def _literal(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(_literal(v) for v in value) + "]"
    text = str(value).replace("\\", "\\\\").replace("'", "\\'").replace("\n", " ")
    return f"'{text}'"


def render_cypher(statements: list[Statement]) -> str:
    """Texte Cypher lisible (paramètres remplacés par leurs valeurs) : export et affichage dans l'écran Règles."""
    lines = ["// Graphe Artisan-Copilot généré depuis les fiches OKF (data/okf/)"]
    lines += [c + ";" for c in CONSTRAINTS]
    for cypher, params in statements:
        lines.append(re.sub(r"\$(\w+)", lambda m: _literal(params[m.group(1)]), cypher) + ";")
    return "\n".join(lines)


def _parse_date(text: str) -> date | None:
    try:
        return datetime.strptime(text[:10], "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


class OkfGraphProvider:
    """Graphe en mémoire lu depuis les fiches OKF (compatible avec `KnowledgeGraphProvider`)."""

    backend = "okf-markdown"

    def __init__(self, okf_dir: Path | None = None, today: date | None = None):
        self.okf_dir = okf_dir or settings.okf_dir
        self.bundle = OkfBundle()
        self._today = today  # injectable pour des tests déterministes

    @property
    def today(self) -> date:
        return self._today or date.today()

    # ----- chargement et lecture simple -----
    def load(self) -> None:
        self.bundle = load_okf_bundle(self.okf_dir, settings.root_dir)

    def list_products(self) -> list[OkfProduct]:
        return list(self.bundle.products.values())

    def list_rules(self) -> list[OkfRule]:
        return list(self.bundle.rules.values())

    def list_agreements(self) -> list[OkfAgreement]:
        return list(self.bundle.agreements.values())

    # ----- les deux questions posées au graphe (surchargées en Cypher par Neo4j) -----
    def _find_eligibility_rule(self, category: str | None, perf: float | None) -> OkfRule | None:
        if category is None or perf is None:
            return None
        candidates = []
        for r in self.bundle.rules.values():
            if r.kind != "eligibility" or category not in r.applies_to or r.perf_threshold is None:
                continue
            ok = perf <= r.perf_threshold if r.perf_op == "<=" else perf > r.perf_threshold
            if ok:
                candidates.append(r)
        return min(candidates, key=lambda r: (r.tva_rate, r.id)) if candidates else None

    def _find_agreement(self, supplier: str) -> OkfAgreement | None:
        agr = self.bundle.agreements.get(supplier)
        if agr:
            return agr
        low = supplier.lower()
        for name, v in self.bundle.agreements.items():
            if name.lower() in low or low in name.lower():
                return v
        return None

    def _rule_of_kind(self, kind: str) -> OkfRule | None:
        return next((r for r in self.bundle.rules.values() if r.kind == kind), None)

    # ----- décision TVA / RGE -----
    def resolve_rge_tva(
        self,
        product_ref: str | None,
        building_over_2y: bool | None = True,
        is_commercial_local: bool = False,
        custom_uw: float | None = None,
    ) -> RuleResolution:
        prod = self.bundle.products.get(product_ref or "") if product_ref else None
        category = prod.category if prod else None
        perf = custom_uw if custom_uw is not None else (prod.uw_or_delta_r if prod else None)
        normal, fallback = self._rule_of_kind("normal_rate"), self._rule_of_kind("fallback")
        warnings: list[str] = []
        why: str

        if is_commercial_local or (normal and category in normal.applies_to) or building_over_2y is False:
            rule = normal
            if is_commercial_local:
                why = "local commercial"
            elif building_over_2y is False:
                why = "logement de moins de 2 ans"
            else:
                why = "agencement sur mesure"
        elif building_over_2y is None:
            rule = fallback
            why = "âge du logement inconnu"
            warnings.append("Âge du logement à confirmer (> 2 ans ?) : TVA 10 % provisoire appliquée.")
        else:
            rule = self._find_eligibility_rule(category, perf)
            if rule is not None:
                why = f"{rule.perf_kind} {perf:g} {rule.perf_op} {rule.perf_threshold:g}"
            else:
                rule = fallback
                why = "critères RGE non remplis"
                near = next(
                    (r for r in self.bundle.rules.values()
                     if r.kind == "eligibility" and category in r.applies_to), None,
                )
                if near is not None and perf is None:
                    warnings.append(f"{product_ref or 'Ouvrage'} : performance thermique inconnue, RGE non démontrable.")
                elif near is not None and perf == near.perf_threshold and near.perf_op == ">":
                    warnings.append(
                        f"{product_ref} : {near.perf_kind} = {perf:g} exactement égal au seuil "
                        f"({near.id} exige strictement {near.perf_op} {near.perf_threshold:g}), donc non éligible."
                    )
                    why = f"{near.perf_kind} {perf:g} pas > {near.perf_threshold:g}"
                elif near is not None and perf is not None:
                    why = f"{near.perf_kind} {perf:g} hors seuil {near.perf_op} {near.perf_threshold:g}"

        if rule is None:  # fiches absentes : on le dit, on n'invente pas de taux
            raise ValueError("Règles TVA introuvables dans les fiches OKF (data/okf/rules).")
        proof = (
            f"{product_ref or 'Sur-mesure'} ({category or 'catégorie inconnue'}; {why}) "
            f"-> {rule.id} (TVA {rule.tva_rate:g} %, source : {rule.regulatory_source} | {rule.okf_file})"
        )
        return RuleResolution(
            product_ref=product_ref,
            rule_code=rule.id,
            tva_rate=rule.tva_rate,
            eligible_rge=rule.kind == "eligibility",
            mandatory_mention=rule.mandatory_mention,
            regulatory_source=rule.regulatory_source,
            okf_source=rule.okf_file,
            proof_chain=proof,
            warnings=warnings,
        )

    # ----- accords fournisseurs -----
    def check_supplier_agreement(self, supplier: str) -> SupplierAgreementStatus:
        if supplier.lower().startswith(INTERNAL_SUPPLIER_PREFIX):
            return SupplierAgreementStatus(
                supplier=supplier, active=False, discount_pct=0.0,
                status_label="Fabrication interne (pas d'accord-cadre)", alert=None,
            )
        agr = self._find_agreement(supplier)
        if agr is None:
            return SupplierAgreementStatus(
                supplier=supplier, active=False, discount_pct=0.0,
                status_label="Hors accord-cadre", alert=f"{supplier} : aucun accord-cadre référencé.",
            )
        end = _parse_date(agr.end_date)
        expired = (not agr.active) or (end is not None and end < self.today)
        if expired:
            return SupplierAgreementStatus(
                supplier=supplier, active=False, discount_pct=0.0, end_date=agr.end_date,
                status_label=f"EXPIRÉ ({agr.end_date})",
                alert=f"Accord-cadre {agr.supplier} expiré le {agr.end_date} : tarification hors remise.",
            )
        days_left = (end - self.today).days if end else None
        alert = None
        if days_left is not None and days_left <= EXPIRY_WARNING_DAYS:
            alert = f"Accord-cadre {agr.supplier} : fin le {agr.end_date} (dans {days_left} jours), à renégocier."
        return SupplierAgreementStatus(
            supplier=supplier, active=True, discount_pct=agr.discount_pct, end_date=agr.end_date,
            status_label=f"Actif (-{agr.discount_pct:g} %, fin {agr.end_date})", alert=alert,
        )

    # ----- export / résumé -----
    def export_cypher(self) -> str:
        return render_cypher(build_seed(self.bundle))

    def to_graph_summary(self) -> dict[str, Any]:
        nodes: dict[str, dict[str, Any]] = {}
        edges: list[dict[str, Any]] = []
        for r in self.bundle.rules.values():
            nodes[f"RegleRGE:{r.id}"] = {
                "id": f"RegleRGE:{r.id}", "label": "RegleRGE", "name": r.id, "tva_rate": r.tva_rate,
                "kind": r.kind, "perf_op": r.perf_op, "perf_threshold": r.perf_threshold,
            }
            for cat in r.applies_to:
                nodes.setdefault(f"Categorie:{cat}", {"id": f"Categorie:{cat}", "label": "Categorie", "name": cat})
                edges.append({"source": f"RegleRGE:{r.id}", "target": f"Categorie:{cat}", "relation": "S_APPLIQUE_A"})
        for a in self.bundle.agreements.values():
            nodes[f"Fournisseur:{a.supplier}"] = {"id": f"Fournisseur:{a.supplier}", "label": "Fournisseur", "name": a.supplier}
            nodes[f"AccordCadre:{a.id}"] = {
                "id": f"AccordCadre:{a.id}", "label": "AccordCadre", "name": f"Accord {a.supplier}",
                "active": a.active, "discount_pct": a.discount_pct,
            }
            edges.append({"source": f"Fournisseur:{a.supplier}", "target": f"AccordCadre:{a.id}", "relation": "A_NEGOCIE"})
        for p in self.bundle.products.values():
            nodes[f"Produit:{p.id}"] = {
                "id": f"Produit:{p.id}", "label": "Produit", "name": p.id,
                "designation": p.designation, "category": p.category,
            }
            nodes.setdefault(f"Fournisseur:{p.supplier}", {"id": f"Fournisseur:{p.supplier}", "label": "Fournisseur", "name": p.supplier})
            nodes.setdefault(f"Categorie:{p.category}", {"id": f"Categorie:{p.category}", "label": "Categorie", "name": p.category})
            edges.append({"source": f"Produit:{p.id}", "target": f"Fournisseur:{p.supplier}", "relation": "FOURNI_PAR"})
            edges.append({"source": f"Produit:{p.id}", "target": f"Categorie:{p.category}", "relation": "APPARTIENT_A"})
            res = self.resolve_rge_tva(p.id, building_over_2y=True)
            edges.append({"source": f"Produit:{p.id}", "target": f"RegleRGE:{res.rule_code}", "relation": "REGLE_PAR_DEFAUT"})
        return {
            "backend": self.backend,
            "nodes": list(nodes.values()),
            "edges": edges,
            "queries": NAMED_QUERIES,
            "stats": {
                "products": len(self.bundle.products),
                "rules": len(self.bundle.rules),
                "agreements": len(self.bundle.agreements),
                "node_count": len(nodes),
                "edge_count": len(edges),
            },
        }


class Neo4jKnowledgeGraphProvider(OkfGraphProvider):
    """Même graphe, chargé dans Neo4j et interrogé en Cypher.

    Variables : NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD (jamais dans le dépôt). Sans mot de passe, ou si
    Neo4j est injoignable, le fournisseur reste en mode mémoire (mêmes résultats, `backend` l'indique).
    """

    def __init__(
        self,
        okf_dir: Path | None = None,
        today: date | None = None,
        driver_factory: Callable[[str, tuple[str, str]], Any] | None = None,
    ):
        from app.services.runtime_config import runtime_config

        super().__init__(okf_dir=okf_dir, today=today)
        self.neo4j_uri = runtime_config.effective_neo4j_uri()
        self.neo4j_configured = bool(runtime_config.effective_neo4j_password())
        self._driver_factory = driver_factory
        self._driver: Any = None
        self.last_error: str | None = None

    # ----- connexion et chargement -----
    def _make_driver(self) -> Any:
        from app.services.runtime_config import runtime_config

        auth = (runtime_config.effective_neo4j_user(), runtime_config.effective_neo4j_password())
        if self._driver_factory is not None:
            return self._driver_factory(self.neo4j_uri, auth)
        from neo4j import GraphDatabase  # import tardif : dépendance optionnelle

        return GraphDatabase.driver(self.neo4j_uri, auth=auth)

    def load(self) -> None:
        from app.services.runtime_config import runtime_config

        super().load()
        self.neo4j_uri = runtime_config.effective_neo4j_uri()
        self.neo4j_configured = bool(runtime_config.effective_neo4j_password())
        self.backend = "okf-markdown"
        self._driver = None
        self.last_error = None
        if not self.neo4j_configured:
            return
        try:
            driver = self._make_driver()
            driver.verify_connectivity()
            with driver.session() as session:
                for cypher in CONSTRAINTS:
                    session.run(cypher).consume()
                for cypher, params in build_seed(self.bundle):
                    session.run(cypher, params).consume()
            self._driver = driver
            self.backend = "neo4j"
        except Exception as exc:  # noqa: BLE001 - on ne doit jamais faire tomber l'API pour Neo4j
            self._degrade(exc)

    def _degrade(self, exc: Exception) -> None:
        self._driver = None
        self.backend = "okf-markdown (Neo4j indisponible)"
        self.last_error = type(exc).__name__  # pas de message brut : il pourrait citer l'URI
        logger.warning("Neo4j indisponible (%s), retour au mode fiches OKF en mémoire.", self.last_error)

    def _run(self, cypher: str, **params: Any) -> list[dict[str, Any]] | None:
        """Exécute une requête ; renvoie None si Neo4j est inactif ou en panne (le mode mémoire prend le relais)."""
        if self._driver is None:
            return None
        try:
            with self._driver.session() as session:
                return session.run(cypher, params).data()
        except Exception as exc:  # noqa: BLE001
            self._degrade(exc)
            return None

    # ----- les deux décisions du métier, posées en Cypher -----
    def _find_eligibility_rule(self, category: str | None, perf: float | None) -> OkfRule | None:
        if category is None or perf is None:
            return None
        rows = self._run(Q_ELIGIBILITY_RULE, category=category, perf=perf)
        if rows is None:
            return super()._find_eligibility_rule(category, perf)
        return self.bundle.rules.get(rows[0]["id"]) if rows else None

    def _find_agreement(self, supplier: str) -> OkfAgreement | None:
        rows = self._run(Q_AGREEMENT_EXACT, supplier=supplier)
        if rows is None:
            return super()._find_agreement(supplier)
        if not rows:
            rows = self._run(Q_AGREEMENT_LOOSE, supplier=supplier)
            if rows is None:
                return super()._find_agreement(supplier)
        if not rows:
            return None
        r = rows[0]
        return OkfAgreement(
            id=str(r["id"]), supplier=str(r["supplier"]), active=bool(r["active"]),
            discount_pct=float(r.get("discount_pct") or 0.0), end_date=str(r.get("end_date") or ""),
            note=str(r.get("note") or ""),
        )
