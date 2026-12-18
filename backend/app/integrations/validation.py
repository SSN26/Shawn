"""Account, student number, council account, and ZESA meter validation service."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import to_money
from app.models.institutions import (
    Biller,
    Institution,
    Municipality,
    Property,
    School,
    Student,
    UtilityAccount,
)


def validate_biller_account(
    db: Session,
    *,
    institution_id: str,
    category: str,
    account_reference: str,
) -> dict[str, Any]:
    """Validate an account/student/meter reference against institutional records and format rules."""
    cleaned = account_reference.strip().upper()
    inst = db.get(Institution, institution_id)
    if not inst:
        return {"valid": False, "message": "Selected institution was not found."}

    biller = db.execute(
        select(Biller).where(Biller.institution_id == inst.id, Biller.category == category)
    ).scalars().first() or db.execute(select(Biller).where(Biller.institution_id == inst.id)).scalars().first()
    if not biller:
        return {"valid": False, "message": "No active biller found for this institution."}

    # 1. School / University Student Number Validation
    if category == "school_fees":
        school = db.execute(select(School).where(School.institution_id == inst.id)).scalar_one_or_none()
        if school:
            student = db.execute(
                select(Student).where(Student.school_id == school.id, Student.student_number == cleaned)
            ).scalar_one_or_none()
            if student:
                return {
                    "valid": True,
                    "verified_source": "institutional_ledger",
                    "institution_id": inst.id,
                    "institution_name": inst.name,
                    "biller_id": biller.id,
                    "category": category,
                    "account_reference": student.student_number,
                    "account_holder": f"{student.first_name} {student.last_name} ({student.grade_or_form})",
                    "balance": str(to_money(student.fee_balance)),
                    "currency": student.currency,
                    "message": f"Validated {student.first_name} {student.last_name} ({student.student_number}, {student.grade_or_form}) at {school.name}. Balance: {to_money(student.fee_balance)} {student.currency}.",
                }
        # Format validation for student numbers (e.g., N0231234A, R221234B, STU-2026-001, AR-1002)
        if not re.fullmatch(r"[A-Z0-9-]{5,24}", cleaned) or not any(ch.isdigit() for ch in cleaned):
            return {
                "valid": False,
                "message": "Invalid student number. Enter 5-24 alphanumeric characters containing digits (e.g. N0231234A or STU-2026-001).",
            }
        return {
            "valid": True,
            "verified_source": "sandbox_directory_format",
            "institution_id": inst.id,
            "institution_name": inst.name,
            "biller_id": biller.id,
            "category": category,
            "account_reference": cleaned,
            "account_holder": f"Student {cleaned}",
            "balance": "0.00",
            "currency": "USD",
            "message": f"Validated student number {cleaned} for {inst.name.replace(' (Sandbox)', '')}. Enter the fee amount to pay.",
        }

    # 2. Council Account Validation
    if category == "council_rates":
        muni = db.execute(select(Municipality).where(Municipality.institution_id == inst.id)).scalar_one_or_none()
        if muni:
            prop = db.execute(
                select(Property).where(Property.municipality_id == muni.id, Property.account_number == cleaned)
            ).scalar_one_or_none()
            if prop:
                return {
                    "valid": True,
                    "verified_source": "institutional_ledger",
                    "institution_id": inst.id,
                    "institution_name": inst.name,
                    "biller_id": biller.id,
                    "category": category,
                    "account_reference": prop.account_number,
                    "account_holder": f"Stand {prop.stand_number} — {prop.address}",
                    "balance": str(to_money(prop.rates_balance)),
                    "currency": prop.currency,
                    "message": f"Validated council account {prop.account_number} ({prop.address}). Rates balance: {to_money(prop.rates_balance)} {prop.currency}.",
                }
        if not re.fullmatch(r"[A-Z0-9-]{4,24}", cleaned) or not any(ch.isdigit() for ch in cleaned):
            return {
                "valid": False,
                "message": "Invalid council account number. Enter 4-24 characters with digits (e.g. HCC-992014 or 440512).",
            }
        return {
            "valid": True,
            "verified_source": "sandbox_directory_format",
            "institution_id": inst.id,
            "institution_name": inst.name,
            "biller_id": biller.id,
            "category": category,
            "account_reference": cleaned,
            "account_holder": f"Ratepayer Account {cleaned}",
            "balance": "0.00",
            "currency": "USD",
            "message": f"Validated council account {cleaned} for {inst.name.replace(' (Sandbox)', '')}. Enter the amount to pay.",
        }

    # 3. ZESA / Electricity Meter Validation
    if category == "electricity":
        acct = db.execute(
            select(UtilityAccount).where(
                UtilityAccount.utility_type == "electricity",
                UtilityAccount.meter_number == cleaned,
            )
        ).scalar_one_or_none()
        if acct:
            return {
                "valid": True,
                "verified_source": "utility_meter_registry",
                "institution_id": inst.id,
                "institution_name": inst.name,
                "biller_id": biller.id,
                "category": category,
                "account_reference": acct.meter_number,
                "account_holder": f"{acct.account_holder_name} ({acct.tariff_class}, prepaid)",
                "balance": str(to_money(acct.outstanding_balance)),
                "currency": acct.currency,
                "message": f"Validated ZESA meter {acct.meter_number} ({acct.account_holder_name}). Enter amount to buy token.",
            }
        if not (re.fullmatch(r"\d{11}", cleaned) or re.fullmatch(r"MTR-[A-Z0-9-]{4,16}", cleaned)):
            return {
                "valid": False,
                "message": "Invalid ZESA meter/account number. Enter an 11-digit ZESA meter (e.g. 14253647586) or MTR-XXXXXX.",
            }
        # Auto-register sandbox meter on first validation so token generation works seamlessly
        new_acct = UtilityAccount(
            institution_id=inst.id,
            utility_type="electricity",
            meter_number=cleaned,
            account_holder_name=f"Prepaid Customer {cleaned[-4:]}",
            is_prepaid=True,
            outstanding_balance=Decimal("0.0000"),
            currency="USD",
        )
        db.add(new_acct)
        db.commit()
        return {
            "valid": True,
            "verified_source": "sandbox_meter_validated",
            "institution_id": inst.id,
            "institution_name": inst.name,
            "biller_id": biller.id,
            "category": category,
            "account_reference": cleaned,
            "account_holder": new_acct.account_holder_name,
            "balance": "0.00",
            "currency": "USD",
            "message": f"Validated ZESA meter {cleaned} ({new_acct.account_holder_name}). Enter amount to buy prepaid token.",
        }

    # 4. General WiFi / Insurance / Business account validation
    if len(cleaned) < 4:
        return {"valid": False, "message": "Please enter a valid account or policy reference (at least 4 characters)."}
    return {
        "valid": True,
        "verified_source": "sandbox_directory_format",
        "institution_id": inst.id,
        "institution_name": inst.name,
        "biller_id": biller.id,
        "category": category,
        "account_reference": cleaned,
        "account_holder": f"Account {cleaned}",
        "balance": "0.00",
        "currency": "USD",
        "message": f"Validated account {cleaned} for {inst.name.replace(' (Sandbox)', '')}.",
    }
