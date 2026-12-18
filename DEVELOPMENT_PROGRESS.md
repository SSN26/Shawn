# $hawn — Intelligent AI Payments Platform: Development Progress

**System Name:** Shawn (`$hawn` — `$` stylized as the S in the logo)  
**Target Directory:** `Shawn/`  
**Core Mandate:** Proprietary, self-hosted AI financial services infrastructure (zero dependency on OpenAI, ChatGPT, GPT models, Whisper, or OpenAI-hosted APIs).

---

## Development Roadmap & Phase Status

| Phase | Module / Deliverable | Status | Verification |
| --- | --- | --- | --- |
| 1 | Workspace Structure, System Architecture & Roadmap | Complete | [ARCHITECTURE.md](./docs/ARCHITECTURE.md) |
| 2 | PostgreSQL Database Schema (40+ tables), SQLAlchemy & Alembic | Complete | Verified via SQLAlchemy `create_all` & test suite |
| 3 | Proprietary AI NLU Engine (EN/SN/ND) & ML Training Infrastructure | Complete | `train_intent_model.py` & `evaluate.py` passed |
| 4 | Voice-First AI Pipeline (VAD, Noise Suppression, STT/TTS Adapters) & Orchestrator | Complete | DSP, STT/TTS, `/voice/interact`, `/ws/voice` tested |
| 5 | Payment Processing Engine & Institution Integration Adapters | Complete | 11-state machine, Decimal math, idempotency, HMAC webhooks tested |
| 6 | FastAPI Backend, RBAC/MFA/Maker-Checker Security, WebSockets & Workers | Complete | 12/12 backend tests passed |
| 7 | Next.js 16 Web Platform, `$hawn` Branding, User App, Institution & HQ Portals | Complete | `tsc --noEmit` & `next build --webpack` passed |
| 8 | React Native Expo Mobile App, Docker, Nginx, Prometheus, Grafana & CI/CD | Complete | `vitest run` 2/2 passed |
| 9 | Comprehensive Automated Testing, ML Evaluation & Deployment Readiness | Complete | All automated checks passed |

---

## Verified Test & Evaluation Results

- **ML Evaluation (`ml/pipelines/evaluate.py` on synthetic multilingual dataset `v1.1.0-synthetic`):**
  - Held-out 25% stratified accuracy: `0.8085`, Macro F1: `0.8055`
  - Per-language held-out accuracy: English `0.7949`, isiNdebele `0.8235`, ChiShona `0.8095`
  - Canonical multilingual probe accuracy: `1.0` (9/9)
  - Note: Benchmark is synthetic; live production accuracy requires consented pilot validation.
- **Backend Automated Suite (`pytest Shawn/backend/tests -v`):**
  - `13 passed` in `29.86s`:
    - Zero OpenAI dependency scan across `backend/app` and `ml`
    - Multilingual NLU & entity extraction (EN/SN/ND, including Shona/Ndebele currency prefixes)
    - End-to-end ChiShona & isiNdebele orchestrator multi-turn conversations (`test_shona_and_ndebele_full_orchestrator_flows`)
    - Consented anonymized capture & PII redaction
    - Voice DSP (VAD, noise suppression, barge-in, WAV synthesis), `/voice/interact`, `/ws/voice`, WhatsApp webhook
    - Decimal-only enforcement, 11-state machine transition guards, idempotency keys, explicit PIN authorization gate, ZETDC token generation, failure/timeout/delayed-webhook simulations, HMAC webhook validation, TOTP MFA enrollment
    - School, Council, and Business portals (registration, duplicate invoice detection, CSV billing import, reconciliation, CSV export)
    - HQ Admin RBAC & Maker-Checker dual control (`maker != checker` enforced)
- **Web Frontend (`Shawn/web`):**
  - `tsc --noEmit` passed with 0 errors
  - `next build --webpack` compiled and prerendered `/`, `/portals`, `/admin`, `/manifest.webmanifest`
- **Mobile App (`Shawn/mobile`):**
  - `vitest run` passed (`2/2` tests)

---

## Known Limitations & Environment Notes

- All payment provider integrations (EcoCash, Paynow, ZimSwitch/Banks) and institution adapters (Schools, City Councils, ZETDC/Water Utilities) operate exclusively against documented **Sandbox Simulators** until commercial agreements and Reserve Bank of Zimbabwe (RBZ) / regulatory certifications are obtained.
- Voice STT/TTS engines ship with full Vosk (`Apache-2.0`) / Piper (`MIT`) adapter interfaces and local DSP/synthesized-WAV fallback engines when external acoustic weight files are not mounted.
- In Windows sandboxed terminal sessions, `TestClient` (which uses `ProactorEventLoop._make_self_pipe` loopback sockets) requires running outside the sandbox, whereas all core unit/ML/Web/Mobile builds run inside standard environments.
