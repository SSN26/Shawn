"""Account, student number, council account, and ZESA meter validation service (EN / SN / ND)."""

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


def _vmsg(
    lang: str,
    en: str,
    sn: str,
    nd: str,
    sw: str | None = None,
    fr: str | None = None,
    pt: str | None = None,
    de: str | None = None,
) -> str:
    if lang == "sn":
        return sn
    if lang == "nd":
        return nd
    if lang == "sw" and sw:
        return sw
    if lang == "fr" and fr:
        return fr
    if lang == "pt" and pt:
        return pt
    if lang == "de" and de:
        return de
    return en


def validate_biller_account(
    db: Session,
    *,
    institution_id: str,
    category: str,
    account_reference: str,
    language: str = "en",
) -> dict[str, Any]:
    """Validate an account/student/meter reference against institutional records and format rules."""
    cleaned = account_reference.strip().upper()
    inst = db.get(Institution, institution_id)
    if not inst:
        return {
            "valid": False,
            "message": _vmsg(
                language,
                "Selected institution was not found.",
                "Sangano rakasarudzwa harina kuwanikwa.",
                "Inhlangano ekhethiweyo ayitholakalanga.",
            ),
        }

    biller = db.execute(
        select(Biller).where(Biller.institution_id == inst.id, Biller.category == category)
    ).scalars().first() or db.execute(select(Biller).where(Biller.institution_id == inst.id)).scalars().first()
    if not biller:
        return {
            "valid": False,
            "message": _vmsg(
                language,
                "No active biller found for this institution.",
                "Hapana sangano rinoshanda rakawanikwa.",
                "Akukho okusebenzayo okutholakeleyo kule nhlangano.",
            ),
        }

    # 1. School / University Student Number Validation
    if category == "school_fees":
        school = db.execute(select(School).where(School.institution_id == inst.id)).scalar_one_or_none()
        if school:
            student = db.execute(
                select(Student).where(Student.school_id == school.id, Student.student_number == cleaned)
            ).scalar_one_or_none()
            if student:
                bal = to_money(student.fee_balance)
                return {
                    "valid": True,
                    "verified_source": "institutional_ledger",
                    "institution_id": inst.id,
                    "institution_name": inst.name,
                    "biller_id": biller.id,
                    "category": category,
                    "account_reference": student.student_number,
                    "account_holder": f"{student.first_name} {student.last_name} ({student.grade_or_form})",
                    "balance": str(bal),
                    "currency": student.currency,
                    "message": _vmsg(
                        language,
                        f"Validated {student.first_name} {student.last_name} ({student.student_number}, {student.grade_or_form}) at {school.name}. Balance: {bal} {student.currency}.",
                        f"Mwana {student.first_name} {student.last_name} ({student.student_number}, {student.grade_or_form}) wepa{school.name} asimbiswa. Chikwereti: {bal} {student.currency}.",
                        f"Umfundi u-{student.first_name} {student.last_name} ({student.student_number}, {student.grade_or_form}) e-{school.name} uqinisekisiwe. Isikwelede: {bal} {student.currency}.",
                        f"Mwanafunzi {student.first_name} {student.last_name} ({student.student_number}, {student.grade_or_form}) wa {school.name} amethibitishwa. Salio: {bal} {student.currency}.",
                        f"Élève {student.first_name} {student.last_name} ({student.student_number}, {student.grade_or_form}) à {school.name} validé. Solde : {bal} {student.currency}.",
                        f"Aluno {student.first_name} {student.last_name} ({student.student_number}, {student.grade_or_form}) na {school.name} validado. Saldo: {bal} {student.currency}.",
                        f"Schüler {student.first_name} {student.last_name} ({student.student_number}, {student.grade_or_form}) an {school.name} bestätigt. Saldo: {bal} {student.currency}.",
                    ),
                }
        if not re.fullmatch(r"[A-Z0-9-]{5,24}", cleaned) or not any(ch.isdigit() for ch in cleaned):
            return {
                "valid": False,
                "message": _vmsg(
                    language,
                    "Invalid student number. Enter 5-24 alphanumeric characters containing digits (e.g. N0231234A or STU-2026-001).",
                    "Nhamba yemwana haina kukwana. Isai nhamba yakaita sa N0231234A kana STU-2026-001.",
                    "Inombolo yomfundi ayilunganga. Faka ezingu-5-24 ezilamanani (isibonelo N0231234A noma STU-2026-001).",
                ),
            }
        inst_clean = inst.name.replace(" (Sandbox)", "")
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
            "message": _vmsg(
                language,
                f"Validated student number {cleaned} for {inst_clean}. Enter the fee amount to pay.",
                f"Nhamba yemwana {cleaned} yepa{inst_clean} yasimbiswa. Isai mari yamunoda kubhadhara.",
                f"Inombolo yomfundi {cleaned} ye-{inst_clean} iqinisekisiwe. Faka imali ofuna ukuyibhadala.",
                f"Nambari ya mwanafunzi {cleaned} ya {inst_clean} imethibitishwa. Weka kiasi cha ada kulipa.",
                f"Numéro d'étudiant {cleaned} pour {inst_clean} validé. Saisissez le montant des frais à payer.",
                f"Número de estudante {cleaned} para {inst_clean} validado. Introduza o valor a pagar.",
                f"Schülernummer {cleaned} für {inst_clean} bestätigt. Geben Sie den zu zahlenden Betrag ein.",
            ),
        }

    # 2. Council Account Validation
    if category == "council_rates":
        muni = db.execute(select(Municipality).where(Municipality.institution_id == inst.id)).scalar_one_or_none()
        if muni:
            prop = db.execute(
                select(Property).where(Property.municipality_id == muni.id, Property.account_number == cleaned)
            ).scalar_one_or_none()
            if prop:
                bal = to_money(prop.rates_balance)
                return {
                    "valid": True,
                    "verified_source": "institutional_ledger",
                    "institution_id": inst.id,
                    "institution_name": inst.name,
                    "biller_id": biller.id,
                    "category": category,
                    "account_reference": prop.account_number,
                    "account_holder": f"Stand {prop.stand_number} — {prop.address}",
                    "balance": str(bal),
                    "currency": prop.currency,
                    "message": _vmsg(
                        language,
                        f"Validated council account {prop.account_number} ({prop.address}). Rates balance: {bal} {prop.currency}.",
                        f"Akaunti yekanzuru {prop.account_number} ({prop.address}) yasimbiswa. Chikwereti cherates: {bal} {prop.currency}.",
                        f"I-akhawunti yekhansili {prop.account_number} ({prop.address}) iqinisekisiwe. Isikwelede serayithi: {bal} {prop.currency}.",
                        f"Akaunti ya baraza {prop.account_number} ({prop.address}) imethibitishwa. Salio la kodi: {bal} {prop.currency}.",
                        f"Compte municipal {prop.account_number} ({prop.address}) validé. Solde des taxes : {bal} {prop.currency}.",
                        f"Conta municipal {prop.account_number} ({prop.address}) validada. Saldo de taxas: {bal} {prop.currency}.",
                        f"Gemeindekonto {prop.account_number} ({prop.address}) bestätigt. Gebührensaldo: {bal} {prop.currency}.",
                    ),
                }
        if not re.fullmatch(r"[A-Z0-9-]{4,24}", cleaned) or not any(ch.isdigit() for ch in cleaned):
            return {
                "valid": False,
                "message": _vmsg(
                    language,
                    "Invalid council account number. Enter 4-24 characters with digits (e.g. HCC-992014 or 440512).",
                    "Nhamba yeakaunti yekanzuru haina kunaka. Isai yakaita sa HCC-992014 kana 440512.",
                    "Inombolo ye-akhawunti yekhansili ayilunganga. Faka njengokuthi HCC-992014 noma 440512.",
                ),
            }
        inst_clean = inst.name.replace(" (Sandbox)", "")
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
            "message": _vmsg(
                language,
                f"Validated council account {cleaned} for {inst_clean}. Enter the amount to pay.",
                f"Akaunti yekanzuru {cleaned} yepa{inst_clean} yasimbiswa. Isai mari yamunoda kubhadhara.",
                f"I-akhawunti yekhansili {cleaned} ye-{inst_clean} iqinisekisiwe. Faka imali ofuna ukuyibhadala.",
                f"Akaunti ya baraza {cleaned} ya {inst_clean} imethibitishwa. Weka kiasi cha kulipa.",
                f"Compte municipal {cleaned} pour {inst_clean} validé. Saisissez le montant à payer.",
                f"Conta municipal {cleaned} para {inst_clean} validada. Introduza o valor a pagar.",
                f"Gemeindekonto {cleaned} für {inst_clean} bestätigt. Geben Sie den Betrag ein.",
            ),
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
                "message": _vmsg(
                    language,
                    f"Validated ZESA meter {acct.meter_number} ({acct.account_holder_name}). Enter amount to buy token.",
                    f"Mita yeZESA {acct.meter_number} ({acct.account_holder_name}) yasimbiswa. Isai mari yamunoda kutenga token.",
                    f"Imitha ye-ZESA {acct.meter_number} ({acct.account_holder_name}) iqinisekisiwe. Faka imali ofuna ukuthenga ngayo itokheni.",
                    f"Mita ya ZESA {acct.meter_number} ({acct.account_holder_name}) imethibitishwa. Weka kiasi cha kununua tokeni.",
                    f"Compteur ZESA {acct.meter_number} ({acct.account_holder_name}) validé. Saisissez le montant pour acheter le jeton.",
                    f"Contador ZESA {acct.meter_number} ({acct.account_holder_name}) validado. Introduza o valor para comprar o token.",
                    f"ZESA-Zähler {acct.meter_number} ({acct.account_holder_name}) bestätigt. Geben Sie den Betrag für das Token ein.",
                ),
            }
        if not (re.fullmatch(r"\d{11}", cleaned) or re.fullmatch(r"MTR-[A-Z0-9-]{4,16}", cleaned)):
            return {
                "valid": False,
                "message": _vmsg(
                    language,
                    "Invalid ZESA meter/account number. Enter an 11-digit ZESA meter (e.g. 14253647586) or MTR-XXXXXX.",
                    "Nhamba yemita yeZESA haina kunaka. Isai nhamba ine manhamba 11 (sa 14253647586) kana MTR-XXXXXX.",
                    "Inombolo yemitha ye-ZESA ayilunganga. Faka amanani angu-11 (isibonelo 14253647586) noma MTR-XXXXXX.",
                ),
            }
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
            "message": _vmsg(
                language,
                f"Validated ZESA meter {cleaned} ({new_acct.account_holder_name}). Enter amount to buy prepaid token.",
                f"Mita yeZESA {cleaned} ({new_acct.account_holder_name}) yasimbiswa. Isai mari yamunoda kutenga token.",
                f"Imitha ye-ZESA {cleaned} ({new_acct.account_holder_name}) iqinisekisiwe. Faka imali yokuthenga itokheni.",
                f"Mita ya ZESA {cleaned} ({new_acct.account_holder_name}) imethibitishwa. Weka kiasi cha kununua tokeni.",
                f"Compteur ZESA {cleaned} ({new_acct.account_holder_name}) validé. Saisissez le montant pour acheter un jeton.",
                f"Contador ZESA {cleaned} ({new_acct.account_holder_name}) validado. Introduza o valor para comprar o token.",
                f"ZESA-Zähler {cleaned} ({new_acct.account_holder_name}) bestätigt. Geben Sie den Betrag für ein Prepaid-Token ein.",
            ),
        }

    if len(cleaned) < 4:
        return {
            "valid": False,
            "message": _vmsg(
                language,
                "Please enter a valid account or policy reference (at least 4 characters).",
                "Ndapota isai nhamba yeakaunti kana yepolicy yakakwana.",
                "Sicela ufake inombolo ye-akhawunti noma ye-policy efaneleyo.",
            ),
        }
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
