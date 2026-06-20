"""
Mock fundamentals provider.

Returns realistic, internally-consistent synthetic data for a curated set of
well-known Indian companies spanning all 7 sectors. This lets the ENTIRE
fundamentals feature — search, company pages, charts, screener, sector views,
AI analysis — be built, tested, and demoed with zero dependency on a paid data
source. When you connect a real provider, it implements the same interface and
this is swapped out via config.

The numbers are plausible (right order of magnitude, consistent ratios derived
from the financials) but are NOT real market data and must not be treated as
such. The seed is deterministic so the same company always yields the same
data across restarts.
"""
from __future__ import annotations

import hashlib

from app.providers.base import (
    AnnualRowDTO,
    BalanceSheetRowDTO,
    CashFlowRowDTO,
    CompanyBundleDTO,
    CompanyProfileDTO,
    FundamentalsProvider,
    PriceRowDTO,
    QuarterRowDTO,
    RatiosDTO,
    ShareholdingRowDTO,
)

# Curated universe: (symbol, name, sector, industry, ~price, ~mcap_cr, base_revenue_cr)
_UNIVERSE = [
    # IT
    ("TCS", "Tata Consultancy Services", "IT", "IT Services", 4120.0, 1490000, 240000),
    ("INFY", "Infosys", "IT", "IT Services", 1850.0, 770000, 153000),
    ("WIPRO", "Wipro", "IT", "IT Services", 540.0, 282000, 90000),
    ("HCLTECH", "HCL Technologies", "IT", "IT Services", 1680.0, 455000, 109000),
    # Banking
    ("HDFCBANK", "HDFC Bank", "Banking", "Private Bank", 1690.0, 1285000, 280000),
    ("ICICIBANK", "ICICI Bank", "Banking", "Private Bank", 1240.0, 872000, 215000),
    ("SBIN", "State Bank of India", "Banking", "Public Bank", 820.0, 732000, 460000),
    ("KOTAKBANK", "Kotak Mahindra Bank", "Banking", "Private Bank", 1760.0, 350000, 95000),
    # Pharma
    ("SUNPHARMA", "Sun Pharmaceutical", "Pharma", "Pharmaceuticals", 1720.0, 412000, 48000),
    ("DRREDDY", "Dr. Reddy's Laboratories", "Pharma", "Pharmaceuticals", 1280.0, 213000, 28000),
    ("CIPLA", "Cipla", "Pharma", "Pharmaceuticals", 1510.0, 122000, 25000),
    # Auto
    ("MARUTI", "Maruti Suzuki India", "Auto", "Passenger Vehicles", 11200.0, 352000, 141000),
    ("TATAMOTORS", "Tata Motors", "Auto", "Automobiles", 980.0, 360000, 437000),
    ("M&M", "Mahindra & Mahindra", "Auto", "Automobiles", 2840.0, 353000, 138000),
    # FMCG
    ("HINDUNILVR", "Hindustan Unilever", "FMCG", "Personal Products", 2380.0, 559000, 61000),
    ("ITC", "ITC", "FMCG", "Diversified FMCG", 470.0, 587000, 71000),
    ("NESTLEIND", "Nestle India", "FMCG", "Packaged Foods", 2540.0, 245000, 24000),
    # Energy
    ("RELIANCE", "Reliance Industries", "Energy", "Oil & Gas / Diversified", 2950.0, 1995000, 970000),
    ("ONGC", "Oil & Natural Gas Corporation", "Energy", "Oil Exploration", 270.0, 339000, 650000),
    ("NTPC", "NTPC", "Energy", "Power Generation", 365.0, 354000, 178000),
    # Realty
    ("DLF", "DLF", "Realty", "Real Estate", 840.0, 208000, 6500),
    ("GODREJPROP", "Godrej Properties", "Realty", "Real Estate", 2780.0, 77000, 4000),
]

_SECTOR_DESCRIPTIONS = {
    "Banking": "Banks and lending institutions — sensitive to interest rates, credit growth and asset quality.",
    "IT": "Information technology services and products — export-driven, sensitive to global tech spending and the rupee.",
    "Pharma": "Pharmaceutical manufacturers — regulated, with US/EU exposure and R&D pipelines.",
    "Auto": "Automobile makers and suppliers — cyclical, tied to consumer demand and input costs.",
    "FMCG": "Fast-moving consumer goods — defensive, steady demand, rural/urban consumption driven.",
    "Energy": "Oil, gas and power companies — capital-intensive, commodity-price linked.",
    "Realty": "Real-estate developers — cyclical, sensitive to interest rates and housing demand.",
}


def _seed(symbol: str) -> int:
    return int(hashlib.md5(symbol.encode()).hexdigest(), 16)


def _rng(seed: int):
    """Tiny deterministic LCG -> floats in [0,1). Avoids importing random for
    reproducibility independent of global state."""
    state = seed & 0xFFFFFFFF

    def nxt() -> float:
        nonlocal state
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        return state / 0x7FFFFFFF

    return nxt


CURRENT_FY = 2025
YEARS = 6  # history depth


class MockProvider(FundamentalsProvider):
    name = "mock"

    async def list_symbols(self) -> list[CompanyProfileDTO]:
        return [
            CompanyProfileDTO(
                symbol=sym, name=name, exchange="NSE", sector=sector, industry=industry,
                current_price=price, market_cap=float(mcap),
            )
            for (sym, name, sector, industry, price, mcap, _rev) in _UNIVERSE
        ]

    async def get_company(self, symbol: str) -> CompanyBundleDTO | None:
        row = next((u for u in _UNIVERSE if u[0] == symbol.upper()), None)
        if row is None:
            return None
        sym, name, sector, industry, price, mcap, base_rev = row
        rnd = _rng(_seed(sym))

        # --- growth + margins (sector-flavoured) ---
        growth = 0.06 + rnd() * 0.16          # 6%-22% annual revenue growth
        op_margin = (0.18 + rnd() * 0.16) if sector in ("IT", "FMCG", "Pharma") else (0.10 + rnd() * 0.12)
        net_margin = op_margin * (0.62 + rnd() * 0.2)
        shares_cr = max(50.0, mcap / max(price, 1.0))  # crore shares (mcap/price)

        # --- annual history (oldest -> newest) ---
        annual: list[AnnualRowDTO] = []
        balance: list[BalanceSheetRowDTO] = []
        cash: list[CashFlowRowDTO] = []
        rev = base_rev / ((1 + growth) ** (YEARS - 1))
        for i in range(YEARS):
            fy = CURRENT_FY - (YEARS - 1) + i
            rev_y = rev * ((1 + growth) ** i) * (0.97 + rnd() * 0.06)
            op = rev_y * op_margin * (0.95 + rnd() * 0.1)
            net = rev_y * net_margin * (0.95 + rnd() * 0.1)
            eps = net / shares_cr
            annual.append(AnnualRowDTO(fy, round(rev_y), round(op), round(net), round(eps, 2), round(op_margin * 100, 1)))

            assets = rev_y * (1.2 + rnd() * 0.8)
            debt = assets * (0.0 + rnd() * 0.35) if sector != "Banking" else assets * (0.6 + rnd() * 0.2)
            equity = assets - assets * (0.3 + rnd() * 0.2) - debt * 0.3
            cashbal = assets * (0.05 + rnd() * 0.12)
            balance.append(BalanceSheetRowDTO(fy, round(assets), round(assets - equity), round(equity),
                                              round(debt), round(cashbal), round(equity * 0.8)))

            ocf = net * (1.0 + rnd() * 0.5)
            icf = -rev_y * (0.05 + rnd() * 0.1)
            fcf_fin = -net * (0.2 + rnd() * 0.4)
            fcf = ocf + icf
            cash.append(CashFlowRowDTO(fy, round(ocf), round(icf), round(fcf_fin),
                                       round(ocf + icf + fcf_fin), round(fcf)))

        # --- quarterly (last 8 quarters, derived from latest annual) ---
        quarterly: list[QuarterRowDTO] = []
        latest_rev = annual[-1].revenue or base_rev
        for j in range(8):
            idx = j
            fy = CURRENT_FY - 1 + (idx // 4)
            q = (idx % 4) + 1
            qrev = (latest_rev / 4) * (0.9 + rnd() * 0.2) * (1 + growth * (j / 8))
            qnet = qrev * net_margin * (0.9 + rnd() * 0.2)
            quarterly.append(QuarterRowDTO(fy, q, round(qrev), round(qrev * op_margin), round(qnet),
                                           round(qnet / shares_cr, 2)))

        # --- shareholding (last 4 quarters) ---
        shareholding: list[ShareholdingRowDTO] = []
        promoter = 40 + rnd() * 35
        for j in range(4):
            fy = CURRENT_FY - 1 + (j // 4)
            q = (j % 4) + 1
            fii = (8 + rnd() * 18)
            dii = (6 + rnd() * 16)
            pub = max(2.0, 100 - promoter - fii - dii)
            shareholding.append(ShareholdingRowDTO(fy, q, round(promoter, 2), round(fii, 2),
                                                   round(dii, 2), round(pub, 2), 0.0))

        # --- price history (~120 trading days) ---
        prices: list[PriceRowDTO] = []
        p = price * (0.82 + rnd() * 0.1)
        from datetime import date, timedelta
        start = date(2025, 1, 2)
        for d in range(120):
            p = max(1.0, p * (1 + (rnd() - 0.48) * 0.03))
            prices.append(PriceRowDTO((start + timedelta(days=d)).isoformat(), round(p, 2),
                                      int(100000 + rnd() * 900000)))
        # pin last close near the quoted price
        prices[-1] = PriceRowDTO(prices[-1].date, round(price, 2), prices[-1].volume)

        # --- ratios (derived from the financials so they're consistent) ---
        latest = annual[-1]
        prev = annual[-2]
        latest_bs = balance[-1]
        eps_v = latest.eps or 1.0
        bvps = (latest_bs.total_equity or 1.0) / shares_cr
        roe = (latest.net_profit or 0) / max(latest_bs.total_equity or 1, 1) * 100
        roce = (latest.operating_profit or 0) / max((latest_bs.total_equity or 0) + (latest_bs.total_debt or 0), 1) * 100
        d_e = (latest_bs.total_debt or 0) / max(latest_bs.total_equity or 1, 1)
        rev_growth = ((latest.revenue or 1) / max(prev.revenue or 1, 1) - 1) * 100
        prof_growth = ((latest.net_profit or 1) / max(prev.net_profit or 1, 1) - 1) * 100
        ratios = RatiosDTO(
            pe_ratio=round(price / max(eps_v, 0.1), 1),
            pb_ratio=round(price / max(bvps, 0.1), 2),
            roe=round(roe, 1),
            roce=round(roce, 1),
            debt_to_equity=round(d_e, 2),
            dividend_yield=round(rnd() * 2.5, 2),
            revenue_growth=round(rev_growth, 1),
            profit_growth=round(prof_growth, 1),
            market_cap=float(mcap),
        )

        profile = CompanyProfileDTO(
            symbol=sym, name=name, exchange="NSE", sector=sector, industry=industry,
            description=f"{name} is a leading Indian company in the {sector} sector ({industry}).",
            market_cap=float(mcap), current_price=price,
            price_change_pct=round((rnd() - 0.5) * 3, 2),
        )

        return CompanyBundleDTO(
            profile=profile, ratios=ratios, annual=annual, quarterly=quarterly,
            balance_sheet=balance, cash_flow=cash, shareholding=shareholding, prices=prices,
        )


def sector_description(name: str) -> str:
    return _SECTOR_DESCRIPTIONS.get(name, "")
