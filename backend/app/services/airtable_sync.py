from __future__ import annotations

from typing import Any

import httpx

from app.config import settings
from app.db.models import Quote, QuoteLine


def sync_quote_to_airtable(quote: Quote, lines: list[QuoteLine]) -> dict[str, Any]:
    """Synchronizes a validated quote to Airtable 'Prodevis simulé' (or returns a clean dry-run preview)."""
    devis_fields = {
        "N° devis": quote.quote_number,
        "Client": quote.client_name,
        "Ville": quote.city,
        "Total HT": quote.total_ht,
        "Total TTC": quote.total_ttc,
        "Statut": "Validé Copilote" if quote.status == "valide" else quote.status,
        "Marge brute €": quote.gross_margin_eur or 0.0,
    }
    line_records = [
        {
            "Libellé": ln.designation,
            "Référence": ln.ref_product or "SUR-MESURE",
            "Fournisseur": ln.supplier,
            "Quantité": ln.quantity,
            "Prix HT": ln.line_total_ht,
            "TVA %": ln.tva_rate,
        }
        for ln in lines
    ]

    if not settings.airtable_api_key:
        return {
            "synced": False,
            "dry_run": True,
            "base_id": settings.airtable_base_id,
            "tables": ["Devis", "Lignes de devis"],
            "payload_preview": {"devis": devis_fields, "lignes": line_records},
        }

    headers = {
        "Authorization": f"Bearer {settings.airtable_api_key}",
        "Content-Type": "application/json",
    }
    base_url = f"https://api.airtable.com/v0/{settings.airtable_base_id}"
    with httpx.Client(timeout=10.0) as client:
        r_devis = client.post(
            f"{base_url}/Devis",
            headers=headers,
            json={"fields": devis_fields, "typecast": True},
        )
        r_devis.raise_for_status()
        devis_rec_id = r_devis.json().get("id")

        if line_records and devis_rec_id:
            records_payload = [
                {"fields": {**lf, "Devis": [devis_rec_id]}} for lf in line_records[:10]
            ]
            r_lines = client.post(
                f"{base_url}/Lignes de devis",
                headers=headers,
                json={"records": records_payload, "typecast": True},
            )
            r_lines.raise_for_status()

    return {
        "synced": True,
        "dry_run": False,
        "base_id": settings.airtable_base_id,
        "airtable_record_id": devis_rec_id,
        "lines_synced": len(line_records),
    }
