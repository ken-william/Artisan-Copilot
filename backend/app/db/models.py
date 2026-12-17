"""Schéma relationnel des données fictives de l’atelier."""
from __future__ import annotations

from sqlalchemy import Float, ForeignKey, Integer, String, Text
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
    quote_number: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    quote_date: Mapped[str] = mapped_column(String(32), default="")
    client_name: Mapped[str] = mapped_column(String(160), index=True)
    city: Mapped[str] = mapped_column(String(120), default="Angers")
    object_summary: Mapped[str] = mapped_column(Text, default="")
    total_ht: Mapped[float] = mapped_column(Float, default=0.0)
    total_ttc: Mapped[float | None] = mapped_column(Float, nullable=True)
    tva_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="brouillon", index=True)


    follow_up: Mapped[str] = mapped_column(String(64), default="")
    remark: Mapped[str] = mapped_column(Text, default="")
    gross_margin_pct: Mapped[float | None] = mapped_column(Float, nullable=True)


class Installation(Base):
    __tablename__ = "installations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    week: Mapped[str] = mapped_column(String(32), default="")
    team: Mapped[str] = mapped_column(String(64), default="")
    client_name: Mapped[str] = mapped_column(String(160), default="")
    city: Mapped[str] = mapped_column(String(120), default="")
    day_of_week: Mapped[str] = mapped_column(String(24), default="")
    work_item: Mapped[str] = mapped_column(Text, default="")
    overrun_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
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
    metric_value: Mapped[str] = mapped_column(String(64), default="")


class BrunoTariff(Base):
    __tablename__ = "bruno_tariffs"

    ref_perso: Mapped[str] = mapped_column(String(64), primary_key=True)
    designation: Mapped[str] = mapped_column(String(255))
    purchase_price_ht: Mapped[float] = mapped_column(Float)
    sale_price_ht: Mapped[float] = mapped_column(Float)
    supplier: Mapped[str] = mapped_column(String(120))
    last_updated: Mapped[str] = mapped_column(String(64), default="")


class AccountingEntry(Base):
    __tablename__ = "accounting_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    journal_code: Mapped[str] = mapped_column(String(16), index=True)
    entry_date: Mapped[str] = mapped_column(String(16))
    account_num: Mapped[str] = mapped_column(String(32), index=True)
    account_label: Mapped[str] = mapped_column(String(120))
    piece_ref: Mapped[str] = mapped_column(String(64), index=True)
    entry_label: Mapped[str] = mapped_column(String(255))
    debit: Mapped[float] = mapped_column(Float, default=0.0)
    credit: Mapped[float] = mapped_column(Float, default=0.0)
    anomaly_flag: Mapped[str | None] = mapped_column(String(64), nullable=True)


class SupplierInvoice(Base):
    __tablename__ = "supplier_invoices"

    invoice_number: Mapped[str] = mapped_column(String(64), primary_key=True)
    supplier: Mapped[str] = mapped_column(String(120), index=True)
    invoice_date: Mapped[str] = mapped_column(String(32))
    total_ht: Mapped[float] = mapped_column(Float)
    total_ttc: Mapped[float] = mapped_column(Float)
    payment_note: Mapped[str] = mapped_column(String(120), default="")
    scan_filename: Mapped[str] = mapped_column(String(255), default="")



class SupplierInvoiceLine(Base):
    __tablename__ = "supplier_invoice_lines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    invoice_number: Mapped[str] = mapped_column(
        ForeignKey("supplier_invoices.invoice_number"), index=True
    )
    raw_ref: Mapped[str] = mapped_column(String(64))
    canonical_ref: Mapped[str] = mapped_column(String(64), index=True)
    designation: Mapped[str] = mapped_column(String(255))
    quantity: Mapped[int] = mapped_column(Integer)
    invoiced_pu_ht: Mapped[float] = mapped_column(Float)
    bruno_pu_ht: Mapped[float | None] = mapped_column(Float, nullable=True)
    drift_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    real_margin_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
