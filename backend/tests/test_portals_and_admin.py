"""Tests for School, Council, Business Portals and HQ Admin RBAC + Maker-Checker dual control."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from tests.conftest import auth_headers


def test_school_council_business_portals(client):
    # School Portal
    s_headers = auth_headers(client, "bursar@stgeorges.shawn.local", "ShawnSchool2026!")
    ov = client.get("/api/v1/portals/school/overview", headers=s_headers)
    assert ov.status_code == 200
    assert ov.json()["school"]["school_code"] == "STG01"

    new_stu = client.post(
        "/api/v1/portals/school/students",
        headers=s_headers,
        json={
            "student_number": "STU-2026-099",
            "first_name": "Tadiwa",
            "last_name": "Ncube",
            "grade_or_form": "Form 2C",
            "fee_balance": "280.00",
            "currency": "USD",
            "guardian_email": "tendai.moyo@shawn.local",
        },
    )
    assert new_stu.status_code == 201

    due = (datetime.now(timezone.utc) + timedelta(days=20)).isoformat()
    inv = client.post(
        "/api/v1/portals/school/invoices",
        headers=s_headers,
        json={
            "student_number": "STU-2026-099",
            "description": "Science Lab Levy",
            "amount": "45.00",
            "currency": "USD",
            "due_date": due,
        },
    )
    assert inv.status_code == 201

    # Duplicate invoice detection
    dup = client.post(
        "/api/v1/portals/school/invoices",
        headers=s_headers,
        json={
            "student_number": "STU-2026-099",
            "description": "Science Lab Levy",
            "amount": "45.00",
            "currency": "USD",
            "due_date": due,
        },
    )
    assert dup.status_code == 409

    rec = client.post("/api/v1/portals/school/reconcile", headers=s_headers)
    assert rec.status_code == 200
    assert rec.json()["status"] == "reconciled"

    csv_res = client.get("/api/v1/portals/school/report.csv", headers=s_headers)
    assert csv_res.status_code == 200
    assert "transaction_reference" in csv_res.text

    # Council Portal + CSV import
    c_headers = auth_headers(client, "billing@hararecouncil.shawn.local", "ShawnCouncil2026!")
    c_ov = client.get("/api/v1/portals/council/overview", headers=c_headers)
    assert c_ov.status_code == 200
    csv_body = b"account_number,rates_balance,water_balance\nHCC-992014,130.00,45.00\n"
    imp = client.post(
        "/api/v1/portals/council/import-csv",
        headers=c_headers,
        files={"file": ("rates.csv", csv_body, "text/csv")},
    )
    assert imp.status_code == 200
    assert imp.json()["records_updated"] == 1

    # Business Portal
    b_headers = auth_headers(client, "finance@techserve.shawn.local", "ShawnBusiness2026!")
    b_ov = client.get("/api/v1/portals/business/overview", headers=b_headers)
    assert b_ov.status_code == 200
    assert b_ov.json()["business"]["merchant_code"] == "TSV01"


def test_hq_admin_rbac_and_maker_checker_dual_control(client):
    citizen_headers = auth_headers(client, "tendai.moyo@shawn.local", "ShawnCitizen2026!")
    forbidden = client.get("/api/v1/admin/dashboard", headers=citizen_headers)
    assert forbidden.status_code == 403

    maker_headers = auth_headers(client, "hq.admin@shawn.local", "ShawnHQAdmin2026!")
    checker_headers = auth_headers(client, "hq.checker@shawn.local", "ShawnHQChecker2026!")

    dash = client.get("/api/v1/admin/dashboard", headers=maker_headers)
    assert dash.status_code == 200
    assert dash.json()["metrics"]["total_institutions"] >= 4

    onboard = client.post(
        "/api/v1/admin/institutions/onboard",
        headers=maker_headers,
        json={
            "code": "BCC-SANDBOX",
            "name": "Bulawayo City Council (Sandbox)",
            "institution_type": "municipality",
            "contact_email": "rates@bulawayo.shawn.local",
            "contact_phone": "+26329275011",
            "city": "Bulawayo",
        },
    )
    assert onboard.status_code == 201
    mc_id = onboard.json()["maker_checker_request_id"]

    # Same maker CANNOT approve own onboarding request
    self_approve = client.post(
        f"/api/v1/admin/maker-checker/requests/{mc_id}/decide",
        headers=maker_headers,
        json={"approve": True, "notes": "Attempting self approval"},
    )
    assert self_approve.status_code == 403

    # Distinct checker approves successfully
    checker_approve = client.post(
        f"/api/v1/admin/maker-checker/requests/{mc_id}/decide",
        headers=checker_headers,
        json={"approve": True, "notes": "KYC & settlement verified"},
    )
    assert checker_approve.status_code == 200
    assert checker_approve.json()["status"] == "approved"

    audits = client.get("/api/v1/admin/audit-logs", headers=checker_headers)
    assert audits.status_code == 200
    assert len(audits.json()["logs"]) >= 1
