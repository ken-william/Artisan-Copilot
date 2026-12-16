"""Modèles SQLAlchemy de base pour Les Ateliers Michel.

TODO (#2 — Linda) : Compléter les tables nettoyées issues des 5 sources brutes dans `data/raw/` :
- `accounting_entries` (Grand Livre FEC 219 lignes, doublons avoirs, comptes 706000)
- `bruno_tariffs` (onglet tarifs perso Bruno)
- `supplier_invoices` & `supplier_invoice_lines` (6 factures fournisseurs scannées + écarts PA)
- `anomalies` (détection automatique doublons, écarts marge, attestations manquantes)

Un exemple complet de référence existe sur la branche `sandbox/poc-complet`.
"""
from __future__ import annotations

from sqlalchemy import Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Product(Base):
    __tablename__ = "products"

    ref_product: Mapped[str] = mapped_column(String(64), primary_key=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    supplier: Mapped[str] = mapped_column(String(120), index=True)
    designation: Mapped[str] = mapped_column(String(255))
    standard_dimensions: Mapped[str] = mapped_column(String(64), default="")
    purchase_price_ht: Mapped[float] = mapped_column(Float, default=0.0)
    sale_price_ht: Mapped[float] = mapped_column(Float, default=0.0)
    uw_or_delta_r: Mapped[float | None] = mapped_column(Float, nullable=True)


class Quote(Base):
    __tablename__ = "quotes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    quote_number: Mapped[str] = mapped_column(String(64), index=True)
    quote_date: Mapped[str] = mapped_column(String(32), default="")
    client_name: Mapped[str] = mapped_column(String(160), index=True)
    city: Mapped[str] = mapped_column(String(120), default="Angers")
    object_summary: Mapped[str] = mapped_column(Text, default="")
    total_ht: Mapped[float] = mapped_column(Float, default=0.0)
    total_ttc: Mapped[float] = mapped_column(Float, default=0.0)
    tva_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="brouillon", index=True)


class Installation(Base):
    __tablename__ = "installations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    week: Mapped[str] = mapped_column(String(32), default="")
    team: Mapped[str] = mapped_column(String(64), default="")
    client_name: Mapped[str] = mapped_column(String(160), default="")
    city: Mapped[str] = mapped_column(String(120), default="")
    planned_hours: Mapped[float] = mapped_column(Float, default=0.0)
    actual_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")


class Anomaly(Base):
    __tablename__ = "anomalies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    severity: Mapped[str] = mapped_column(String(16), default="warning")
    title: Mapped[str] = mapped_column(String(255))
    detail: Mapped[str] = mapped_column(Text, default="")
    source_ref: Mapped[str] = mapped_column(String(160), default="")
