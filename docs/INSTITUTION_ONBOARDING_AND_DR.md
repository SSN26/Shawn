# $hawn Institution Onboarding, Compliance & Disaster Recovery Guide

## 1. Onboarding Institutions Without Live REST APIs

Many schools, rural/district municipalities, and SMEs operate legacy billing ledgers without real-time REST APIs. Shawn provides a documented three-tier onboarding path:

1. **KYB & HQ Maker-Checker Activation**
   - Institution submits registration, ZIMRA/Ministry registration certificate, and settlement bank/mobile-money details.
   - HQ Analyst submits onboarding (`/api/v1/admin/institutions/onboard`).
   - Distinct HQ Checker approves (`/api/v1/admin/maker-checker/requests/{id}/decide`), activating the `Institution` and `Biller`.
2. **CSV / Portal Ledger Sync (Zero-API Path)**
   - School bursars register students and issue termly fee invoices in `/portals` (School Portal).
   - Municipal billing officers bulk-upload balances via `/api/v1/portals/council/import-csv`.
   - Daily reconciliation reports are exported as CSV or settled automatically.
3. **API / Webhook Integration (Live Path)**
   - Institutions exposing REST APIs register their encrypted API credentials (`api_credentials_encrypted`, Fernet AES-encrypted at rest) and receive HMAC-SHA256 signed settlement webhooks.

---

## 2. Regulatory & Data Protection Design (Zimbabwe)

- **National Payment Systems Act / RBZ Oversight:** Shawn integrates strictly through licensed PSPs and banks (currently sandboxed adapters for EcoCash, Paynow, ZimSwitch). No production settlement occurs without commercial agreements and regulatory sign-off.
- **Cyber and Data Protection Act:**
  - PII (National IDs, institutional credentials) encrypted at rest via Fernet.
  - Payment PINs and passwords hashed with salted `scrypt`; raw card PAN/CVV data is never stored.
  - Consented AI training opt-in (`consent_ai_training`) strictly enforced before logging PII-scrubbed utterances.
  - 7-year immutable `audit_logs` retention policy.

---

## 3. Backup & Disaster Recovery Runbook

- **RPO Target:** <= 15 minutes (PostgreSQL WAL archiving + automated `scripts/backup.sh` snapshots with SHA-256 verification).
- **RTO Target:** <= 30 minutes via Kubernetes (`infra/k8s/shawn-deployment.yaml`) or `docker-compose.production.yml`.
- **Verification:** Monthly restore drill into UAT (`scripts/restore.sh`) + Alembic schema check (`alembic upgrade head`).
