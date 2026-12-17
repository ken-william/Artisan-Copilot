"""Normalisation reproductible des sources, indépendante de la base SQL."""
import csv
import re
import unicodedata
from datetime import datetime
from pathlib import Path

import openpyxl
from pypdf import PdfReader

from app.etl.scans import SCANNED_INVOICES

PENDING = ("envoye", "relance", "en_attente")
STATUS = {"signe":"signe", "ok":"signe", "envoye":"envoye", "relance 2x":"relance",
          "en attente":"en_attente", "a refaire":"a_refaire", "perdu":"perdu", "":"brouillon"}

def norm(value):
    return "".join(c for c in unicodedata.normalize("NFKD", str(value or "").strip().lower())
                   if not unicodedata.combining(c))

def number(value):
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    match = re.search(r"-?\d+(?:\.\d+)?", re.sub(r"\s+", "", str(value)).replace(",", "."))
    return float(match.group()) if match else None

def date_iso(value):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, (int, float)) or re.fullmatch(r"\d{5}", str(value)):
        from openpyxl.utils.datetime import from_excel
        return from_excel(float(value)).date().isoformat()
    for fmt in ("%d/%m/%Y", "%d-%m-%y", "%d/%m/%y", "%Y-%m-%d", "%Y%m%d", "%d/%m"):
        try:
            d = datetime.strptime(str(value), fmt)
            return (d.replace(year=2026) if fmt == "%d/%m" else d).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"Date non reconnue : {value!r}")

def rows(sheet, skip=2):
    return [r for r in list(sheet.values)[skip:] if any(v is not None for v in r)]

def clean(raw: Path):
    root = raw / "3-Donnees-Ateliers-Michel-FICTIF"
    tables = {k: [] for k in ("quotes", "installations", "accounting_entries", "bruno_tariffs",
                              "supplier_invoices", "supplier_invoice_lines", "anomalies")}
    def add(table, **record):
        tables[table].append(record)
    def alert(category, title, detail, source_ref, metric="", severity="warning"):
        add("anomalies", category=category, title=title, detail=detail,
            source_ref=source_ref, metric_value=str(metric), severity=severity)

    suivi = openpyxl.load_workbook(root / "01-Tableurs-de-Bruno" / "SUIVI DEVIS 2026 v3 FINAL (2).xlsx", data_only=True)
    seen = set()
    suspect = 0
    for r in rows(suivi.worksheets[0]):
        if not r[0]:
            continue
        ref = str(r[0]).strip()
        match = re.fullmatch(r"(?:D2026-|2026/|D)(\d+)", ref, re.I)
        if not match:
            continue
        key = f"D2026-{int(match.group(1)):03d}"
        if "doublon ?" in norm(r[9]):
            suspect += 1
        if key in seen:
            alert("Devis", f"Doublon écarté : {key}", "Première occurrence conservée ; vérifier les remarques.", "SUIVI DEVIS 2026")
            continue
        seen.add(key)
        ht, vat = number(r[5]), number(r[6])
        vat = vat if vat in (5.5, 10, 20) else None
        add("quotes", quote_number=key, quote_date=date_iso(r[1]), client_name=str(r[2]).strip(),
            city=str(r[3] or ""), object_summary=str(r[4] or ""), total_ht=ht,
            total_ttc=round(ht*(1+vat/100),2) if vat is not None else None,
            tva_rate=vat, status=STATUS.get(norm(r[7]), "brouillon"), follow_up=str(r[8] or ""),
            remark=str(r[9] or ""), gross_margin_pct=None)
    if suspect:
        alert("Devis", "Devis suspect à vérifier", f"{suspect} ligne(s) marquées doublon ?.", "SUIVI DEVIS 2026", suspect, "info")
    for r in rows(suivi.worksheets[1]):
        add("bruno_tariffs", ref_perso=str(r[0]), designation=str(r[1]), purchase_price_ht=number(r[2]),
            sale_price_ht=number(r[3]), supplier=str(r[4]), last_updated=str(r[5] or ""))
    tariffs = {r["ref_perso"]:r for r in tables["bruno_tariffs"]}

    planning = openpyxl.load_workbook(root / "01-Tableurs-de-Bruno" / "planning poses 2026.xlsx", data_only=True)
    for r in rows(planning.worksheets[0]):
        planned, actual = number(r[6]), number(r[7])
        add("installations", week=str(r[0]), day_of_week=str(r[1]), team=str(r[2]),
            client_name=str(r[3]), city=str(r[4]), work_item=str(r[5]), planned_hours=planned,
            actual_hours=actual, overrun_hours=round(actual-planned,2) if actual is not None else None,
            note=str(r[8] or ""))
    completed = [r for r in tables["installations"] if r["actual_hours"] is not None]
    delta = sum(r["overrun_hours"] for r in completed)
    count = sum(r["overrun_hours"]>0 for r in completed)
    if count:
        alert("Chantiers & Poses", f"{delta:+g} h nettes sur les poses clôturées",
              f"{count} poses en dépassement ; {len(tables['installations'])-len(completed)} sans heures réelles.",
              "planning poses 2026.xlsx", f"{delta:+g} h", "critical")

    fec = root / "02-Comptabilite" / "export_compta_2026_cabinet.csv"
    with fec.open(encoding="latin-1") as source:
        reader = csv.DictReader((l for l in source if l.strip() and not l.startswith("#")), delimiter=";")
        for r in reader:
            debit, credit = number(r["Debit"]) or 0, number(r["Credit"]) or 0
            flag = "avoir_au_debit" if "avoir" in norm(r["EcritureLib"]) and debit > 0 else (
                "debit_credit_simultan" if r["JournalCode"]=="BQ" and debit>0 and credit>0 else None)
            add("accounting_entries", journal_code=r["JournalCode"], entry_date=date_iso(r["EcritureDate"]),
                account_num=r["CompteNum"], account_label=r["CompteLib"], piece_ref=r["PieceRef"],
                entry_label=r["EcritureLib"], debit=debit, credit=credit, anomaly_flag=flag)
    for flag, title in (("avoir_au_debit","Avoirs saisis au débit"), ("debit_credit_simultan","Banque : débit et crédit simultanés")):
        flagged = [r for r in tables["accounting_entries"] if r["anomaly_flag"] == flag]
        if flagged:
            alert("Comptabilité", f"{len(flagged)} {title.lower()}", "Rapprocher les pièces avant correction comptable.",
                  fec.name, len(flagged), "critical" if flag=="avoir_au_debit" else "warning")

    scans = root / "03-Factures-fournisseurs-scannees"
    scan_names = {norm(p.name):p.name for p in scans.glob("*.jpg")}
    for inv in SCANNED_INVOICES:
        filename = scan_names[norm(inv["scan_filename"])]
        add("supplier_invoices", **{k:v for k,v in inv.items() if k not in ("lines","scan_filename")}, scan_filename=filename)
        for raw_ref, canon, designation, qty, pu in inv["lines"]:
            tariff = tariffs.get(canon)
            pa = tariff["purchase_price_ht"] if tariff else None
            pv = tariff["sale_price_ht"] if tariff else None
            drift = round((pu-pa)/pa*100,1) if pa else None
            margin = round((pv-pu)/pv*100,1) if pv else None
            add("supplier_invoice_lines", invoice_number=inv["invoice_number"], raw_ref=raw_ref, canonical_ref=canon,
                designation=designation, quantity=qty, invoiced_pu_ht=pu, bruno_pu_ht=pa, drift_pct=drift, real_margin_pct=margin)
            if drift is not None and abs(drift)>1:
                alert("Marges & Factures", f"Écart tarif {drift:+.1f} % · {canon}",
                      f"{inv['supplier']} : {pu:.2f} € HT facturé vs {pa:.2f} € HT au tarif Bruno.",
                      f"{filename} · {inv['invoice_number']}", f"{drift:+.1f} %", "critical" if drift>=5 else "warning")

    for path in sorted((root / "04-Devis-anciens").glob("*.pdf")):
        content = "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
        if re.search(r"5[.,]5\s*%", content) and "NON FOURNIE" in content.upper():
            alert("TVA & RGE", "TVA 5,5 % : attestation non fournie", "Mention explicite dans le devis archivé.", path.name, severity="critical")
        if "pose incluse ?" in content.lower():
            alert("TVA & RGE", "Pose non chiffrée", "Vérifier le montant de main-d’œuvre du devis archivé.", path.name, severity="critical")

    ref = openpyxl.load_workbook(raw / "2-Referentiels-Ateliers-Michel.xlsx", data_only=True)
    for r in rows(ref["Accords_Fournisseurs"], 1):
        if norm(r[1]) == "non":
            alert("Fournisseurs", f"Accord expiré · {r[0]}", f"Fin d’accord : {r[3]}. Vérifier avant toute remise.", "Accords_Fournisseurs", "Expiré")
    return tables
