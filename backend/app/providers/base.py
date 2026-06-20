"""
Fundamentals data-provider abstraction.

This is the seam that keeps you from being locked into any one data source.
Every provider (mock now; Dhan-if-supported / IndianAPI / FinEdge / CSV later)
implements the same `FundamentalsProvider` interface returning the same DTOs.
Switching sources is then a config change + one new adapter class — zero
changes to the database layer, APIs, or frontend.

The DTOs below are plain dataclasses (provider-agnostic). The ingest service
maps them into the SQLAlchemy models.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class CompanyProfileDTO:
    symbol: str
    name: str
    exchange: str = "NSE"
    isin: str | None = None
    sector: str | None = None
    industry: str | None = None
    description: str | None = None
    market_cap: float | None = None
    current_price: float | None = None
    price_change_pct: float | None = None
    logo_url: str | None = None


@dataclass
class RatiosDTO:
    pe_ratio: float | None = None
    pb_ratio: float | None = None
    roe: float | None = None
    roce: float | None = None
    debt_to_equity: float | None = None
    dividend_yield: float | None = None
    revenue_growth: float | None = None
    profit_growth: float | None = None
    market_cap: float | None = None


@dataclass
class AnnualRowDTO:
    fiscal_year: int
    revenue: float | None = None
    operating_profit: float | None = None
    net_profit: float | None = None
    eps: float | None = None
    operating_margin: float | None = None


@dataclass
class QuarterRowDTO:
    fiscal_year: int
    quarter: int
    revenue: float | None = None
    operating_profit: float | None = None
    net_profit: float | None = None
    eps: float | None = None


@dataclass
class BalanceSheetRowDTO:
    fiscal_year: int
    total_assets: float | None = None
    total_liabilities: float | None = None
    total_equity: float | None = None
    total_debt: float | None = None
    cash_and_equivalents: float | None = None
    reserves: float | None = None


@dataclass
class CashFlowRowDTO:
    fiscal_year: int
    operating_cash_flow: float | None = None
    investing_cash_flow: float | None = None
    financing_cash_flow: float | None = None
    net_cash_flow: float | None = None
    free_cash_flow: float | None = None


@dataclass
class ShareholdingRowDTO:
    fiscal_year: int
    quarter: int
    promoter_pct: float | None = None
    fii_pct: float | None = None
    dii_pct: float | None = None
    public_pct: float | None = None
    others_pct: float | None = None


@dataclass
class PriceRowDTO:
    date: str  # ISO date
    close: float
    volume: int | None = None


@dataclass
class CompanyBundleDTO:
    """Everything a provider returns for one company — the full fundamentals
    payload the ingest service writes into the DB."""
    profile: CompanyProfileDTO
    ratios: RatiosDTO
    annual: list[AnnualRowDTO] = field(default_factory=list)
    quarterly: list[QuarterRowDTO] = field(default_factory=list)
    balance_sheet: list[BalanceSheetRowDTO] = field(default_factory=list)
    cash_flow: list[CashFlowRowDTO] = field(default_factory=list)
    shareholding: list[ShareholdingRowDTO] = field(default_factory=list)
    prices: list[PriceRowDTO] = field(default_factory=list)


class FundamentalsProvider(ABC):
    """Interface every data source implements."""

    name: str = "base"

    @abstractmethod
    async def list_symbols(self) -> list[CompanyProfileDTO]:
        """Return the universe of companies this provider can supply (used to
        seed the company list + search index)."""
        ...

    @abstractmethod
    async def get_company(self, symbol: str) -> CompanyBundleDTO | None:
        """Return the full fundamentals bundle for one company."""
        ...

    async def aclose(self) -> None:
        """Override if the provider holds network resources."""
        return None
