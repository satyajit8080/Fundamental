# START HERE — OptionScope Complete Package

This zip contains the **complete OptionScope application** — the full frontend
and full backend, verified working. This file explains what's inside and the
two things you must supply yourself.

---

## ✅ What's in this package (everything code-related)

- **Full backend** — `backend/` — Python FastAPI server (26 files): Dhan API
  integration, analytics engine (Max Pain, PCR, OI walls, IV, Greeks,
  sentiment), Redis caching, WebSocket live feed, and the AI Market Brief
  (OpenRouter). 29 tests, all passing.
- **Full frontend** — `frontend/` — React + TypeScript dashboard (43 files):
  Simple view + Advanced view, option chain table, all charts, and the AI
  Market Brief panel. Type-checks clean, builds for production.
- **Docker setup** — `docker-compose.yml`, `backend/Dockerfile`,
  `frontend/Dockerfile`, `frontend/nginx.conf` — runs backend + Redis +
  frontend together.
- **Config templates** — `backend/.env.example`, `frontend/.env.example`.
- **Full docs** — `README.md` (architecture, API reference, deploy guide,
  Dhan API setup).

**Verified before packaging:**
- Backend: imports OK (24 routes), 29/29 tests pass
- Frontend: 0 TypeScript errors, lint clean, production build succeeds

---

## ⚠️ What is NOT in this package (you must supply these)

This zip is **code only**. It does NOT and CANNOT contain:

1. **Your secret keys** — your real Dhan API access token, Dhan client ID, and
   OpenRouter API key. The zip only has `.env.example` (a blank template).
   You put your real keys in `backend/.env` yourself (see below).

2. **Your server setup** — Docker installation, SSL certificates, domain/DNS,
   and any nginx changes you made on your VPS. Those stay on your server.

3. **Redis data** — any stored intraday snapshots/history live in your running
   Redis, not in this zip.

---

## 🔑 The keys you need to set

Copy the template and fill in your real values:

```bash
cd backend
cp .env.example .env
nano .env
```

Set these (the first two you already have; the third is for the AI brief):

```
DHAN_ACCESS_TOKEN=<your Dhan JWT token>
DHAN_CLIENT_ID=<your Dhan client id>
OPENROUTER_API_KEY=<your OpenRouter key from https://openrouter.ai/keys>
```

Leave `OPENROUTER_API_KEY` blank if you don't want the AI brief yet — the rest
of the app works fine without it.

---

## 🔐 Admin Panel (change keys + metadata via a web UI — no file editing)

There's now an admin panel at **`/admin`** (e.g. `https://yoursite.com/admin`)
where a non-technical person can change the Dhan key, add/remove the OpenRouter
key, and edit the page title / description / social-share preview — all through
a login-protected web form, without touching `.env` or SSH.

**To enable it**, set an admin password in `backend/.env`:
```
ADMIN_USERNAME=admin
ADMIN_PASSWORD=<choose a strong password>
ADMIN_JWT_SECRET=<run: openssl rand -base64 48>
```
Then restart the backend. Log in at `/admin` with that username + password.

- Keys changed in the panel take effect **immediately** (no restart), because
  they're stored in Redis and read at runtime, overriding `.env`.
- Keys are only ever shown **masked** in the UI (e.g. `sk-o••••cdef`).
- If `ADMIN_PASSWORD` is left empty, the panel is disabled and shows a
  "not configured" message — the rest of the app is unaffected.
- You can change the admin password from inside the panel after first login.

**About "SEO" here:** the panel's Site Metadata section controls the real
on-page metadata that applies to a single-page dashboard — the page title,
meta description, and social-share preview. Full content-style SEO (keyword
pages, blog content, sitemaps) does not apply to a live trading dashboard,
because there are no content pages for search engines to index. For real
search traffic you'd need a separate public marketing site in front of the app.

---

## 🚀 How to run it

### Local (Docker — simplest)
```bash
# from the project root, after setting backend/.env
docker compose up --build
# Frontend → http://localhost:8080
# Backend  → http://localhost:8000/docs
```

### Deploying an UPDATE to an existing VPS (IMPORTANT — do not wipe your server)
If you already have this running on a VPS, do NOT delete the old folder and
upload only this — that would erase your `backend/.env` secrets. Instead,
overlay it so your existing `.env` is preserved:

```bash
cd /path/to/app
cp -r option-chain-analyser option-chain-analyser.bak   # backup first
unzip -o option-chain-analyser.zip                       # updates code only
cat option-chain-analyser/backend/.env                   # CONFIRM your keys survived
# if .env got blanked, restore it:
#   cp option-chain-analyser.bak/backend/.env option-chain-analyser/backend/.env
cd option-chain-analyser
docker compose up -d --build backend frontend
```

`.env` is not inside the zip, so `unzip` cannot overwrite it — your secrets are
preserved automatically. The backup + `cat` check is just to be safe.

---

## 📋 What's the current state of the UI

- **Simple view** (default) — beginner-friendly: a Green/Red/Neutral verdict, a
  summary table, a simplified option chain, the AI brief, and a recap.
- **Advanced view** — the dense professional dashboard: full option chain
  table, PCR gauge, support/resistance, Greeks, charts, candlestick, and the AI
  brief.

NOTE: The dark "Sensibull-style trading terminal" restyle was only ever a
design mockup — it is NOT coded into this app. The Advanced view here is the
existing dense dashboard. If you want the terminal look built in, that's a
separate task.

---

## 📖 For full details

See `README.md` in the project root — it has the complete architecture, every
API endpoint, the Dhan API configuration guide, and production deployment
options (Vercel/Railway/Render/VPS).
