"""Configuration dynamique d'exécution (clés API masquées + paramètres atelier Bruno)."""
from __future__ import annotations

from threading import RLock
from typing import Any

from app.config import settings


def mask_secret(value: str) -> str:
    """Masque un secret pour l'affichage UI sans jamais exposer la clé brute."""
    clean = (value or "").strip()
    if not clean:
        return ""
    if len(clean) >= 10:
        return f"{clean[:4]}••••••{clean[-3:]}"
    return "••••••"


class RuntimeConfig:
    """État de configuration modifiable à chaud depuis l'écran « Paramètres & aide »."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._airtable_api_key_overridden = False
        self._airtable_api_key = ""
        self.airtable_base_id = settings.airtable_base_id
        self.airtable_quotes_table = "Devis Copilote"
        self.airtable_lines_table = "Lignes de devis"

        self._google_api_key_overridden = False
        self._google_api_key = ""
        self._gemini_model_overridden = False
        self._gemini_model = settings.gemini_model

        self._neo4j_uri_overridden = False
        self._neo4j_uri = settings.neo4j_uri
        self._neo4j_user_overridden = False
        self._neo4j_user = settings.neo4j_user
        self._neo4j_password_overridden = False
        self._neo4j_password = ""

        # Hypothèses atelier par défaut (cohérentes avec engine/pricing.py)
        self.margin_target_pct: float = 38.0
        self.free_travel_max_min: int = 45
        self.vehicle_cost_per_km: float = 0.65
        self.installer_travel_day_eur: float = 12.50
        self.meal_eur_per_hour_person: float = 2.00
        self.hours_per_day_person: float = 7.0
        self.acompte_rate_pct: float = 30.0

    # --- Accesseurs effectifs (préservent le monkeypatch `settings` en tests) ---
    def effective_airtable_api_key(self) -> str:
        with self._lock:
            return self._airtable_api_key if self._airtable_api_key_overridden else settings.airtable_api_key

    def effective_airtable_base_id(self) -> str:
        with self._lock:
            return self.airtable_base_id or settings.airtable_base_id

    def effective_google_api_key(self) -> str:
        with self._lock:
            return self._google_api_key if self._google_api_key_overridden else settings.google_api_key

    def effective_gemini_model(self) -> str:
        with self._lock:
            return self._gemini_model if self._gemini_model_overridden else settings.gemini_model

    def effective_neo4j_uri(self) -> str:
        with self._lock:
            return self._neo4j_uri if self._neo4j_uri_overridden else settings.neo4j_uri

    def effective_neo4j_user(self) -> str:
        with self._lock:
            return self._neo4j_user if self._neo4j_user_overridden else settings.neo4j_user

    def effective_neo4j_password(self) -> str:
        with self._lock:
            return self._neo4j_password if self._neo4j_password_overridden else settings.neo4j_password

    def update(self, payload: dict[str, Any]) -> bool:
        """Met à jour les champs fournis. Retourne True si la config Neo4j a changé."""
        neo4j_changed = False
        with self._lock:
            if payload.get("clear_airtable_api_key"):
                self._airtable_api_key = ""
                self._airtable_api_key_overridden = True
            elif (val := (payload.get("airtable_api_key") or "").strip()):
                self._airtable_api_key = val
                self._airtable_api_key_overridden = True

            if "airtable_base_id" in payload and payload["airtable_base_id"] is not None:
                self.airtable_base_id = str(payload["airtable_base_id"]).strip()
            if "airtable_quotes_table" in payload and payload["airtable_quotes_table"]:
                self.airtable_quotes_table = str(payload["airtable_quotes_table"]).strip()
            if "airtable_lines_table" in payload and payload["airtable_lines_table"]:
                self.airtable_lines_table = str(payload["airtable_lines_table"]).strip()

            if payload.get("clear_google_api_key"):
                self._google_api_key = ""
                self._google_api_key_overridden = True
            elif (val := (payload.get("google_api_key") or "").strip()):
                self._google_api_key = val
                self._google_api_key_overridden = True

            if "gemini_model" in payload and payload["gemini_model"]:
                self._gemini_model = str(payload["gemini_model"]).strip()
                self._gemini_model_overridden = True

            if "neo4j_uri" in payload and payload["neo4j_uri"] is not None:
                new_uri = str(payload["neo4j_uri"]).strip()
                if new_uri and new_uri != self._neo4j_uri:
                    neo4j_changed = True
                if new_uri:
                    self._neo4j_uri = new_uri
                    self._neo4j_uri_overridden = True
            if "neo4j_user" in payload and payload["neo4j_user"] is not None:
                new_user = str(payload["neo4j_user"]).strip()
                if new_user and new_user != self._neo4j_user:
                    neo4j_changed = True
                if new_user:
                    self._neo4j_user = new_user
                    self._neo4j_user_overridden = True
            if payload.get("clear_neo4j_password"):
                self._neo4j_password = ""
                self._neo4j_password_overridden = True
                neo4j_changed = True
            elif (val := (payload.get("neo4j_password") or "").strip()):
                self._neo4j_password = val
                self._neo4j_password_overridden = True
                neo4j_changed = True

            for field_name, caster in (
                ("margin_target_pct", float),
                ("free_travel_max_min", int),
                ("vehicle_cost_per_km", float),
                ("installer_travel_day_eur", float),
                ("meal_eur_per_hour_person", float),
                ("hours_per_day_person", float),
                ("acompte_rate_pct", float),
            ):
                if field_name in payload and payload[field_name] is not None:
                    setattr(self, field_name, caster(payload[field_name]))

        return neo4j_changed

    def reset_pricing_defaults(self) -> None:
        with self._lock:
            self.margin_target_pct = 38.0
            self.free_travel_max_min = 45
            self.vehicle_cost_per_km = 0.65
            self.installer_travel_day_eur = 12.50
            self.meal_eur_per_hour_person = 2.00
            self.hours_per_day_person = 7.0
            self.acompte_rate_pct = 30.0

    def public_snapshot(self) -> dict[str, Any]:
        """Vue sûre exposée au frontend : aucune clé brute n'est retournée."""
        at_key = self.effective_airtable_api_key()
        g_key = self.effective_google_api_key()
        n_pwd = self.effective_neo4j_password()
        with self._lock:
            return {
                "airtable_api_key": {"configured": bool(at_key), "masked": mask_secret(at_key)},
                "airtable_base_id": self.effective_airtable_base_id(),
                "airtable_quotes_table": self.airtable_quotes_table,
                "airtable_lines_table": self.airtable_lines_table,
                "google_api_key": {"configured": bool(g_key), "masked": mask_secret(g_key)},
                "gemini_model": self.effective_gemini_model(),
                "neo4j_uri": self.effective_neo4j_uri(),
                "neo4j_user": self.effective_neo4j_user(),
                "neo4j_password": {"configured": bool(n_pwd), "masked": mask_secret(n_pwd)},
                "pricing": {
                    "margin_target_pct": self.margin_target_pct,
                    "free_travel_max_min": self.free_travel_max_min,
                    "vehicle_cost_per_km": self.vehicle_cost_per_km,
                    "installer_travel_day_eur": self.installer_travel_day_eur,
                    "meal_eur_per_hour_person": self.meal_eur_per_hour_person,
                    "hours_per_day_person": self.hours_per_day_person,
                    "acompte_rate_pct": self.acompte_rate_pct,
                },
            }


runtime_config = RuntimeConfig()
