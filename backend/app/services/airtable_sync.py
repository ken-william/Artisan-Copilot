"""Connecteur Airtable réel + mode aperçu dry-run (Prodevis simulé — Les Ateliers Michel)."""
from __future__ import annotations

from datetime import date
from typing import Any
from urllib.parse import quote

import httpx

from app.services.runtime_config import runtime_config

AIRTABLE_API = "https://api.airtable.com/v0"


def _headers(api_key: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }


def _resolve_auth(api_key: str | None, base_id: str | None) -> tuple[str, str, str, str]:
    key = (api_key or "").strip() or runtime_config.effective_airtable_api_key().strip()
    bid = (base_id or "").strip() or runtime_config.effective_airtable_base_id().strip()
    quotes_table = runtime_config.airtable_quotes_table or "Devis Copilote"
    lines_table = runtime_config.airtable_lines_table or "Lignes de devis"
    return key, bid, quotes_table, lines_table


def _quotes_table_schema(table_name: str) -> dict[str, Any]:
    return {
        "name": table_name,
        "description": "Pré-devis validés et synchronisés depuis Artisan-Copilot",
        "fields": [
            {"name": "N° devis", "type": "singleLineText"},
            {"name": "Client", "type": "singleLineText"},
            {"name": "Ville", "type": "singleLineText"},
            {"name": "Statut", "type": "singleLineText"},
            {"name": "Fournitures HT", "type": "number", "options": {"precision": 2}},
            {"name": "Pose HT", "type": "number", "options": {"precision": 2}},
            {"name": "Total HT", "type": "number", "options": {"precision": 2}},
            {"name": "Total TTC", "type": "number", "options": {"precision": 2}},
            {"name": "Marge brute €", "type": "number", "options": {"precision": 2}},
            {"name": "Marge %", "type": "number", "options": {"precision": 1}},
            {"name": "Alertes", "type": "multilineText"},
            {"name": "Date sync", "type": "singleLineText"},
        ],
    }


def _lines_table_schema(table_name: str) -> dict[str, Any]:
    return {
        "name": table_name,
        "description": "Lignes détaillées multi-TVA synchronisées depuis Artisan-Copilot",
        "fields": [
            {"name": "Référence", "type": "singleLineText"},
            {"name": "N° devis", "type": "singleLineText"},
            {"name": "Désignation", "type": "singleLineText"},
            {"name": "Fournisseur", "type": "singleLineText"},
            {"name": "Quantité", "type": "number", "options": {"precision": 0}},
            {"name": "Total HT", "type": "number", "options": {"precision": 2}},
            {"name": "TVA %", "type": "number", "options": {"precision": 1}},
            {"name": "Règle OKF", "type": "singleLineText"},
        ],
    }


def _pick_target_base(
    client: httpx.Client,
    headers: dict[str, str],
    requested_base_id: str,
) -> tuple[str, list[dict[str, str]]]:
    bases_out: list[dict[str, str]] = []
    resp = client.get(f"{AIRTABLE_API}/meta/bases", headers=headers)
    if resp.status_code == 200:
        for b in resp.json().get("bases", []):
            bases_out.append({
                "id": str(b.get("id", "")),
                "name": str(b.get("name", "")),
                "permission_level": str(b.get("permissionLevel", "")),
            })
    ids = [b["id"] for b in bases_out]
    if requested_base_id and (not ids or requested_base_id in ids):
        return requested_base_id, bases_out
    if ids:
        return ids[0], bases_out
    return requested_base_id, bases_out


def test_airtable_connection(
    api_key: str | None = None,
    base_id: str | None = None,
) -> dict[str, Any]:
    """Vérifie le token Airtable, liste les bases accessibles et détecte les tables."""
    key, bid, quotes_table, lines_table = _resolve_auth(api_key, base_id)
    if not key:
        return {
            "connected": False,
            "mode": "dry_run",
            "message": "Aucune clé API Airtable configurée — mode aperçu dry-run actif.",
            "base_id": bid,
            "bases": [],
            "tables": [],
            "has_quotes_table": False,
            "has_lines_table": False,
            "records_readable": False,
        }

    headers = _headers(key)
    try:
        with httpx.Client(timeout=15.0) as client:
            target_base, bases = _pick_target_base(client, headers, bid)
            if not target_base:
                return {
                    "connected": False,
                    "mode": "error",
                    "message": "Jeton valide mais aucune base Airtable n'a été sélectionnée ou autorisée.",
                    "base_id": "",
                    "bases": bases,
                    "tables": [],
                    "has_quotes_table": False,
                    "has_lines_table": False,
                    "records_readable": False,
                }
            t_resp = client.get(f"{AIRTABLE_API}/meta/bases/{target_base}/tables", headers=headers)
            if t_resp.status_code == 401:
                return {
                    "connected": False,
                    "mode": "error",
                    "message": "Clé API Airtable refusée (HTTP 401). Vérifiez votre Personal Access Token.",
                    "base_id": target_base,
                    "bases": bases,
                    "tables": [],
                    "has_quotes_table": False,
                    "has_lines_table": False,
                    "records_readable": False,
                }
            if t_resp.status_code >= 400:
                return {
                    "connected": False,
                    "mode": "error",
                    "message": f"Accès aux tables de la base {target_base} impossible (HTTP {t_resp.status_code}).",
                    "base_id": target_base,
                    "bases": bases,
                    "tables": [],
                    "has_quotes_table": False,
                    "has_lines_table": False,
                    "records_readable": False,
                }
            raw_tables = t_resp.json().get("tables", [])
            tables = [
                {
                    "id": t.get("id", ""),
                    "name": t.get("name", ""),
                    "fields_count": len(t.get("fields", [])),
                }
                for t in raw_tables
            ]
            names = {t["name"] for t in tables}
            records_readable = False
            if tables:
                first_name = tables[0]["name"]
                if first_name:
                    r_rec = client.get(
                        f"{AIRTABLE_API}/{target_base}/{quote(first_name, safe='')}?maxRecords=1",
                        headers=headers,
                    )
                    records_readable = r_rec.status_code == 200

            has_q = quotes_table in names
            has_l = lines_table in names
            msg = f"Connexion Airtable établie sur la base {target_base} ({len(tables)} table(s) détectée(s))."
            if not has_q:
                msg += (
                    f" Table '{quotes_table}' absente : cliquez sur « Initialiser les tables » "
                    "(nécessite le droit schema.bases:write) ou créez-la dans votre base Airtable."
                )
            return {
                "connected": True,
                "mode": "live",
                "message": msg,
                "base_id": target_base,
                "bases": bases,
                "tables": tables,
                "has_quotes_table": has_q,
                "has_lines_table": has_l,
                "records_readable": records_readable,
            }
    except httpx.HTTPError as exc:
        return {
            "connected": False,
            "mode": "error",
            "message": f"Erreur réseau lors de la connexion Airtable ({type(exc).__name__}).",
            "base_id": bid,
            "bases": [],
            "tables": [],
            "has_quotes_table": False,
            "has_lines_table": False,
            "records_readable": False,
        }


def bootstrap_airtable_tables(
    api_key: str | None = None,
    base_id: str | None = None,
    quotes_table: str | None = None,
    lines_table: str | None = None,
) -> dict[str, Any]:
    """Crée les tables `Devis Copilote` et `Lignes de devis` si elles n'existent pas encore."""
    key, bid, default_q, default_l = _resolve_auth(api_key, base_id)
    q_name = (quotes_table or default_q).strip()
    l_name = (lines_table or default_l).strip()

    if not key:
        return {
            "ready": False,
            "mode": "dry_run",
            "message": "Mode dry-run : renseignez d'abord une clé API Airtable pour créer les tables.",
            "base_id": bid,
            "created": [],
            "existing": [],
        }

    headers = _headers(key)
    try:
        with httpx.Client(timeout=15.0) as client:
            target_base, _ = _pick_target_base(client, headers, bid)
            t_resp = client.get(f"{AIRTABLE_API}/meta/bases/{target_base}/tables", headers=headers)
            if t_resp.status_code >= 400:
                return {
                    "ready": False,
                    "mode": "error",
                    "message": f"Impossible de lire le schéma de {target_base} (HTTP {t_resp.status_code}).",
                    "base_id": target_base,
                    "created": [],
                    "existing": [],
                }
            existing_names = {t.get("name", "") for t in t_resp.json().get("tables", [])}
            created: list[str] = []
            already: list[str] = []
            for tbl_name, schema in ((q_name, _quotes_table_schema(q_name)), (l_name, _lines_table_schema(l_name))):
                if tbl_name in existing_names:
                    already.append(tbl_name)
                    continue
                c_resp = client.post(f"{AIRTABLE_API}/meta/bases/{target_base}/tables", headers=headers, json=schema)
                if c_resp.status_code >= 400:
                    return {
                        "ready": False,
                        "mode": "error",
                        "message": (
                            f"Création automatique de '{tbl_name}' refusée (HTTP {c_resp.status_code}). "
                            "Ajoutez la permission 'schema.bases:write' sur votre jeton Airtable ou créez la table manuellement."
                        ),
                        "base_id": target_base,
                        "created": created,
                        "existing": already,
                    }
                created.append(tbl_name)
            return {
                "ready": True,
                "mode": "live",
                "base_id": target_base,
                "created": created,
                "existing": already,
                "message": (
                    f"Tables créées dans Airtable : {', '.join(created)}."
                    if created
                    else f"Les tables '{q_name}' et '{l_name}' sont déjà prêtes."
                ),
            }
    except httpx.HTTPError as exc:
        return {
            "ready": False,
            "mode": "error",
            "message": f"Erreur réseau Airtable ({type(exc).__name__}).",
            "base_id": bid,
            "created": [],
            "existing": [],
        }


def _filter_fields_for_table(record: dict[str, Any], table_meta: dict[str, Any] | None) -> dict[str, Any]:
    if not table_meta:
        return record
    field_names = {f.get("name") for f in table_meta.get("fields", []) if f.get("name")}
    if not field_names:
        return record
    filtered = {k: v for k, v in record.items() if k in field_names}
    return filtered or record


def sync_quote_to_airtable(
    payload: dict[str, Any],
    api_key: str | None = None,
    base_id: str | None = None,
) -> dict[str, Any]:
    """Synchronise un pré-devis calculé vers Airtable, ou renvoie un aperçu structuré en mode dry-run."""
    key, bid, quotes_table, lines_table = _resolve_auth(api_key, base_id)
    quote_number = str(payload.get("quote_number") or f"DEV-{date.today().strftime('%Y%m%d')}-COP")
    status = str(payload.get("status") or ("Validé Bruno" if payload.get("human_validated") else "Brouillon à valider"))
    alerts_list = list(payload.get("blocking_alerts") or []) + list(payload.get("alerts") or [])

    devis_fields: dict[str, Any] = {
        "N° devis": quote_number,
        "Client": str(payload.get("client_name") or "Client atelier"),
        "Ville": str(payload.get("city") or "Angers"),
        "Statut": status,
        "Fournitures HT": round(float(payload.get("supplies_ht") or 0.0), 2),
        "Pose HT": round(float(payload.get("labor_ht") or 0.0), 2),
        "Total HT": round(float(payload.get("total_ht") or 0.0), 2),
        "Total TTC": round(float(payload.get("total_ttc") or 0.0), 2),
        "Marge brute €": round(float(payload.get("gross_margin_eur") or 0.0), 2),
        "Marge %": round(float(payload.get("gross_margin_pct") or 0.0), 1),
        "Alertes": " | ".join(str(a) for a in alerts_list) or "RAS",
        "Date sync": date.today().isoformat(),
    }

    line_records = [
        {
            "Référence": str(ln.get("ref_product") or "SUR-MESURE"),
            "N° devis": quote_number,
            "Désignation": str(ln.get("designation") or "Menuiserie"),
            "Fournisseur": str(ln.get("supplier") or "Sur-mesure"),
            "Quantité": int(ln.get("quantity") or 1),
            "Total HT": round(float(ln.get("line_sale_ht") or 0.0), 2),
            "TVA %": round(float(ln.get("tva_rate") or 20.0), 1),
            "Règle OKF": str(ln.get("rule_code") or ""),
        }
        for ln in (payload.get("lines") or [])
    ]

    if not key:
        return {
            "synced": False,
            "dry_run": True,
            "base_id": bid,
            "tables": [quotes_table, lines_table],
            "message": "Mode aperçu (aucun jeton Airtable actif) : payload prêt à être envoyé dès connexion.",
            "payload_preview": {"devis": devis_fields, "lignes": line_records},
        }

    headers = _headers(key)
    try:
        with httpx.Client(timeout=15.0) as client:
            target_base, _ = _pick_target_base(client, headers, bid)
            t_resp = client.get(f"{AIRTABLE_API}/meta/bases/{target_base}/tables", headers=headers)
            table_map = (
                {t.get("name", ""): t for t in t_resp.json().get("tables", [])}
                if t_resp.status_code == 200
                else {}
            )

            # Tenter de créer les tables manquantes si nécessaire (sans bloquer si la table devis existe déjà)
            if quotes_table not in table_map:
                boot_q = client.post(
                    f"{AIRTABLE_API}/meta/bases/{target_base}/tables",
                    headers=headers,
                    json=_quotes_table_schema(quotes_table),
                )
                if boot_q.status_code >= 400:
                    return {
                        "synced": False,
                        "dry_run": False,
                        "base_id": target_base,
                        "message": (
                            f"La table '{quotes_table}' est absente de la base {target_base} et le jeton "
                            f"ne permet pas sa création (HTTP {boot_q.status_code}). Activez 'schema.bases:write' "
                            "ou créez la table dans Airtable."
                        ),
                        "payload_preview": {"devis": devis_fields, "lignes": line_records},
                    }
            if lines_table not in table_map:
                client.post(
                    f"{AIRTABLE_API}/meta/bases/{target_base}/tables",
                    headers=headers,
                    json=_lines_table_schema(lines_table),
                )

            q_fields = _filter_fields_for_table(devis_fields, table_map.get(quotes_table))
            q_url = f"{AIRTABLE_API}/{target_base}/{quote(quotes_table, safe='')}"
            r_devis = client.post(q_url, headers=headers, json={"fields": q_fields, "typecast": True})
            if r_devis.status_code >= 400:
                return {
                    "synced": False,
                    "dry_run": False,
                    "base_id": target_base,
                    "message": f"Échec d'écriture dans '{quotes_table}' (HTTP {r_devis.status_code}).",
                    "payload_preview": {"devis": q_fields, "lignes": line_records},
                }
            devis_rec_id = str(r_devis.json().get("id", ""))

            lines_synced = 0
            l_url = f"{AIRTABLE_API}/{target_base}/{quote(lines_table, safe='')}"
            l_meta = table_map.get(lines_table)
            for i in range(0, len(line_records), 10):
                batch = [{"fields": _filter_fields_for_table(lf, l_meta)} for lf in line_records[i : i + 10]]
                r_lines = client.post(l_url, headers=headers, json={"records": batch, "typecast": True})
                if r_lines.status_code < 400:
                    lines_synced += len(batch)

            return {
                "synced": True,
                "dry_run": False,
                "base_id": target_base,
                "table": quotes_table,
                "record_id": devis_rec_id,
                "lines_synced": lines_synced,
                "airtable_url": f"https://airtable.com/{target_base}",
                "message": f"Devis {quote_number} enregistré dans Airtable ({target_base} · {lines_synced} ligne(s)).",
            }
    except httpx.HTTPError as exc:
        return {
            "synced": False,
            "dry_run": False,
            "base_id": bid,
            "message": f"Erreur réseau lors de l'envoi Airtable ({type(exc).__name__}).",
            "payload_preview": {"devis": devis_fields, "lignes": line_records},
        }
