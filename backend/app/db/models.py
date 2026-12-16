from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Product(Base):
    __tablename__ = "products"

    ref_product: Mapped[str] = mapped_column(String(64), primary_key=True)
    category: Mapped[str] = mapped_column(String(120), index=True)
    supplier: Mapped[str] = mapped_column(String(120), index=True)
    designation: Mapped[str] = mapped_column(String(255))
    standard_dimensions: Mapped[str] = mapped_column(String(64), default="")
    purchase_price_ht: Mapped[float] = mapped_column(Float)
    margin_coeff: Mapped[float] = mapped_column(Float, default=1.5)
    sale_price_ht: Mapped[float] = mapped_column(Float)
    install_hours: Mapped[float] = mapped_column(Float, default=2.0)
    hourly_rate_ht: Mapped[float] = mapped_column(Float, default=55.0)
    uw_or_delta_r: Mapped[float | None] = mapped_column(Float, nullable=True)
    catalog_source: Mapped[str] = mapped_column(String(255), default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )


class RgeRule(Base):
    __tablename__ = "rge_rules"

    code: Mapped[str] = mapped_column(String(64), primary_key=True)
    category_rule: Mapped[str] = mapped_column(String(160))
    trigger_condition: Mapped[str] = mapped_column(Text)
    threshold_text: Mapped[str] = mapped_column(String(120), default="")
    tva_rate: Mapped[float] = mapped_column(Float)
    labor_surcharge_pct: Mapped[float] = mapped_column(Float, default=0.0)
    mandatory_mention: Mapped[str] = mapped_column(Text, default="")
    regulatory_source: Mapped[str] = mapped_column(String(255), default="")


class SupplierAgreement(Base):
    __tablename__ = "supplier_agreements"

    supplier: Mapped[str] = mapped_column(String(120), primary_key=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    discount_pct: Mapped[float] = mapped_column(Float, default=0.0)
    end_date: Mapped[str] = mapped_column(String(32), default="")
    note: Mapped[str] = mapped_column(Text, default="")


class BrunoTariff(Base):
    __tablename__ = "bruno_tariffs"

    ref_perso: Mapped[str] = mapped_column(String(64), primary_key=True)
    designation: Mapped[str] = mapped_column(String(255))
    purchase_price_ht: Mapped[float] = mapped_column(Float)
    sale_price_ht: Mapped[float] = mapped_column(Float)
    supplier: Mapped[str] = mapped_column(String(120))
    last_updated: Mapped[str] = mapped_column(String(64), default="")


class Quote(Base):
    __tablename__ = "quotes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    quote_number: Mapped[str] = mapped_column(String(64), index=True)
    quote_date: Mapped[str] = mapped_column(String(32), default="")
    client_name: Mapped[str] = mapped_column(String(160), index=True)
    city: Mapped[str] = mapped_column(String(120), default="")
    object_summary: Mapped[str] = mapped_column(Text, default="")
    total_ht: Mapped[float] = mapped_column(Float, default=0.0)
    total_ttc: Mapped[float] = mapped_column(Float, default=0.0)
    tva_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    gross_margin_eur: Mapped[float | None] = mapped_column(Float, nullable=True)
    gross_margin_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(48), index=True, default="brouillon")
    follow_up: Mapped[str] = mapped_column(String(64), default="")
    remark: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(32), default="suivi_2026")
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False)
    validated_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    validated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    payload_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    lines: Mapped[list["QuoteLine"]] = relationship(
        back_populates="quote", cascade="all, delete-orphan"
    )


class QuoteLine(Base):
    __tablename__ = "quote_lines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    quote_id: Mapped[int] = mapped_column(ForeignKey("quotes.id"), index=True)
    ref_product: Mapped[str | None] = mapped_column(String(64), nullable=True)
    designation: Mapped[str] = mapped_column(String(255))
    supplier: Mapped[str] = mapped_column(String(120), default="")
    dimensions: Mapped[str] = mapped_column(String(64), default="")
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    unit_price_ht: Mapped[float] = mapped_column(Float, default=0.0)
    line_total_ht: Mapped[float] = mapped_column(Float, default=0.0)
    tva_rate: Mapped[float] = mapped_column(Float, default=20.0)
    rule_code: Mapped[str] = mapped_column(String(64), default="")
    margin_pct: Mapped[float | None] = mapped_column(Float, nullable=True)

    quote: Mapped["Quote"] = relationship(back_populates="lines")


class Installation(Base):
    __tablename__ = "installations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    week: Mapped[str] = mapped_column(String(16), index=True)
    day_of_week: Mapped[str] = mapped_column(String(24))
    team: Mapped[str] = mapped_column(String(80), index=True)
    client_name: Mapped[str] = mapped_column(String(160))
    city: Mapped[str] = mapped_column(String(120))
    work_item: Mapped[str] = mapped_column(String(160))
    planned_hours: Mapped[float] = mapped_column(Float, default=0.0)
    actual_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    overrun_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    note: Mapped[str] = mapped_column(String(160), default="")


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

    lines: Mapped[list["SupplierInvoiceLine"]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan"
    )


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

    invoice: Mapped["SupplierInvoice"] = relationship(back_populates="lines")


class Anomaly(Base):
    __tablename__ = "anomalies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category: Mapped[str] = mapped_column(String(48), index=True)
    severity: Mapped[str] = mapped_column(String(24), index=True)
    title: Mapped[str] = mapped_column(String(255))
    detail: Mapped[str] = mapped_column(Text)
    source_ref: Mapped[str] = mapped_column(String(160), default="")
    metric_value: Mapped[float | None] = mapped_column(Float, nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    action: Mapped[str] = mapped_column(String(80), index=True)
    actor: Mapped[str] = mapped_column(String(120), default="Bruno")
    target: Mapped[str] = mapped_column(String(160))
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
