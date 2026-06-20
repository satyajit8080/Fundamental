# Fundamentals Platform — Build Status & Plan

This documents the fundamentals platform (Screener.in-style modules) being
integrated into OptionScope. It is being built in dependency order. This file
is the honest status: what's done and verified, and what's next.

---

## Data source decision (the gate)

- **Scraping Screener.in / NSE was ruled out** — it violates their terms, is
  legally exposed, brittle, and risks showing wrong financial data. Same line
  you correctly drew on the SEO link-spam tool.
- **Approach:** the system is built against a **provider abstraction** with a
  **mock provider** (realistic synthetic data) so everything can be built and
  tested now. A real, licensed source (Dhan-if-it-supports-fundamentals,
  IndianAPI, FinEdge, or CSV import) plugs in later as one adapter — **no
  feature code changes**.
- **ACTION FOR YOU:** check your Dhan API docs for a *fundamentals* endpoint
  (balance sheet / ratios / financials — not just the stock page that displays
  them). If it exists, we use Dhan. If not (likely), pick IndianAPI or FinEdge.

## Database

- **PostgreSQL** in production (added as a docker-compose service), **SQLite**
  for local dev — same code, via `DATABASE_URL`.
- Redis stays as the hot-cache layer in front.

---

## ✅ DONE & VERIFIED (this checkpoint)

**Backend foundation — the layer everything else sits on:**

1. **Database models** (`app/db/models.py`) — 10 tables: sectors, companies,
   annual_financials, quarterly_financials, balance_sheet, cash_flow,
   shareholding, ratios, price_history, data_sync_log. Indexed for search +
   screener. Postgres-ready, SQLite-verified.
2. **DB engine/session** (`app/db/base.py`) — async, Postgres-or-SQLite,
   optional/isolated (empty `DATABASE_URL` disables the feature cleanly).
3. **Provider abstraction** (`app/providers/base.py`) — the interface + DTOs
   that keep you un-locked-in from any data source.
4. **Mock provider** (`app/providers/mock.py`) — realistic synthetic data for
   **22 real Indian companies across all 7 sectors** (TCS, INFY, HDFCBANK,
   RELIANCE, SUNPHARMA, MARUTI, ITC, DLF, …), with 6 yrs annual financials,
   8 qtrs results, balance sheets, cash flows, shareholding, 120d price history,
   and derived consistent ratios.
5. **Provider factory** (`app/providers/__init__.py`) — config-driven selection.
6. **Fundamentals service** (`app/services/fundamentals.py`) — ingest
   (provider→DB upsert + sync logging) and all read queries: search, company
   detail, screener (9 filters), sector list + sector companies.

**Verified working** against SQLite:
- 22 companies ingested
- Search by name ("tata"→TCS, TATAMOTORS) and symbol ("INFY"→Infosys)
- Full company detail (TCS: PE 48.6, ROE 21.7%, 6yrs financials, 120 prices)
- Screener (ROCE≥20 & D/E≤0.5 → TCS, NESTLEIND, SUNPHARMA, …)
- All 7 sectors with company counts
- **Existing app untouched: 33 routes, 29 tests still pass**

---

## ⏳ NEXT (remaining modules, on this foundation)

**Backend:**
- Pydantic response schemas for the fundamentals API
- Routers: `companies` (search + detail + per-statement endpoints),
  `screener`, `sectors` — wire to the verified service
- AI features (`fundamentals_ai`) — reuses the OpenRouter `brief` service +
  no-advice guard: company summary, financial analysis, risk analysis,
  competitor comparison, natural-language screener ("debt-free ROCE>20%",
  "undervalued IT stocks", "compare TCS and Infosys")
- Admin ETL endpoints (behind existing admin auth): trigger import, sync
  monitoring (reads data_sync_log), manage companies
- docker-compose: add Postgres service; config/.env additions

**Frontend (modules 1–5 UI + module 3 charts):**
- Stock search with autocomplete (reuse design system)
- Company analysis page (~16 sections) — overview, ratios, statements, results
- 5 chart types (Recharts, reusing existing chart components): revenue, profit,
  EPS, price, shareholding
- Screener UI (9 filters)
- 7 sector pages
- AI feature panels
- Admin ETL UI

**Module 9 (Performance) — needs discussion:**
- "SSR" is the big one: your app is a **Vite SPA**, not SSR. True SSR means
  migrating to Next.js or adding a Node SSR server — a significant
  re-architecture that touches the whole frontend and deployment. Redis
  caching + optimized queries are straightforward and will be done; SSR should
  be a separate, deliberate decision (it's the single largest item in the whole
  request and changes how you deploy).

**Module 10 (Docs):** architecture, deployment, API docs — updated last, once
the surface is final.

---

## Why it's built this way (not all-at-once)

A Screener.in-scale platform can't be delivered as 10 finished modules in one
pass to a bar that actually works — and faking completeness with hollow files
would be worse than useless. Building in dependency order (DB → provider →
service → APIs → UI → AI → admin → perf → docs) means each layer is real and
verified before the next is stacked on it. The foundation above is done and
proven; the rest builds on it.
