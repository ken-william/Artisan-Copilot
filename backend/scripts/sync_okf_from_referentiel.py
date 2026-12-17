"""Synchronise les fiches OKF (`data/okf/`) avec le référentiel Excel de Bruno (Issue #3).

Ce que fait le script (idempotent, relançable sans risque) :
- crée les fiches produits et accords fournisseurs qui manquent (le référentiel en contient
  14 produits, 9 règles et 5 accords) ;
- crée les fiches de règles manquantes (portes d'entrée, majorations de chantier) ;
- ajoute à chaque règle les champs CHIFFRÉS que le graphe lit (seuil, opérateur, catégories
  concernées, âge minimal du logement, % de majoration) : les règles ne sont plus écrites en
  dur dans le code Python ;
- ne touche jamais aux fiches produits ou accords déjà présentes, il signale seulement un écart
  de prix avec l'Excel.

Usage : python backend/scripts/sync_okf_from_referentiel.py [--check]
        --check : n'écrit rien, affiche seulement ce qui serait fait.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import openpyxl
import yaml

ROOT = Path(__file__).resolve().parents[2]
XLSX = ROOT / "data" / "raw" / "2-Referentiels-Ateliers-Michel.xlsx"
OKF = ROOT / "data" / "okf"

# Logique chiffrée des règles. Les valeurs de seuil sont celles de la feuille « Regles_RGE_2026 »
# du référentiel (colonne Seuil_Technique_Uw), recopiées en nombres pour que le graphe puisse comparer.
RULE_LOGIC: dict[str, dict] = {
    "RGE-FEN-01": {
        "kind": "eligibility", "perf_kind": "Uw", "perf_op": "<=", "perf_threshold": 1.30,
        "applies_to": ["Fenêtres Alu", "Fenêtres PVC", "Fenêtres Bois"], "min_building_age_years": 2,
    },
    "RGE-BAIE-02": {
        "kind": "eligibility", "perf_kind": "Uw", "perf_op": "<=", "perf_threshold": 1.40,
        "applies_to": ["Baies Vitrées"], "min_building_age_years": 2,
    },
    "RGE-PORTE-03": {
        "kind": "eligibility", "perf_kind": "Ud", "perf_op": "<=", "perf_threshold": 1.40,
        "applies_to": ["Portes d'entrée"], "min_building_age_years": 2,
    },
    "RGE-VOLET-04": {
        "kind": "eligibility", "perf_kind": "DeltaR", "perf_op": ">", "perf_threshold": 0.22,
        "applies_to": ["Volets Roulants"], "min_building_age_years": 2,
    },
    "TVA-RENO-STD-05": {"kind": "fallback", "min_building_age_years": 2},
    "TVA-NEUF-AGENC-06": {"kind": "normal_rate", "applies_to": ["Agencement sur mesure"]},
    "MAJ-CHNT-DEPOSE-07": {"kind": "majoration", "trigger": "depose_totale", "labor_surcharge_pct": 25.0},
    "MAJ-CHNT-ACCES-08": {"kind": "majoration", "trigger": "etage_sans_ascenseur", "min_floor": 2,
                          "labor_surcharge_pct": 15.0},
    "MAJ-CHNT-CENTRE-09": {"kind": "majoration", "trigger": "hyper_centre", "labor_surcharge_pct": 10.0},
}


def slug(text: str) -> str:
    """Même convention que les fiches existantes (ex. « Portes d'entrée » -> portes_d_entr_e)."""
    return re.sub(r"[^a-z0-9-]+", "_", text.lower()).strip("_")


def num(value) -> float | None:
    """Convertit « 1 450,00 € », « 2,5 h », « 5,5% » ou un nombre en float."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    cleaned = re.sub(r"[^0-9,.\-]", "", str(value).replace("\u202f", "").replace("\xa0", "")).replace(",", ".")
    return float(cleaned) if cleaned not in ("", "-") else None


def rows(ws) -> list[dict]:
    data = list(ws.iter_rows(values_only=True))
    header = [str(h) for h in data[0]]
    return [dict(zip(header, r)) for r in data[1:] if any(c is not None for c in r)]


def dump_frontmatter(meta: dict) -> str:
    return "---\n" + yaml.dump(meta, allow_unicode=True, sort_keys=False, default_flow_style=False) + "---\n"


def write(path: Path, content: str, check: bool, log: list[str]) -> None:
    log.append(f"{'[à écrire]' if check else '[écrit]'} {path.relative_to(ROOT)}")
    if not check:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def sync_products(wb, check: bool, log: list[str]) -> None:
    for r in rows(wb["Grille_Tarifs_Fournisseurs"]):
        pid = str(r["Ref_Produit"])
        path = OKF / "products" / f"{pid.lower()}.md"
        pa, coeff, pv = num(r["Prix_Achat_HT"]), num(r["Coefficient_Marge"]), num(r["Prix_Vente_Base_HT"])
        if path.exists():
            existing = yaml.safe_load(path.read_text(encoding="utf-8").split("---", 2)[1])
            if abs(float(existing.get("sale_price_ht", 0)) - pv) > 0.005:
                log.append(f"[ÉCART] {pid} : fiche {existing.get('sale_price_ht')} vs Excel {pv}")
            continue
        meta = {
            "id": pid, "concept": "Produit", "category": r["Categorie"], "supplier": r["Fournisseur"],
            "designation": r["Designation"], "standard_dimensions": r["Dimensions_Standard"],
            "purchase_price_ht": pa, "margin_coeff": coeff, "sale_price_ht": pv,
            "install_hours": num(r["Temps_Pose_Heures"]), "hourly_rate_ht": num(r["Taux_Horaire_Pose_HT"]),
        }
        uw = num(r["Coef_Uw_Thermique"])
        if uw is not None:
            meta["uw_or_delta_r"] = uw
        meta["catalog_source"] = r["Source_Catalogue"]
        meta["links"] = [f"fournisseur:{slug(r['Fournisseur'])}", f"categorie:{slug(r['Categorie'])}"]
        body = (
            f"\n# {pid} — {r['Designation']}\n\n"
            f"- **Catégorie** : [[categorie:{slug(r['Categorie'])}|{r['Categorie']}]]\n"
            f"- **Fournisseur** : [[fournisseur:{slug(r['Fournisseur'])}|{r['Fournisseur']}]]\n"
            f"- **Tarif** : PA {pa:.2f} € HT × {coeff:.2f} = {pv:.2f} € HT\n"
            f"- **Pose** : {meta['install_hours']} h à {meta['hourly_rate_ht']:.2f} €/h HT\n"
            + (f"- **Performance thermique** : {uw}\n" if uw is not None else "")
            + f"- **Source** : {r['Source_Catalogue']}\n"
        )
        write(path, dump_frontmatter(meta) + body, check, log)


def sync_agreements(wb, check: bool, log: list[str]) -> None:
    for r in rows(wb["Accords_Fournisseurs"]):
        sid = slug(str(r["Fournisseur"]))
        path = OKF / "agreements" / f"{sid}.md"
        if path.exists():
            continue
        active = str(r["Accord_Actif"]).strip().lower() in ("oui", "true", "1")
        meta = {
            "id": sid, "concept": "AccordCadre", "supplier": r["Fournisseur"], "active": active,
            "discount_pct": num(r["Remise_Negociee_Pct"]) or 0.0, "end_date": str(r["Date_Fin_Accord"]),
            "note": r["Note"], "links": [f"fournisseur:{sid}"],
        }
        body = (
            f"\n# Accord {r['Fournisseur']}\n\n- **Statut** : {'ACTIF' if active else 'EXPIRÉ'}\n"
            f"- **Remise négociée** : {meta['discount_pct']} %\n- **Date de fin** : {meta['end_date']}\n"
        )
        write(path, dump_frontmatter(meta) + body, check, log)


def sync_rules(wb, check: bool, log: list[str]) -> None:
    for r in rows(wb["Regles_RGE_2026"]):
        code = str(r["Code_Regle"])
        path = OKF / "rules" / f"{code.lower()}.md"
        extra = RULE_LOGIC.get(code, {})
        if path.exists():
            raw = path.read_text(encoding="utf-8")
            _, fm, body = raw.split("---", 2)
            meta = yaml.safe_load(fm)
            if all(meta.get(k) == v for k, v in extra.items()):
                continue
            meta.update(extra)
            write(path, dump_frontmatter(meta) + "\n" + body.lstrip("\n"), check, log)
            continue
        meta = {
            "id": code, "concept": "RegleRGE", "category_rule": r["Categorie_Regle"],
            "trigger_condition": r["Condition_Declenchement"], "threshold_text": r["Seuil_Technique_Uw"],
            "tva_rate": num(r["Taux_TVA_Applicable"]), "labor_surcharge_pct": num(r["Majoration_Temps_Pose_Pct"]) or 0.0,
            "mandatory_mention": r["Mention_Obligatoire_Devis"], "regulatory_source": r["Source_Reglementaire"],
        }
        meta.update(extra)
        body = (
            f"\n# {code} — {r['Categorie_Regle']}\n\n- **Condition** : {r['Condition_Declenchement']}\n"
            f"- **Seuil technique** : {r['Seuil_Technique_Uw']}\n- **TVA applicable** : {meta['tva_rate']} %\n"
            f"- **Majoration pose** : +{meta['labor_surcharge_pct']} %\n"
            f"- **Mention obligatoire** : {r['Mention_Obligatoire_Devis']}\n- **Base légale** : {r['Source_Reglementaire']}\n"
        )
        write(path, dump_frontmatter(meta) + body, check, log)


def main() -> int:
    check = "--check" in sys.argv
    wb = openpyxl.load_workbook(XLSX, data_only=True)
    log: list[str] = []
    sync_products(wb, check, log)
    sync_agreements(wb, check, log)
    sync_rules(wb, check, log)
    print("\n".join(log) if log else "Fiches déjà à jour avec le référentiel.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
