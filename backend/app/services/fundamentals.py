"""
Fundamentals service: the bridge between the provider, the database, and the
API layer.

  - ingest_all() / ingest_company(): pull from the provider, upsert into the DB
    (this is what the admin 'import / sync' actions call).
  - search(), get_company_detail(), run_screener(), list_sectors(),
    sector_companies(): the read queries the API endpoints use.

Redis caching sits in the routers for hot read paths; this layer is the
source of truth against Postgres.
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import (
    AnnualFinancials,
    BalanceSheet,
    CashFlow,
    Company,
    DataSyncLog,
    PriceHistory,
    QuarterlyFinancials,
    Ratios,
    Sector,
    Shareholding,
)
from app.providers import get_provider
from app.providers.mock import sector_description


# ---------------------------------------------------------------------------
# Ingest (provider -> DB)
# ---------------------------------------------------------------------------

async def _get_or_create_sector(session: AsyncSession, name: str | None) -> Sector | None:
    if not name:
        return None
    res = await session.execute(select(Sector).where(Sector.name == name))
    sector = res.scalar_one_or_none()
    if sector is None:
        sector = Sector(name=name, slug=name.lower().replace(" ", "-"), description=sector_description(name))
        session.add(sector)
        await session.flush()
    return sector


async def ingest_company(session: AsyncSession, symbol: str) -> bool:
    """Pull one company's full bundle from the provider and upsert it."""
    provider = get_provider()
    bundle = await provider.get_company(symbol)
    if bundle is None:
        return False

    p = bundle.profile
    sector = await _get_or_create_sector(session, p.sector)

    res = await session.execute(select(Company).where(Company.symbol == p.symbol))
    company = res.scalar_one_or_none()
    if company is None:
        company = Company(symbol=p.symbol)
        session.add(company)

    company.name = p.name
    company.exchange = p.exchange
    company.isin = p.isin
    company.sector_id = sector.id if sector else None
    company.description = p.description
    company.market_cap = p.market_cap
    company.current_price = p.current_price
    company.price_change_pct = p.price_change_pct
    company.industry = p.industry
    company.logo_url = p.logo_url
    await session.flush()

    # Replace child rows (simple, correct upsert for a refresh).
    for model in (AnnualFinancials, QuarterlyFinancials, BalanceSheet, CashFlow, Shareholding, PriceHistory):
        await session.execute(model.__table__.delete().where(model.company_id == company.id))

    for a in bundle.annual:
        session.add(AnnualFinancials(company_id=company.id, fiscal_year=a.fiscal_year, revenue=a.revenue,
                                     operating_profit=a.operating_profit, net_profit=a.net_profit, eps=a.eps,
                                     operating_margin=a.operating_margin))
    for q in bundle.quarterly:
        session.add(QuarterlyFinancials(company_id=company.id, fiscal_year=q.fiscal_year, quarter=q.quarter,
                                        revenue=q.revenue, operating_profit=q.operating_profit,
                                        net_profit=q.net_profit, eps=q.eps))
    for b in bundle.balance_sheet:
        session.add(BalanceSheet(company_id=company.id, fiscal_year=b.fiscal_year, total_assets=b.total_assets,
                                 total_liabilities=b.total_liabilities, total_equity=b.total_equity,
                                 total_debt=b.total_debt, cash_and_equivalents=b.cash_and_equivalents,
                                 reserves=b.reserves))
    for c in bundle.cash_flow:
        session.add(CashFlow(company_id=company.id, fiscal_year=c.fiscal_year, operating_cash_flow=c.operating_cash_flow,
                             investing_cash_flow=c.investing_cash_flow, financing_cash_flow=c.financing_cash_flow,
                             net_cash_flow=c.net_cash_flow, free_cash_flow=c.free_cash_flow))
    for s in bundle.shareholding:
        session.add(Shareholding(company_id=company.id, fiscal_year=s.fiscal_year, quarter=s.quarter,
                                 promoter_pct=s.promoter_pct, fii_pct=s.fii_pct, dii_pct=s.dii_pct,
                                 public_pct=s.public_pct, others_pct=s.others_pct))
    for pr in bundle.prices:
        session.add(PriceHistory(company_id=company.id, date=date.fromisoformat(pr.date), close=pr.close,
                                 volume=pr.volume))

    # Ratios (one row, upsert)
    r = bundle.ratios
    res = await session.execute(select(Ratios).where(Ratios.company_id == company.id))
    ratios = res.scalar_one_or_none()
    if ratios is None:
        ratios = Ratios(company_id=company.id)
        session.add(ratios)
    ratios.pe_ratio = r.pe_ratio
    ratios.pb_ratio = r.pb_ratio
    ratios.roe = r.roe
    ratios.roce = r.roce
    ratios.debt_to_equity = r.debt_to_equity
    ratios.dividend_yield = r.dividend_yield
    ratios.revenue_growth = r.revenue_growth
    ratios.profit_growth = r.profit_growth
    ratios.market_cap = r.market_cap

    return True


async def ingest_all(session: AsyncSession, source: str = "mock", scope: str = "all") -> DataSyncLog:
    """Refresh the whole universe from the provider, logging the sync."""
    log = DataSyncLog(source=source, scope=scope, status="running", started_at=datetime.now(timezone.utc))
    session.add(log)
    await session.flush()

    provider = get_provider()
    count = 0
    try:
        for profile in await provider.list_symbols():
            ok = await ingest_company(session, profile.symbol)
            if ok:
                count += 1
        log.status = "success"
        log.success = True
        log.companies_updated = count
        log.message = f"Ingested {count} companies from {source}."
    except Exception as exc:  # noqa: BLE001
        log.status = "failed"
        log.success = False
        log.message = str(exc)
        raise
    finally:
        log.finished_at = datetime.now(timezone.utc)
    return log


# ---------------------------------------------------------------------------
# Read queries
# ---------------------------------------------------------------------------

async def search(session: AsyncSession, query: str, limit: int = 10) -> list[Company]:
    q = f"%{query.lower()}%"
    stmt = (
        select(Company)
        .where(or_(func.lower(Company.symbol).like(q), func.lower(Company.name).like(q)))
        .limit(limit)
    )
    res = await session.execute(stmt)
    return list(res.scalars().all())


async def get_company_by_symbol(session: AsyncSession, symbol: str) -> Company | None:
    stmt = (
        select(Company)
        .where(func.lower(Company.symbol) == symbol.lower())
        .options(
            selectinload(Company.sector),
            selectinload(Company.ratios),
            selectinload(Company.annual),
            selectinload(Company.quarterly),
            selectinload(Company.balance_sheets),
            selectinload(Company.cash_flows),
            selectinload(Company.shareholding),
            selectinload(Company.prices),
        )
    )
    res = await session.execute(stmt)
    return res.scalar_one_or_none()


async def list_sectors(session: AsyncSession) -> list[tuple[Sector, int]]:
    stmt = (
        select(Sector, func.count(Company.id))
        .outerjoin(Company, Company.sector_id == Sector.id)
        .group_by(Sector.id)
        .order_by(Sector.name)
    )
    res = await session.execute(stmt)
    return [(row[0], row[1]) for row in res.all()]


async def sector_companies(session: AsyncSession, slug: str) -> list[Company]:
    stmt = (
        select(Company)
        .join(Sector, Company.sector_id == Sector.id)
        .where(Sector.slug == slug)
        .options(selectinload(Company.ratios), selectinload(Company.sector))
        .order_by(Company.market_cap.desc().nullslast())
    )
    res = await session.execute(stmt)
    return list(res.scalars().all())


# Screener: map filter keys to Ratios columns.
_SCREENER_COLUMNS = {
    "market_cap": Ratios.market_cap,
    "pe_ratio": Ratios.pe_ratio,
    "pb_ratio": Ratios.pb_ratio,
    "roe": Ratios.roe,
    "roce": Ratios.roce,
    "revenue_growth": Ratios.revenue_growth,
    "profit_growth": Ratios.profit_growth,
    "dividend_yield": Ratios.dividend_yield,
    "debt_to_equity": Ratios.debt_to_equity,
}


async def run_screener(
    session: AsyncSession,
    filters: list[dict],
    sort_by: str = "market_cap",
    descending: bool = True,
    limit: int = 50,
) -> list[Company]:
    """filters: [{field, op, value}] where op in gte/lte/gt/lt/eq."""
    stmt = select(Company).join(Ratios, Ratios.company_id == Company.id).options(
        selectinload(Company.ratios), selectinload(Company.sector)
    )
    for f in filters:
        col = _SCREENER_COLUMNS.get(f.get("field", ""))
        if col is None:
            continue
        op = f.get("op", "gte")
        val = f.get("value")
        if val is None:
            continue
        if op == "gte":
            stmt = stmt.where(col >= val)
        elif op == "lte":
            stmt = stmt.where(col <= val)
        elif op == "gt":
            stmt = stmt.where(col > val)
        elif op == "lt":
            stmt = stmt.where(col < val)
        elif op == "eq":
            stmt = stmt.where(col == val)

    sort_col = _SCREENER_COLUMNS.get(sort_by, Ratios.market_cap)
    stmt = stmt.order_by(sort_col.desc().nullslast() if descending else sort_col.asc().nullsfirst()).limit(limit)
    res = await session.execute(stmt)
    return list(res.scalars().all())


async def latest_sync(session: AsyncSession, limit: int = 10) -> list[DataSyncLog]:
    stmt = select(DataSyncLog).order_by(DataSyncLog.started_at.desc()).limit(limit)
    res = await session.execute(stmt)
    return list(res.scalars().all())
