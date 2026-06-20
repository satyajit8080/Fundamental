"""
Database models for the fundamentals platform.

Designed for PostgreSQL in production (the docker-compose adds a Postgres
service), but the model definitions are portable and verified against SQLite
in development. Redis remains the hot-cache layer in front of these tables.

Schema overview (10 tables):
  sectors               - sector reference (Banking, IT, Pharma, ...)
  companies             - one row per listed company (the search target)
  annual_financials     - revenue/profit/EPS per financial year
  quarterly_financials  - revenue/profit/EPS per quarter
  balance_sheet         - assets/liabilities/equity per year
  cash_flow             - operating/investing/financing per year
  shareholding          - promoter/FII/DII/public % per quarter
  ratios                - current snapshot of valuation/quality ratios (screener)
  price_history         - daily close for the price chart
  data_sync_log         - ETL/import audit trail (admin sync monitoring)

Indexes are placed on the columns the app filters/sorts by most: company
symbol & name (search), sector (sector pages), and the ratio columns the
screener filters on.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Sector(Base):
    __tablename__ = "sectors"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    companies: Mapped[list["Company"]] = relationship(back_populates="sector")


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), unique=True, index=True)  # e.g. TCS
    name: Mapped[str] = mapped_column(String(256), index=True)                # e.g. Tata Consultancy Services
    exchange: Mapped[str] = mapped_column(String(8), default="NSE")           # NSE / BSE
    isin: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    sector_id: Mapped[int | None] = mapped_column(ForeignKey("sectors.id"), nullable=True, index=True)

    # Snapshot fields (denormalised for fast company-card / search results)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    market_cap: Mapped[float | None] = mapped_column(Float, nullable=True)        # in crores
    current_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_change_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    industry: Mapped[str | None] = mapped_column(String(128), nullable=True)
    logo_url: Mapped[str | None] = mapped_column(String(512), nullable=True)

    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    sector: Mapped["Sector"] = relationship(back_populates="companies")
    ratios: Mapped["Ratios"] = relationship(back_populates="company", uselist=False, cascade="all, delete-orphan")
    annual: Mapped[list["AnnualFinancials"]] = relationship(back_populates="company", cascade="all, delete-orphan")
    quarterly: Mapped[list["QuarterlyFinancials"]] = relationship(back_populates="company", cascade="all, delete-orphan")
    balance_sheets: Mapped[list["BalanceSheet"]] = relationship(back_populates="company", cascade="all, delete-orphan")
    cash_flows: Mapped[list["CashFlow"]] = relationship(back_populates="company", cascade="all, delete-orphan")
    shareholding: Mapped[list["Shareholding"]] = relationship(back_populates="company", cascade="all, delete-orphan")
    prices: Mapped[list["PriceHistory"]] = relationship(back_populates="company", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_companies_name_lower", func.lower(name)),  # case-insensitive search
    )


class AnnualFinancials(Base):
    __tablename__ = "annual_financials"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    fiscal_year: Mapped[int] = mapped_column(Integer)  # e.g. 2025 (FY2024-25)

    revenue: Mapped[float | None] = mapped_column(Float, nullable=True)         # crores
    operating_profit: Mapped[float | None] = mapped_column(Float, nullable=True)
    net_profit: Mapped[float | None] = mapped_column(Float, nullable=True)
    eps: Mapped[float | None] = mapped_column(Float, nullable=True)
    operating_margin: Mapped[float | None] = mapped_column(Float, nullable=True)

    company: Mapped["Company"] = relationship(back_populates="annual")
    __table_args__ = (UniqueConstraint("company_id", "fiscal_year", name="uq_annual_company_year"),)


class QuarterlyFinancials(Base):
    __tablename__ = "quarterly_financials"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    fiscal_year: Mapped[int] = mapped_column(Integer)
    quarter: Mapped[int] = mapped_column(Integer)  # 1-4

    revenue: Mapped[float | None] = mapped_column(Float, nullable=True)
    operating_profit: Mapped[float | None] = mapped_column(Float, nullable=True)
    net_profit: Mapped[float | None] = mapped_column(Float, nullable=True)
    eps: Mapped[float | None] = mapped_column(Float, nullable=True)

    company: Mapped["Company"] = relationship(back_populates="quarterly")
    __table_args__ = (UniqueConstraint("company_id", "fiscal_year", "quarter", name="uq_quarter_company_period"),)


class BalanceSheet(Base):
    __tablename__ = "balance_sheet"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    fiscal_year: Mapped[int] = mapped_column(Integer)

    total_assets: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_liabilities: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_equity: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_debt: Mapped[float | None] = mapped_column(Float, nullable=True)
    cash_and_equivalents: Mapped[float | None] = mapped_column(Float, nullable=True)
    reserves: Mapped[float | None] = mapped_column(Float, nullable=True)

    company: Mapped["Company"] = relationship(back_populates="balance_sheets")
    __table_args__ = (UniqueConstraint("company_id", "fiscal_year", name="uq_bs_company_year"),)


class CashFlow(Base):
    __tablename__ = "cash_flow"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    fiscal_year: Mapped[int] = mapped_column(Integer)

    operating_cash_flow: Mapped[float | None] = mapped_column(Float, nullable=True)
    investing_cash_flow: Mapped[float | None] = mapped_column(Float, nullable=True)
    financing_cash_flow: Mapped[float | None] = mapped_column(Float, nullable=True)
    net_cash_flow: Mapped[float | None] = mapped_column(Float, nullable=True)
    free_cash_flow: Mapped[float | None] = mapped_column(Float, nullable=True)

    company: Mapped["Company"] = relationship(back_populates="cash_flows")
    __table_args__ = (UniqueConstraint("company_id", "fiscal_year", name="uq_cf_company_year"),)


class Shareholding(Base):
    __tablename__ = "shareholding"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    fiscal_year: Mapped[int] = mapped_column(Integer)
    quarter: Mapped[int] = mapped_column(Integer)

    promoter_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    fii_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    dii_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    public_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    others_pct: Mapped[float | None] = mapped_column(Float, nullable=True)

    company: Mapped["Company"] = relationship(back_populates="shareholding")
    __table_args__ = (UniqueConstraint("company_id", "fiscal_year", "quarter", name="uq_shp_company_period"),)


class Ratios(Base):
    """Current snapshot of the valuation/quality ratios. One row per company.
    This is the table the SCREENER filters against, so every screener-able
    metric is a plain indexed column."""
    __tablename__ = "ratios"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), unique=True, index=True)

    pe_ratio: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    pb_ratio: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    roe: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    roce: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    debt_to_equity: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    dividend_yield: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    revenue_growth: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)   # YoY %
    profit_growth: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)    # YoY %
    market_cap: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)       # crores

    company: Mapped["Company"] = relationship(back_populates="ratios")


class PriceHistory(Base):
    __tablename__ = "price_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    date: Mapped[date] = mapped_column(Date)
    close: Mapped[float] = mapped_column(Float)
    volume: Mapped[int | None] = mapped_column(Integer, nullable=True)

    company: Mapped["Company"] = relationship(back_populates="prices")
    __table_args__ = (
        UniqueConstraint("company_id", "date", name="uq_price_company_date"),
        Index("ix_price_company_date", "company_id", "date"),
    )


class DataSyncLog(Base):
    """Audit trail for data imports/refreshes — powers the admin 'data sync
    monitoring' view."""
    __tablename__ = "data_sync_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source: Mapped[str] = mapped_column(String(64))            # "mock", "indianapi", "csv_import", ...
    scope: Mapped[str] = mapped_column(String(128))            # "all", "TCS", "sector:IT", ...
    status: Mapped[str] = mapped_column(String(32), default="running")  # running/success/failed
    companies_updated: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    success: Mapped[bool] = mapped_column(Boolean, default=False)
