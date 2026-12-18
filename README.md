# $hawn — Intelligent AI Payments Platform

**Shawn (`$hawn`)** is a proprietary, self-hosted, voice-first intelligent AI payments ecosystem connecting **Schools**, **City Councils / Municipalities**, **Electricity & Water Utilities**, **Businesses**, and **Licensed Payment Providers**.

- **Zero OpenAI Dependency:** Powered by self-hosted Scikit-learn multilingual NLU (English, ChiShona, isiNdebele), DSP Voice Activity Detection + spectral noise suppression, Vosk/NeMo/wav2vec2 STT adapters, Piper TTS adapter, and deterministic financial state machines.
- **Strict Financial Controls:** `Decimal`-only arithmetic, 11-state transaction lifecycle, Redis + PostgreSQL idempotency keys, explicit PIN + TOTP MFA payment authorization (voice biometrics alone never authorize payments), HMAC-signed webhooks, and HQ Maker-Checker dual control.

## Quick Start (Local Development)

### 1. Backend & ML Engine
```bash
cd Shawn
backend/.venv/Scripts/python.exe ml/pipelines/train_intent_model.py
backend/.venv/Scripts/python.exe ml/pipelines/evaluate.py
cd backend && .venv/Scripts/uvicorn app.main:app --reload --port 8000
```
API Docs: `http://localhost:8000/docs` • Health: `http://localhost:8000/health` • Metrics: `http://localhost:8000/metrics`

### 2. Next.js 16 Web Platform & Portals
```bash
cd Shawn/web
npm install
npm run dev
```
Web App: `http://localhost:3000` (Citizen App `/`, Institution Portals `/portals`, HQ Admin `/admin`)

### 3. Docker Full Stack (PostgreSQL, Redis, RabbitMQ, API, Worker, Web, Nginx, Prometheus, Grafana)
```bash
cd Shawn
docker compose up --build
```

## Sandbox Demo Accounts
- **Citizen:** `tendai.moyo@shawn.local` / `ShawnCitizen2026!` (Payment PIN: `1234`)
- **School Bursar:** `bursar@stgeorges.shawn.local` / `ShawnSchool2026!`
- **Council Billing:** `billing@hararecouncil.shawn.local` / `ShawnCouncil2026!`
- **Business Finance:** `finance@techserve.shawn.local` / `ShawnBusiness2026!`
- **HQ Maker Admin:** `hq.admin@shawn.local` / `ShawnHQAdmin2026!`
- **HQ Checker Admin:** `hq.checker@shawn.local` / `ShawnHQChecker2026!`
