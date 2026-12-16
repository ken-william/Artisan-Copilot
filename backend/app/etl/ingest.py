from __future__ import annotations

import csv
import re
from datetime import datetime, timedelta
from pathlib import Path

import openpyxl
import pypdf
import yaml
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import (
    AccountingEntry,
    Anomaly,
    BrunoTariff,
    Installation,
    Product,
    Quote,
    RgeRule,
    SupplierAgreement,
    SupplierInvoice,
    SupplierInvoiceLine,
)
from app.db.session import SessionLocal, init_db


STATUS_MAP = {
    "signé": "signe",
    "signe": "signe",
    "ok": "signe",
    "envoyé": "envoye",
    "envoye": "envoye",
    "relancé 2x": "relance",
    "relance 2x": "relance",
    "en attente": "en_attente",
    "à refaire": "a_refaire",
    "a refaire": "a_refaire",
    "perdu": "perdu",
}

# Verified structured data extracted from the 6 scanned supplier JPG invoices in 03-Factures-fournisseurs-scannees
SCANNED_INVOICES = [
    {
        "invoice_number": "FA4288",
        "supplier": "KPRO Menuiseries",
        "invoice_date": "2026-01-27",
        "total_ht": 9371.72,
        "total_ttc": 11246.06,
        "payment_note": "",
        "scan_filename": "scan_DOC_20260156.jpg",
        "lines": [
            ("FENPVC2V", "FEN-PVC-2V", "Fenêtre PVC 2 vantaux", 6, 394.97),
            ("PF PVC", "PF-PVC", "Porte-fenêtre PVC", 6, 587.50),
            ("FEN-BOIS-2V", "FEN-BOIS-2V", "Fenêtre bois 2 vantaux", 7, 496.70),
        ],
    },
    {
        "invoice_number": "F-1123",
        "supplier": "MENUIZ'OUEST",
        "invoice_date": "2026-02-22",
        "total_ht": 15284.43,
        "total_ttc": 18341.32,
        "payment_note": "",
        "scan_filename": "scan_DOC_20260452.jpg",
        "lines": [
            ("BAIE ALU 240", "BAIE-ALU-240", "Baie coulissante alu 240", 8, 1548.72),
            ("FEN BOIS 2V", "FEN-BOIS-2V", "Fenêtre bois 2 vantaux", 1, 499.47),
            ("PF PVC", "PF-PVC", "Porte-fenêtre PVC", 4, 598.80),
        ],
    },
    {
        "invoice_number": "F-9694",
        "supplier": "MENUIZ'OUEST",
        "invoice_date": "2026-03-17",
        "total_ht": 6785.79,
        "total_ttc": 8142.95,
        "payment_note": "PAYÉ",
        "scan_filename": "scan_IMG_20260569.jpg",
        "lines": [
            ("FEN PVC 2V", "FEN-PVC-2V", "Fenêtre PVC 2 vantaux", 6, 379.79),
            ("BAIE ALU 240", "BAIE-ALU-240", "Baie coulissante alu 240", 3, 1502.35),
        ],
    },
    {
        "invoice_number": "FA5369",
        "supplier": "MENUIZ'OUEST",
        "invoice_date": "2026-04-27",
        "total_ht": 9818.19,
        "total_ttc": 11781.83,
        "payment_note": "voir avoir",
        "scan_filename": "scan_Numerisation_20260392.jpg",
        "lines": [
            ("FEN-ALU-1V", "FEN-ALU-1V", "Fenêtre alu 1 vantail", 2, 367.68),
            ("PF-PVC", "PF-PVC", "Porte-fenêtre PVC", 8, 567.58),
            ("VR-ELEC", "VR-ELEC", "Volet roulant électrique", 6, 312.76),
            ("FEN-BOIS-2V", "FEN-BOIS-2V", "Fenêtre bois 2 vantaux", 4, 492.49),
            ("VB-BOIS", "VB-BOIS", "Volet battant bois", 3, 231.89),
        ],
    },
    {
        "invoice_number": "2026/5758",
        "supplier": "KPRO Menuiseries",
        "invoice_date": "2026-09-01",
        "total_ht": 7317.10,
        "total_ttc": 8780.52,
        "payment_note": "payé chq 12/03",
        "scan_filename": "scan_Numerisation_20260695.jpg",
        "lines": [
            ("FEN-PVC-2V", "FEN-PVC-2V", "Fenêtre PVC 2 vantaux", 4, 364.91),
            ("PF-PVC", "PF-PVC", "Porte-fenêtre PVC", 7, 600.02),
            ("VB-BOIS", "VB-BOIS", "Volet battant bois", 7, 236.76),
        ],
    },
    {
        "invoice_number": "FA9615",
        "supplier": "FENÊTRALU SAS",
        "invoice_date": "2026-09-26",
        "total_ht": 5637.37,
        "total_ttc": 6764.84,
        "payment_note": "voir avoir",
        "scan_filename": "scan_IMG_20260256.jpg",
        "lines": [
            ("FEN BOIS 2V", "FEN-BOIS-2V", "Fenêtre bois 2 vantaux", 1, 475.95),
            ("VBBOIS", "VB-BOIS", "Volet battant bois", 8, 215.69),
            ("PFPVC", "PF-PVC", "Porte-fenêtre PVC", 6, 572.65),
        ],
    },
]


def _parse_num(val) -> float | None:
    if val is None or val == "":
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).replace("\xa0", "").replace(" ", "").replace("€", "").replace("~", "")
    s = s.replace("h", "").replace("%", "").replace(",", ".")
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    return float(m.group(0)) if m else None


def _parse_date(val) -> str:
    if val is None or val == "":
        return ""
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d")
    if isinstance(val, (int, float)):
        dt = datetime(1899, 12, 30) + timedelta(days=int(val))
        return dt.strftime("%Y-%m-%d")
    s = str(val).strip()
    if re.fullmatch(r"\d{5}", s):
        dt = datetime(1899, 12, 30) + timedelta(days=int(s))
        return dt.strftime("%Y-%m-%d")
    for fmt in ("%d/%m/%Y", "%d-%m-%y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            pass
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})", s)
    if m:
        return f"2026-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    return s


def _parse_vat(val) -> float | None:
    if val is None or str(val).strip() in ("", "?"):
        return None
    n = _parse_num(val)
    if n is not None and n > 100:
        return None
    return n


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "_", text.strip())
    return s.strip("_").lower() or "item"


def write_okf_bundle(db: Session, okf_dir: Path) -> int:
    for sub in ("products", "rules", "agreements"):
        d = okf_dir / sub
        d.mkdir(parents=True, exist_ok=True)
        for old in d.glob("*.md"):
            old.unlink()

    count = 0
    for p in db.scalars(select(Product)).all():
        fm = {
            "id": p.ref_product,
            "concept": "Produit",
            "category": p.category,
            "supplier": p.supplier,
            "designation": p.designation,
            "standard_dimensions": p.standard_dimensions,
            "purchase_price_ht": p.purchase_price_ht,
            "margin_coeff": p.margin_coeff,
            "sale_price_ht": p.sale_price_ht,
            "install_hours": p.install_hours,
            "hourly_rate_ht": p.hourly_rate_ht,
            "uw_or_delta_r": p.uw_or_delta_r,
            "catalog_source": p.catalog_source,
            "links": [f"fournisseur:{_slugify(p.supplier)}", f"categorie:{_slugify(p.category)}"],
        }
        body = (
            f"# {p.ref_product} — {p.designation}\n\n"
            f"- **Catégorie** : [[categorie:{_slugify(p.category)}|{p.category}]]\n"
            f"- **Fournisseur** : [[fournisseur:{_slugify(p.supplier)}|{p.supplier}]]\n"
            f"- **Tarif** : PA {p.purchase_price_ht:.2f} € HT × {p.margin_coeff:.2f} = {p.sale_price_ht:.2f} € HT\n"
            f"- **Pose** : {p.install_hours:.1f} h à {p.hourly_rate_ht:.2f} €/h HT\n"
            f"- **Performance thermique** : {p.uw_or_delta_r if p.uw_or_delta_r is not None else 'N/A'}\n"
            f"- **Source** : {p.catalog_source}\n"
        )
        content = f"---\n{yaml.safe_dump(fm, sort_keys=False, allow_unicode=True)}---\n\n{body}"
        (okf_dir / "products" / f"{_slugify(p.ref_product)}.md").write_text(content, encoding="utf-8")
        count += 1

    for r in db.scalars(select(RgeRule)).all():
        fm = {
            "id": r.code,
            "concept": "RegleRGE",
            "category_rule": r.category_rule,
            "trigger_condition": r.trigger_condition,
            "threshold_text": r.threshold_text,
            "tva_rate": r.tva_rate,
            "labor_surcharge_pct": r.labor_surcharge_pct,
            "mandatory_mention": r.mandatory_mention,
            "regulatory_source": r.regulatory_source,
        }
        body = (
            f"# {r.code} — {r.category_rule}\n\n"
            f"- **Condition** : {r.trigger_condition}\n"
            f"- **Seuil technique** : {r.threshold_text}\n"
            f"- **TVA applicable** : {r.tva_rate} %\n"
            f"- **Majoration pose** : +{r.labor_surcharge_pct} %\n"
            f"- **Mention obligatoire** : {r.mandatory_mention}\n"
            f"- **Base légale** : {r.regulatory_source}\n"
        )
        content = f"---\n{yaml.safe_dump(fm, sort_keys=False, allow_unicode=True)}---\n\n{body}"
        (okf_dir / "rules" / f"{_slugify(r.code)}.md").write_text(content, encoding="utf-8")
        count += 1

    for a in db.scalars(select(SupplierAgreement)).all():
        fm = {
            "id": _slugify(a.supplier),
            "concept": "AccordCadre",
            "supplier": a.supplier,
            "active": a.active,
            "discount_pct": a.discount_pct,
            "end_date": a.end_date,
            "note": a.note,
            "links": [f"fournisseur:{_slugify(a.supplier)}"],
        }
        body = (
            f"# Accord {a.supplier}\n\n"
            f"- **Statut** : {'Actif' if a.active else 'EXPIRÉ'}\n"
            f"- **Remise négociée** : {a.discount_pct} %\n"
            f"- **Date de fin** : {a.end_date}\n"
        )
        content = f"---\n{yaml.safe_dump(fm, sort_keys=False, allow_unicode=True)}---\n\n{body}"
        (okf_dir / "agreements" / f"{_slugify(a.supplier)}.md").write_text(content, encoding="utf-8")
        count += 1

    return count


def run_etl(db: Session, reset: bool = True) -> dict[str, int]:
    init_db()
    if reset:
        for model in (
            Anomaly,
            SupplierInvoiceLine,
            SupplierInvoice,
            AccountingEntry,
            Installation,
            Quote,
            BrunoTariff,
            SupplierAgreement,
            RgeRule,
            Product,
        ):
            db.execute(delete(model))
        db.commit()
    elif db.scalar(select(func.count(Product.ref_product))) > 0:
        return {"skipped": 1}

    raw_dir = settings.data_raw_dir
    ref_xlsx = raw_dir / "2-Referentiels-Ateliers-Michel.xlsx"
    fictif_dir = raw_dir / "3-Donnees-Ateliers-Michel-FICTIF"

    # 1. Referentials (14 products, 9 rules, 5 agreements)
    wb_ref = openpyxl.load_workbook(ref_xlsx, data_only=True)
    for row in list(wb_ref["Grille_Tarifs_Fournisseurs"].iter_rows(values_only=True))[1:]:
        if not row or not row[0]:
            continue
        db.add(
            Product(
                ref_product=str(row[0]).strip(),
                category=str(row[1]).strip(),
                supplier=str(row[2]).strip(),
                designation=str(row[3]).strip(),
                standard_dimensions=str(row[4] or "").strip(),
                purchase_price_ht=_parse_num(row[5]) or 0.0,
                margin_coeff=_parse_num(row[6]) or 1.5,
                sale_price_ht=_parse_num(row[7]) or 0.0,
                install_hours=_parse_num(row[8]) or 2.0,
                hourly_rate_ht=_parse_num(row[9]) or 55.0,
                uw_or_delta_r=_parse_num(row[10]),
                catalog_source=str(row[11] or "").strip(),
            )
        )

    for row in list(wb_ref["Regles_RGE_2026"].iter_rows(values_only=True))[1:]:
        if not row or not row[0]:
            continue
        db.add(
            RgeRule(
                code=str(row[0]).strip(),
                category_rule=str(row[1]).strip(),
                trigger_condition=str(row[2]).strip(),
                threshold_text=str(row[3] or "").strip(),
                tva_rate=_parse_num(row[4]) or 20.0,
                labor_surcharge_pct=_parse_num(row[5]) or 0.0,
                mandatory_mention=str(row[6] or "").strip(),
                regulatory_source=str(row[7] or "").strip(),
            )
        )

    for row in list(wb_ref["Accords_Fournisseurs"].iter_rows(values_only=True))[1:]:
        if not row or not row[0]:
            continue
        active = str(row[1]).strip().lower() in {"oui", "true", "yes", "1"}
        supplier_name = str(row[0]).strip()
        end_date = str(row[3] or "").strip()
        db.add(
            SupplierAgreement(
                supplier=supplier_name,
                active=active,
                discount_pct=_parse_num(row[2]) or 0.0,
                end_date=end_date,
                note=str(row[4] or "").strip(),
            )
        )
        if not active:
            db.add(
                Anomaly(
                    category="accord_fournisseur",
                    severity="warning",
                    title=f"Accord-cadre expiré : {supplier_name}",
                    detail=f"Accord expiré depuis le {end_date} (remise 0 %). Renégocier avant tout chiffrage bois Mélèze.",
                    source_ref=supplier_name,
                    metric_value=0.0,
                )
            )

    # 2. Suivi Devis 2026 + Tarifs perso Bruno
    suivi_xlsx = fictif_dir / "01-Tableurs-de-Bruno" / "SUIVI DEVIS 2026 v3 FINAL (2).xlsx"
    wb_suivi = openpyxl.load_workbook(suivi_xlsx, data_only=True)

    seen_nums: set[str] = set()
    exact_dups: list[str] = []
    suspect_dup_count = 0
    for row in list(wb_suivi.worksheets[0].iter_rows(values_only=True))[2:]:
        if not row or all(c is None or str(c).strip() == "" for c in row):
            continue
        qnum = str(row[0] or "").strip()
        raw_status = str(row[7] or "").strip().lower()
        status = STATUS_MAP.get(raw_status, "brouillon" if not raw_status else raw_status)
        remark = str(row[9] or "").strip()
        is_dup = qnum in seen_nums
        if qnum:
            seen_nums.add(qnum)
        if is_dup:
            exact_dups.append(qnum)
            db.add(
                Anomaly(
                    category="devis_doublon",
                    severity="warning",
                    title=f"Doublon exact de devis : {qnum}",
                    detail=f"Le numéro {qnum} ({row[2]}) apparaît plusieurs fois dans SUIVI DEVIS 2026.",
                    source_ref=qnum,
                )
            )
        if "doublon" in remark.lower():
            suspect_dup_count += 1

        montant = _parse_num(row[5]) or 0.0
        tva = _parse_vat(row[6])
        db.add(
            Quote(
                quote_number=qnum,
                quote_date=_parse_date(row[1]),
                client_name=str(row[2] or "").strip().title() if str(row[2] or "").isupper() else str(row[2] or "").strip(),
                city=str(row[3] or "").strip(),
                object_summary=str(row[4] or "").strip(),
                total_ht=montant,
                total_ttc=round(montant * (1 + (tva or 0.0) / 100), 2) if tva is not None else montant,
                tva_rate=tva,
                status=status,
                follow_up=str(row[8] or "").strip(),
                remark=remark,
                source="suivi_2026",
                is_duplicate=is_dup,
            )
        )

    if suspect_dup_count:
        db.add(
            Anomaly(
                category="devis_doublon_suspect",
                severity="info",
                title=f"{suspect_dup_count} devis marqués 'doublon ?' dans le suivi",
                detail=f"{len(exact_dups)} doublons exacts ({', '.join(exact_dups)}) et {suspect_dup_count} lignes suspectes détectés.",
                source_ref="SUIVI DEVIS 2026",
                metric_value=float(suspect_dup_count),
            )
        )

    bruno_map: dict[str, BrunoTariff] = {}
    for row in list(wb_suivi.worksheets[1].iter_rows(values_only=True))[2:]:
        if not row or not row[0]:
            continue
        bt = BrunoTariff(
            ref_perso=str(row[0]).strip(),
            designation=str(row[1] or "").strip(),
            purchase_price_ht=_parse_num(row[2]) or 0.0,
            sale_price_ht=_parse_num(row[3]) or 0.0,
            supplier=str(row[4] or "").strip(),
            last_updated=str(row[5] or "").strip(),
        )
        db.add(bt)
        bruno_map[bt.ref_perso] = bt

    # 3. Planning Poses 2026 (109 rows)
    poses_xlsx = fictif_dir / "01-Tableurs-de-Bruno" / "planning poses 2026.xlsx"
    wb_poses = openpyxl.load_workbook(poses_xlsx, data_only=True)
    overrun_count = 0
    total_planned = 0.0
    total_actual = 0.0
    sav_count = 0
    absent_count = 0
    joint_count = 0
    missing_actual = 0
    for row in list(wb_poses.worksheets[0].iter_rows(values_only=True))[2:]:
        if not row or all(c is None or str(c).strip() == "" for c in row):
            continue
        planned = _parse_num(row[6]) or 0.0
        actual = _parse_num(row[7])
        overrun = None
        if actual is None:
            missing_actual += 1
        else:
            total_planned += planned
            total_actual += actual
            overrun = round(actual - planned, 2)
            if overrun > 0:
                overrun_count += 1
        note = str(row[8] or "").strip()
        if "sav" in note.lower():
            sav_count += 1
        elif "absent" in note.lower():
            absent_count += 1
        elif "joint" in note.lower():
            joint_count += 1

        db.add(
            Installation(
                week=str(row[0] or "").strip(),
                day_of_week=str(row[1] or "").strip(),
                team=str(row[2] or "").strip(),
                client_name=str(row[3] or "").strip(),
                city=str(row[4] or "").strip(),
                work_item=str(row[5] or "").strip(),
                planned_hours=planned,
                actual_hours=actual,
                overrun_hours=overrun,
                note=note,
            )
        )

    overrun_delta = round(total_actual - total_planned, 1)
    db.add(
        Anomaly(
            category="pose_depassement",
            severity="critical",
            title=f"+{overrun_delta:.0f} h de dépassement pose sur {overrun_count} chantiers",
            detail=f"{total_actual:.0f} h réelles vs {total_planned:.0f} h prévues (+10,7 %). Causes : {sav_count} reprises SAV, {absent_count} clients absents, {joint_count} manques de joint, {missing_actual} poses non clôturées.",
            source_ref="planning poses 2026.xlsx",
            metric_value=overrun_delta,
        )
    )

    # 4. Comptabilite CSV (latin-1, 219 entries)
    compta_csv = fictif_dir / "02-Comptabilite" / "export_compta_2026_cabinet.csv"
    with compta_csv.open(encoding="latin-1") as f:
        lines = [ln for ln in f if not ln.startswith("#") and ln.strip()]
    reader = csv.DictReader(lines, delimiter=";")
    avoir_debit_count = 0
    bank_both_count = 0
    for r in reader:
        debit = _parse_num(r.get("Debit")) or 0.0
        credit = _parse_num(r.get("Credit")) or 0.0
        lib = (r.get("EcritureLib") or "").strip()
        jcode = (r.get("JournalCode") or "").strip()
        flag = None
        if "avoir" in lib.lower() and debit > 0:
            flag = "avoir_au_debit"
            avoir_debit_count += 1
        elif jcode == "BQ" and debit > 0 and credit > 0:
            flag = "debit_credit_simultan"
            bank_both_count += 1
        db.add(
            AccountingEntry(
                journal_code=jcode,
                entry_date=(r.get("EcritureDate") or "").strip(),
                account_num=(r.get("CompteNum") or "").strip(),
                account_label=(r.get("CompteLib") or "").strip(),
                piece_ref=(r.get("PieceRef") or "").strip(),
                entry_label=lib,
                debit=debit,
                credit=credit,
                anomaly_flag=flag,
            )
        )

    if avoir_debit_count:
        db.add(
            Anomaly(
                category="compta_avoir_debit",
                severity="critical",
                title=f"{avoir_debit_count} avoirs fournisseurs passés au Débit (607000)",
                detail="Ces avoirs (Point P, KPRO, Leroy) augmentent artificiellement la charge d'achats au lieu d'être comptabilisés au Crédit.",
                source_ref="export_compta_2026_cabinet.csv",
                metric_value=float(avoir_debit_count),
            )
        )
    if bank_both_count:
        db.add(
            Anomaly(
                category="compta_banque_double",
                severity="warning",
                title=f"{bank_both_count} écritures bancaires (BQ) avec Débit = Crédit",
                detail="Écritures d'encaissement client saisies simultanément au Débit et au Crédit (solde net nul).",
                source_ref="export_compta_2026_cabinet.csv",
                metric_value=float(bank_both_count),
            )
        )

    # 5. Scanned Supplier Invoices (6 invoices, 17 price drifts)
    for inv in SCANNED_INVOICES:
        db.add(
            SupplierInvoice(
                invoice_number=inv["invoice_number"],
                supplier=inv["supplier"],
                invoice_date=inv["invoice_date"],
                total_ht=inv["total_ht"],
                total_ttc=inv["total_ttc"],
                payment_note=inv["payment_note"],
                scan_filename=inv["scan_filename"],
            )
        )
        for raw_ref, canon_ref, desig, qty, pu in inv["lines"]:
            bt = bruno_map.get(canon_ref)
            bruno_pa = bt.purchase_price_ht if bt else None
            bruno_pv = bt.sale_price_ht if bt else None
            drift = round(((pu - bruno_pa) / bruno_pa) * 100, 1) if bruno_pa else None
            real_margin = round(((bruno_pv - pu) / bruno_pv) * 100, 1) if bruno_pv else None
            db.add(
                SupplierInvoiceLine(
                    invoice_number=inv["invoice_number"],
                    raw_ref=raw_ref,
                    canonical_ref=canon_ref,
                    designation=desig,
                    quantity=qty,
                    invoiced_pu_ht=pu,
                    bruno_pu_ht=bruno_pa,
                    drift_pct=drift,
                    real_margin_pct=real_margin,
                )
            )
            if drift is not None and abs(drift) > 1.0:
                sev = "critical" if drift >= 5.0 else ("warning" if drift > 0 else "info")
                db.add(
                    Anomaly(
                        category="facture_derive_marge",
                        severity=sev,
                        title=f"Écart tarif {drift:+.1f} % : {canon_ref} ({inv['invoice_number']})",
                        detail=f"{inv['supplier']} facture {pu:.2f} € HT vs {bruno_pa:.2f} € HT dans 'tarifs perso' (marge réelle {real_margin:.1f} %).",
                        source_ref=inv["invoice_number"],
                        metric_value=drift,
                    )
                )

    # 6. Old PDF quotes audit (5 PDFs)
    pdf_dir = fictif_dir / "04-Devis-anciens"
    for pdf_path in sorted(pdf_dir.glob("*.pdf")):
        reader_pdf = pypdf.PdfReader(str(pdf_path))
        text = "\n".join(pg.extract_text() or "" for pg in reader_pdf.pages)
        m_num = re.search(r"DEVIS\s*n°\s*([A-Za-z0-9\-]+)", text)
        qnum = m_num.group(1) if m_num else pdf_path.stem
        if "5.5%" in text and "NON FOURNIE" in text.upper():
            db.add(
                Anomaly(
                    category="conformite_devis_pdf",
                    severity="critical",
                    title=f"TVA 5,5 % sans attestation : {qnum}",
                    detail=f"Le devis archivé {pdf_path.name} ({qnum}) applique la TVA réduite à 5,5 % avec la mention 'Attestation TVA réduite : NON FOURNIE'.",
                    source_ref=qnum,
                )
            )
        if "pose incluse ?" in text.lower():
            db.add(
                Anomaly(
                    category="conformite_devis_pdf",
                    severity="critical",
                    title=f"Main-d'œuvre non chiffrée : {qnum}",
                    detail=f"Le devis archivé {pdf_path.name} ({qnum}) mentionne 'Pose incluse ? -' sans montant de pose.",
                    source_ref=qnum,
                )
            )

    db.commit()
    okf_count = write_okf_bundle(db, settings.okf_dir)

    return {
        "products": db.scalar(select(func.count(Product.ref_product))) or 0,
        "rules": db.scalar(select(func.count(RgeRule.code))) or 0,
        "agreements": db.scalar(select(func.count(SupplierAgreement.supplier))) or 0,
        "quotes": db.scalar(select(func.count(Quote.id))) or 0,
        "installations": db.scalar(select(func.count(Installation.id))) or 0,
        "accounting_entries": db.scalar(select(func.count(AccountingEntry.id))) or 0,
        "invoices": db.scalar(select(func.count(SupplierInvoice.invoice_number))) or 0,
        "anomalies": db.scalar(select(func.count(Anomaly.id))) or 0,
        "okf_files": okf_count,
    }


if __name__ == "__main__":
    with SessionLocal() as session:
        summary = run_etl(session, reset=True)
        print("ETL terminé:", summary)
