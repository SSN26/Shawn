# $hawn Intelligent AI Payments Platform — System Architecture

## 1. Executive Overview

**Shawn (`$hawn`)** is a proprietary, self-hosted, voice-first intelligent AI payments ecosystem connecting individuals and businesses with:
- Schools and educational institutions (tuition, levies, termly invoices, student fee accounts)
- Municipalities and city councils (property rates, water bills, refuse & service charges)
- Electricity and water utility providers (ZETDC-style prepaid meter validation & token generation, post-paid water)
- Businesses and service providers (invoice retrieval, supplier & merchant payments)
- Licensed payment service providers and banks (sandboxed adapters for EcoCash, Paynow, ZimSwitch/Bank rails)

**Zero OpenAI Dependency:** Shawn uses 100% self-hosted / proprietary machine learning and voice technologies (Scikit-learn, XGBoost/PyTorch-compatible pipelines, Vosk / NVIDIA NeMo / wav2vec2 STT adapters, Piper TTS adapter, and deterministic workflow state machines).

---

## 2. High-Level Architecture

```text
+-----------------------------------------------------------------------------+
|                          CHANNELS & CLIENT APPS                             |
|  Next.js 16 Web App   |  Expo Mobile App (iOS/Android)  |  WhatsApp Webhook  |
|  - User Dashboard     |  - Voice-First Mic Home         |  - Conversational  |
|  - School/Council/Biz |  - PIN & Biometric Auth Gate    |    Text & Voice    |
|  - HQ Admin Portal    |  - Receipts & Reminders         |    Note Support    |
+-----------+---------------------------+--------------------------+----------+
            | HTTPS / WSS               | HTTPS / WSS              | HTTPS
            v                           v                          v
+-----------------------------------------------------------------------------+
|                     NGINX REVERSE PROXY & TLS TERMINATION                   |
+------------------------------------+----------------------------------------+
                                     |
                                     v
+-----------------------------------------------------------------------------+
|                    FASTAPI CORE PLATFORM (backend/app)                      |
|                                                                             |
|  +-----------------------+    +------------------------------------------+  |
|  | Security & Identity   |    | Proprietary AI & Voice Engine            |  |
|  | - JWT + Refresh       |    | - Voice Pipeline (VAD, Denoise, STT/TTS) |  |
|  | - Argon2/PBKDF2 PIN   |    | - Multi-lingual NLU (EN / Shona / Ndebele|  |
|  | - TOTP MFA + Device   |    | - Deterministic Dialogue Orchestrator    |  |
|  | - RBAC + Maker-Checker|    | - Anomaly & Intelligence Analytics       |  |
|  +-----------------------+    +--------------------+---------------------+  |
|                                                    |                        |
|  +-------------------------------------------------v---------------------+  |
|  | Payment Execution & Orchestration Engine                              |  |
|  | - 11-State Deterministic Transaction Machine (Decimal-only arithmetic) |  |
|  | - Idempotency Key Locking & Duplicate Prevention                      |  |
|  | - Explicit Authorization Gate (PIN + MFA verified before execution)   |  |
|  | - Provider Routing, HMAC Webhook Verification, Reconciliation, Refunds|  |
|  +-------------------------------------------------+---------------------+  |
|                                                    |                        |
|  +-------------------------------------------------v---------------------+  |
|  | Modular Institution & PSP Integration Adapters                        |  |
|  | - SchoolAdapter | MunicipalityAdapter | UtilityAdapter | Business     |  |
|  | - SandboxPaynow | SandboxEcoCash | SandboxZimswitchBank               |  |
|  +-----------------------------------------------------------------------+  |
+--------+-----------------------------+---------------------------+----------+
         |                             |                           |
         v                             v                           v
+------------------+         +------------------+        +--------------------+
|   PostgreSQL 16  |         |     Redis 7      |        |     RabbitMQ 3     |
| - 40 Normalized  |         | - Sessions       |        | - Payment Events   |
|   Tables         |         | - Dialogue State |        | - Reminders        |
| - Decimal(18,4)  |         | - Rate Limits    |        | - Webhook Retries  |
| - Audit Trails   |         | - Idempotency    |        | - Fraud Alerts     |
+------------------+         +------------------+        +--------------------+
```

---

## 3. Core Architectural Invariants

1. **AI Never Mutates Balances or Authorizes Payments:**
   The AI Intelligence Engine only interprets user intent, extracts slots, fetches verified bill details via read-only adapters, and prepares a structured `PaymentSummary` requiring **explicit user authentication (PIN/MFA + user confirmation)** before the Payment Processing Engine transitions a transaction past `AWAITING_AUTHORIZATION`.
2. **Voice Biometrics Are Never Sufficient Authorization:**
   Voice input drives natural-language convenience; all financial execution requires explicit PIN/MFA verification and a visual/spoken summary review (`Recipient`, `Account/Reference`, `Amount`, `Currency`, `Fee`, `Total Payable`).
3. **Decimal-Only Monetary Arithmetic:**
   All database columns (`NUMERIC(18, 4)`), schemas, fee calculations, settlements, and reconciliations use Python `decimal.Decimal` with explicit rounding (`ROUND_HALF_UP`). Floating-point types (`float`) are strictly prohibited in financial paths.
4. **Idempotency & Provider-Verified Settlement:**
   Every payment request carries a client `idempotency_key` enforced at the Redis + PostgreSQL unique constraint level. No payment transitions to `SUCCESSFUL` from frontend action alone; verified provider confirmation / HMAC-verified webhook is required.
5. **Zimbabwean Multi-Currency & Multi-Lingual Design:**
   Native support for `USD` and `ZiG` (Zimbabwe Gold) plus `ZAR`, and multi-lingual NLU + voice support across **English (`en`)**, **Shona (`sn`)**, and **isiNdebele (`nd`)**.
6. **Maker-Checker Governance:**
   Sensitive HQ Admin actions (approving institutional onboarding, changing platform fee schedules, suspending integrations, issuing administrative refunds) enforce dual-control maker-checker workflows recorded in immutable `audit_logs`.
