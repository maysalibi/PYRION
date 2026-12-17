# PYRION — Installation & Operations Guide (Windows 11)

## Prerequisites

- **Windows 11** with PowerShell 7+ (`pwsh`) or Windows PowerShell
- **Docker Desktop** (for PostgreSQL 16 + PostGIS 3.4 or full containerized stack)
- **Python 3.12+** (verified on Python 3.13.6)
- **Node.js 20+** and **npm 10+** (verified on Node v22.22.1)

---

## 1. Environment Configuration

Copy `.env.example` to `.env` in the repository root:

```powershell
Copy-Item .env.example .env
```

Edit `.env` to configure:
- `PYRION_JWT_SECRET`: Replace with a strong random string (`python -c "import secrets; print(secrets.token_urlsafe(48))"`).
- `NASA_FIRMS_MAP_KEY`: Optional live NASA FIRMS API key from https://firms.modaps.eosdis.nasa.gov/api/area/.
- `CDS_API_KEY` & `CDS_API_URL`: Optional Copernicus Climate Data Store credentials from https://cds.climate.copernicus.eu/.

> **Demonstration Mode Notice:** If `NASA_FIRMS_MAP_KEY` or `CDS_API_KEY` are left blank, PYRION seeds a deterministic demonstration baseline (`seed=42`) explicitly tagged `simulated_demonstration` in all database records, API responses, and UI badges. You can also upload real FIRMS CSV and ERA5 NetCDF (`.nc`) files in **Module 9 (Data Management)**.

---

## 2. Option A — Full Stack via Docker Compose

```powershell
docker compose up --build -d
```

Services started:
- `pyrion-postgis`: PostgreSQL 16 + PostGIS 3.4 on port `5432`
- `pyrion-backend`: FastAPI + Alembic migrations + bootstrap on `http://localhost:8000`
- `pyrion-frontend`: Nginx + React production build on `http://localhost:3000`

Check health:
```powershell
Invoke-RestMethod http://localhost:8000/api/v1/health
```

---

## 3. Option B — Local Development (Windows 11 PowerShell)

### 3.1 Python Virtual Environment & Backend Dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3.2 Start PostgreSQL + PostGIS (Recommended) or Use Local SQLite Fallback

Start PostGIS container only:
```powershell
docker compose up -d postgres
```
Or, for quick local development without Docker Postgres, set in `.env`:
```env
DATABASE_URL=sqlite:///./data/pyrion.db
```

### 3.3 Run Database Migrations & Bootstrap

```powershell
$env:PYTHONPATH = "."
.\.venv\Scripts\python.exe -m alembic -c database/alembic.ini upgrade head
.\.venv\Scripts\python.exe -m backend.app.bootstrap
```

### 3.4 Run Independent ML Training CLI (Optional Re-run)

```powershell
$env:PYTHONPATH = "."
.\.venv\Scripts\python.exe -m ml.train --horizons 24 48 72
```

### 3.5 Start Backend API Server

```powershell
$env:PYTHONPATH = "."
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

### 3.6 Start Frontend Development Server

In a second PowerShell terminal:
```powershell
Set-Location frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## 4. Running Automated Tests

### Backend Unit, Pipeline, ML & API Tests
```powershell
$env:PYTHONPATH = "."
.\.venv\Scripts\python.exe -m pytest tests -v
```

### Frontend Component & Build Verification
```powershell
Set-Location frontend
npm run test
npm run build
```

---

## 5. Default Bootstrap Accounts (Development)

Configured via `.env` (`PYRION_BOOTSTRAP_ADMIN_EMAIL` / `PYRION_BOOTSTRAP_ANALYST_EMAIL`):
- **Admin:** `admin@pyrion.local` / `PyrionAdmin!2026` (full access including model retraining & audit logs)
- **Analyst:** `analyst@pyrion.local` / `PyrionAnalyst!2026` (data syncs, CSV/NetCDF uploads, alert rules & acknowledgement, fire incident confirmation)

Change these passwords immediately in `.env` before any shared or production deployment.
