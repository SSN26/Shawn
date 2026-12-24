"""Idempotent sandbox database seeder for Shawn development & UAT environments."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_secret
from app.models.ai_voice import AIEntity, AIIntent, AIModel, AIModelVersion, AITrainingDataset, Reminder
from app.models.billing import Invoice, OutstandingBill, PlatformFee
from app.models.common import InstitutionType, OnboardingStatus, UserRole
from app.models.institutions import (
    Biller,
    BusinessAccount,
    GuardianStudent,
    Institution,
    InstitutionUser,
    Municipality,
    Property,
    School,
    Student,
    UtilityAccount,
)
from app.models.payments import PaymentProvider
from app.models.users import Guardian, User, UserProfile


def _ensure_directory_catalog(db: Session, citizen: User) -> None:
    """Idempotently seed extended Schools, Councils, WiFi (TelOne, Liquid Home, ZOL), and Insurance (CIMAS, Moonlight, Nyaradzo, Doves)."""
    now = datetime.now(timezone.utc)

    extra_schools = [
        ("NUST-SANDBOX", "NUST01", "NUST (National University of Science & Technology)", "Bulawayo", Decimal("620.0000")),
        ("UZ-SANDBOX", "UZ01", "UZ (University of Zimbabwe)", "Harare", Decimal("580.0000")),
        ("BUSE-SANDBOX", "BUSE01", "Bindura University (BUSE)", "Bindura", Decimal("510.0000")),
        ("MSU-SANDBOX", "MSU01", "MSU (Midlands State University)", "Gweru", Decimal("550.0000")),
        ("ARUNDEL-SANDBOX", "ARND01", "Arundel School (Sandbox)", "Harare", Decimal("520.0000")),
        ("PRINCE-EDWARD-SANDBOX", "PE01", "Prince Edward School (Sandbox)", "Harare", Decimal("380.0000")),
        ("DOMINICAN-SANDBOX", "DCH01", "Dominican Convent High School (Sandbox)", "Harare", Decimal("410.0000")),
        ("FALCON-SANDBOX", "FLC01", "Falcon College (Sandbox)", "Esigodini", Decimal("650.0000")),
        ("CHISIPITE-SANDBOX", "CSS01", "Chisipite Senior School (Sandbox)", "Harare", Decimal("490.0000")),
        ("HELLENIC-SANDBOX", "HEL01", "Hellenic Academy (Sandbox)", "Harare", Decimal("540.0000")),
        ("GATEWAY-SANDBOX", "GTH01", "Gateway High School (Sandbox)", "Harare", Decimal("360.0000")),
    ]
    for inst_code, school_code, name, city, tuition in extra_schools:
        inst = db.execute(select(Institution).where(Institution.code == inst_code)).scalar_one_or_none()
        if not inst:
            inst = Institution(
                code=inst_code,
                name=name,
                institution_type=InstitutionType.SCHOOL.value,
                onboarding_status=OnboardingStatus.ACTIVE.value,
                contact_email=f"bursar@{school_code.lower()}.shawn.local",
                contact_phone="+263242700200",
                city=city,
                is_sandbox=True,
            )
            db.add(inst)
            db.flush()
            sch = School(
                institution_id=inst.id,
                school_code=school_code,
                name=name,
                school_level="tertiary" if school_code in ("NUST01", "UZ01", "BUSE01", "MSU01") else "secondary",
                tuition_fee_default=tuition,
                levy_fee_default=Decimal("75.0000"),
            )
            db.add(sch)
            db.flush()
            db.add(
                Biller(
                    institution_id=inst.id,
                    biller_code=f"BLR-{school_code}-FEES",
                    display_name=name.replace(" (Sandbox)", ""),
                    category="school_fees",
                )
            )
            # Sample validated student record per institution
            stu_num = f"{school_code.replace('01', '')}-2026-001"
            db.add(
                Student(
                    school_id=sch.id,
                    student_number=stu_num,
                    first_name="Tendai",
                    last_name="Moyo",
                    grade_or_form="Year 2" if sch.school_level == "tertiary" else "Form 4",
                    fee_balance=tuition,
                    currency="USD",
                )
            )

    extra_councils = [
        ("BCC-SANDBOX", "BCC", "Bulawayo City Council (Sandbox)", "Bulawayo", "Bulawayo"),
        ("MCC-SANDBOX", "MCC", "Mutare City Council (Sandbox)", "Mutare", "Manicaland"),
        ("BND-SANDBOX", "BND", "Bindura Municipality (Sandbox)", "Bindura", "Mashonaland Central"),
        ("GCC-SANDBOX", "GCC", "Gweru City Council (Sandbox)", "Gweru", "Midlands"),
        ("CHIT-SANDBOX", "CHIT", "Chitungwiza Municipality (Sandbox)", "Chitungwiza", "Harare Metropolitan"),
        ("VFCC-SANDBOX", "VFCC", "Victoria Falls City Council (Sandbox)", "Victoria Falls", "Matabeleland North"),
        ("MVCC-SANDBOX", "MVCC", "Masvingo City Council (Sandbox)", "Masvingo", "Masvingo"),
    ]
    for inst_code, c_code, name, city, province in extra_councils:
        inst = db.execute(select(Institution).where(Institution.code == inst_code)).scalar_one_or_none()
        if not inst:
            inst = Institution(
                code=inst_code,
                name=name,
                institution_type=InstitutionType.MUNICIPALITY.value,
                onboarding_status=OnboardingStatus.ACTIVE.value,
                contact_email=f"billing@{c_code.lower()}.shawn.local",
                contact_phone="+263242750000",
                city=city,
                is_sandbox=True,
            )
            db.add(inst)
            db.flush()
            muni = Municipality(institution_id=inst.id, council_code=c_code, name=name, province=province)
            db.add(muni)
            db.flush()
            db.add(
                Biller(
                    institution_id=inst.id,
                    biller_code=f"BLR-{c_code}-RATES",
                    display_name=name.replace(" (Sandbox)", ""),
                    category="council_rates",
                )
            )
            db.add(
                Property(
                    municipality_id=muni.id,
                    account_number=f"{c_code}-100100",
                    stand_number="1001",
                    address=f"10 Main Street, {city}",
                    rates_balance=Decimal("95.0000"),
                    water_balance=Decimal("28.0000"),
                    currency="USD",
                )
            )

    wifi_providers = [
        ("TELONE-SANDBOX", "BLR-TELONE", "TelOne Fibre & WiFi", "TEL-263-88412", Decimal("35.0000")),
        ("LIQUID-SANDBOX", "BLR-LIQUID", "Liquid Home WiFi", "LIQ-550192", Decimal("49.0000")),
        ("ZOL-SANDBOX", "BLR-ZOL", "ZOL Zimbabwe Fibre", "ZOL-771204", Decimal("45.0000")),
    ]
    for inst_code, b_code, name, acct_ref, due in wifi_providers:
        inst = db.execute(select(Institution).where(Institution.code == inst_code)).scalar_one_or_none()
        if not inst:
            inst = Institution(
                code=inst_code,
                name=f"{name} (Sandbox)",
                institution_type=InstitutionType.UTILITY.value,
                onboarding_status=OnboardingStatus.ACTIVE.value,
                contact_email=f"billing@{b_code.lower()}.shawn.local",
                contact_phone="+263242790000",
                city="Harare",
                is_sandbox=True,
            )
            db.add(inst)
            db.flush()
            biller = Biller(
                institution_id=inst.id,
                biller_code=b_code,
                display_name=name,
                category="wifi_internet",
            )
            db.add(biller)
            db.flush()
            db.add(
                OutstandingBill(
                    user_id=citizen.id,
                    institution_id=inst.id,
                    biller_id=biller.id,
                    category="wifi_internet",
                    account_reference=acct_ref,
                    account_label=f"{name} ({acct_ref})",
                    currency="USD",
                    amount_due=due,
                    due_date=now + timedelta(days=10),
                )
            )

    insurance_providers = [
        ("CIMAS-SANDBOX", "BLR-CIMAS", "CIMAS Medical Aid", "CIM-901244", Decimal("65.0000")),
        ("MOONLIGHT-SANDBOX", "BLR-MOONLIGHT", "Moonlight Funeral Assurance", "MNL-440912", Decimal("18.0000")),
        ("NYARADZO-SANDBOX", "BLR-NYARADZO", "Nyaradzo Life & Funeral", "NYR-773105", Decimal("25.0000")),
        ("DOVES-SANDBOX", "BLR-DOVES", "Doves Funeral Services", "DOV-318920", Decimal("20.0000")),
    ]
    for inst_code, b_code, name, policy_ref, due in insurance_providers:
        inst = db.execute(select(Institution).where(Institution.code == inst_code)).scalar_one_or_none()
        if not inst:
            inst = Institution(
                code=inst_code,
                name=f"{name} (Sandbox)",
                institution_type=InstitutionType.BUSINESS.value,
                onboarding_status=OnboardingStatus.ACTIVE.value,
                contact_email=f"policies@{b_code.lower()}.shawn.local",
                contact_phone="+263242780000",
                city="Harare",
                is_sandbox=True,
            )
            db.add(inst)
            db.flush()
            biller = Biller(
                institution_id=inst.id,
                biller_code=b_code,
                display_name=name,
                category="insurance",
            )
            db.add(biller)
            db.flush()
            db.add(
                OutstandingBill(
                    user_id=citizen.id,
                    institution_id=inst.id,
                    biller_id=biller.id,
                    category="insurance",
                    account_reference=policy_ref,
                    account_label=f"{name} Policy ({policy_ref})",
                    currency="USD",
                    amount_due=due,
                    due_date=now + timedelta(days=12),
                )
            )

    for intent_name in ("PAY_WIFI", "PAY_INSURANCE", "LIST_BILLERS", "VIEW_REMINDERS"):
        exists_int = db.execute(select(AIIntent).where(AIIntent.name == intent_name)).scalar_one_or_none()
        if not exists_int:
            db.add(
                AIIntent(
                    name=intent_name,
                    description=f"Canonical Shawn payment intent: {intent_name}",
                    requires_authorization=intent_name.startswith("PAY_"),
                )
            )

    db.commit()


def seed_sandbox_data(db: Session) -> dict:
    """Seed clearly-labelled sandbox institutions, providers, fee rules, and demo accounts."""
    existing_citizen = db.execute(select(User).where(User.email == "tendai.moyo@shawn.local")).scalar_one_or_none()
    if existing_citizen:
        # Backfill usernames on pre-existing seeded accounts if missing
        default_usernames = {
            "tendai.moyo@shawn.local": "tendai.moyo",
            "bursar@stgeorges.shawn.local": "bursar",
            "billing@hararecouncil.shawn.local": "billing",
            "finance@techserve.shawn.local": "finance",
            "hq.admin@shawn.local": "hq.admin",
            "hq.checker@shawn.local": "hq.checker",
        }
        updated_user = False
        for u_email, u_handle in default_usernames.items():
            u_row = db.execute(select(User).where(User.email == u_email)).scalar_one_or_none()
            if u_row and not u_row.username:
                u_row.username = u_handle
                updated_user = True
        if updated_user:
            db.commit()
        _ensure_directory_catalog(db, existing_citizen)
        return {"seeded": False, "message": "Sandbox data synced with biller catalog."}

    now = datetime.now(timezone.utc)

    # 1. Users (Citizen, School Admin, Council Admin, Business Admin, HQ Maker, HQ Checker)
    citizen = User(
        email="tendai.moyo@shawn.local",
        username="tendai.moyo",
        phone_number="+263771234567",
        password_hash=hash_secret("ShawnCitizen2026!"),
        pin_hash=hash_secret("1234"),
        role=UserRole.CITIZEN.value,
        is_verified=True,
        kyc_status="full_kyc_sandbox",
        preferred_language="en",
    )
    school_admin = User(
        email="bursar@stgeorges.shawn.local",
        username="bursar",
        phone_number="+263772000001",
        password_hash=hash_secret("ShawnSchool2026!"),
        pin_hash=hash_secret("1111"),
        role=UserRole.SCHOOL_ADMIN.value,
        is_verified=True,
    )
    council_admin = User(
        email="billing@hararecouncil.shawn.local",
        username="billing",
        phone_number="+263772000002",
        password_hash=hash_secret("ShawnCouncil2026!"),
        pin_hash=hash_secret("2222"),
        role=UserRole.COUNCIL_ADMIN.value,
        is_verified=True,
    )
    biz_admin = User(
        email="finance@techserve.shawn.local",
        username="finance",
        phone_number="+263772000003",
        password_hash=hash_secret("ShawnBusiness2026!"),
        pin_hash=hash_secret("3333"),
        role=UserRole.BUSINESS_ADMIN.value,
        is_verified=True,
    )
    hq_maker = User(
        email="hq.admin@shawn.local",
        username="hq.admin",
        phone_number="+263772000010",
        password_hash=hash_secret("ShawnHQAdmin2026!"),
        pin_hash=hash_secret("9999"),
        role=UserRole.HQ_SUPERADMIN.value,
        is_verified=True,
    )
    hq_checker = User(
        email="hq.checker@shawn.local",
        username="hq.checker",
        phone_number="+263772000011",
        password_hash=hash_secret("ShawnHQChecker2026!"),
        pin_hash=hash_secret("8888"),
        role=UserRole.HQ_CHECKER.value,
        is_verified=True,
    )

    db.add_all([citizen, school_admin, council_admin, biz_admin, hq_maker, hq_checker])
    db.flush()

    db.add_all(
        [
            UserProfile(user_id=citizen.id, first_name="Tendai", last_name="Moyo", city="Harare"),
            UserProfile(user_id=school_admin.id, first_name="Grace", last_name="Chikwanda", city="Harare"),
            UserProfile(user_id=council_admin.id, first_name="Farai", last_name="Ndlovu", city="Harare"),
            UserProfile(user_id=biz_admin.id, first_name="Tatenda", last_name="Sibanda", city="Harare"),
            UserProfile(user_id=hq_maker.id, first_name="Shawn", last_name="Operations", city="Harare"),
            UserProfile(user_id=hq_checker.id, first_name="Rumbidzai", last_name="Compliance", city="Harare"),
        ]
    )
    guardian = Guardian(user_id=citizen.id, full_name="Tendai Moyo", primary_phone=citizen.phone_number)
    db.add(guardian)
    db.flush()

    # 2. Sandbox Payment Providers
    db.add_all(
        [
            PaymentProvider(
                code="paynow_sandbox",
                name="Paynow Zimbabwe (Sandbox)",
                provider_type="gateway",
                supported_currencies="USD,ZiG",
                is_sandbox=True,
            ),
            PaymentProvider(
                code="ecocash_sandbox",
                name="EcoCash Mobile Money (Sandbox)",
                provider_type="mobile_money",
                supported_currencies="USD,ZiG",
                is_sandbox=True,
            ),
            PaymentProvider(
                code="zimswitch_sandbox",
                name="ZimSwitch / Bank Rail (Sandbox)",
                provider_type="bank_rail",
                supported_currencies="USD,ZiG,ZAR",
                is_sandbox=True,
            ),
        ]
    )

    # 3. Platform Fee Rules
    for inst_type in ("school", "municipality", "utility", "business"):
        for ccy in ("USD", "ZiG"):
            db.add(
                PlatformFee(
                    institution_type=inst_type,
                    currency=ccy,
                    percentage_rate=Decimal("1.5000"),
                    flat_fee=Decimal("0.0000"),
                    min_fee=Decimal("0.2500"),
                    max_fee=Decimal("25.0000"),
                    notes="Sandbox standard schedule",
                )
            )

    # 4. Sandbox School + Two Children
    inst_school = Institution(
        code="STG-SANDBOX",
        name="St. George's College (Sandbox)",
        institution_type=InstitutionType.SCHOOL.value,
        onboarding_status=OnboardingStatus.ACTIVE.value,
        contact_email="bursar@stgeorges.shawn.local",
        contact_phone="+263242700100",
        city="Harare",
        is_sandbox=True,
    )
    db.add(inst_school)
    db.flush()
    db.add(InstitutionUser(institution_id=inst_school.id, user_id=school_admin.id, institutional_role="admin"))
    school = School(
        institution_id=inst_school.id,
        school_code="STG01",
        name="St. George's College (Sandbox)",
        tuition_fee_default=Decimal("450.0000"),
        levy_fee_default=Decimal("80.0000"),
    )
    db.add(school)
    db.flush()
    biller_school = Biller(
        institution_id=inst_school.id,
        biller_code="BLR-STG-FEES",
        display_name="St. George's College Fees",
        category="school_fees",
    )
    db.add(biller_school)
    db.flush()

    stu1 = Student(
        school_id=school.id,
        student_number="STU-2026-001",
        first_name="Kudzai",
        last_name="Moyo",
        grade_or_form="Form 3A",
        fee_balance=Decimal("450.0000"),
        currency="USD",
    )
    stu2 = Student(
        school_id=school.id,
        student_number="STU-2026-002",
        first_name="Rutendo",
        last_name="Moyo",
        grade_or_form="Form 1B",
        fee_balance=Decimal("320.0000"),
        currency="USD",
    )
    db.add_all([stu1, stu2])
    db.flush()
    db.add_all(
        [
            GuardianStudent(guardian_id=guardian.id, student_id=stu1.id),
            GuardianStudent(guardian_id=guardian.id, student_id=stu2.id),
        ]
    )

    # 5. Sandbox Municipality (Harare City Council)
    inst_council = Institution(
        code="HCC-SANDBOX",
        name="Harare City Council (Sandbox)",
        institution_type=InstitutionType.MUNICIPALITY.value,
        onboarding_status=OnboardingStatus.ACTIVE.value,
        contact_email="billing@hararecouncil.shawn.local",
        contact_phone="+263242752900",
        city="Harare",
        is_sandbox=True,
    )
    db.add(inst_council)
    db.flush()
    db.add(InstitutionUser(institution_id=inst_council.id, user_id=council_admin.id, institutional_role="admin"))
    muni = Municipality(
        institution_id=inst_council.id,
        council_code="HCC",
        name="Harare City Council (Sandbox)",
        province="Harare Metropolitan",
    )
    db.add(muni)
    db.flush()
    biller_rates = Biller(
        institution_id=inst_council.id,
        biller_code="BLR-HCC-RATES",
        display_name="Harare City Council Rates",
        category="council_rates",
    )
    biller_water_muni = Biller(
        institution_id=inst_council.id,
        biller_code="BLR-HCC-WATER",
        display_name="Harare City Council Water",
        category="water",
    )
    db.add_all([biller_rates, biller_water_muni])
    db.flush()

    prop = Property(
        municipality_id=muni.id,
        owner_user_id=citizen.id,
        account_number="HCC-992014",
        stand_number="4512",
        address="18 Samora Machel Ave, Harare",
        rates_balance=Decimal("125.0000"),
        water_balance=Decimal("42.5000"),
        currency="USD",
    )
    db.add(prop)

    # 6. Sandbox Utilities (ZETDC Electricity + Harare Water)
    inst_zesa = Institution(
        code="ZETDC-SANDBOX",
        name="ZETDC (ZESA Sandbox)",
        institution_type=InstitutionType.UTILITY.value,
        onboarding_status=OnboardingStatus.ACTIVE.value,
        contact_email="sandbox@zetdc.shawn.local",
        contact_phone="+263242774500",
        city="Harare",
        is_sandbox=True,
    )
    db.add(inst_zesa)
    db.flush()
    biller_zesa = Biller(
        institution_id=inst_zesa.id,
        biller_code="BLR-ZETDC-PREPAID",
        display_name="ZETDC Prepaid Electricity",
        category="electricity",
    )
    db.add(biller_zesa)
    db.flush()
    db.add(
        UtilityAccount(
            institution_id=inst_zesa.id,
            user_id=citizen.id,
            utility_type="electricity",
            meter_number="14253647586",
            account_holder_name="Tendai Moyo",
            is_prepaid=True,
            outstanding_balance=Decimal("0.0000"),
            currency="USD",
        )
    )

    # 7. Sandbox Business Supplier
    inst_biz = Institution(
        code="TECHSERVE-SANDBOX",
        name="TechServe Solutions (Sandbox)",
        institution_type=InstitutionType.BUSINESS.value,
        onboarding_status=OnboardingStatus.ACTIVE.value,
        contact_email="finance@techserve.shawn.local",
        contact_phone="+263772000003",
        city="Harare",
        is_sandbox=True,
    )
    db.add(inst_biz)
    db.flush()
    db.add(InstitutionUser(institution_id=inst_biz.id, user_id=biz_admin.id, institutional_role="admin"))
    db.add(BusinessAccount(institution_id=inst_biz.id, merchant_code="TSV01", business_name="TechServe Solutions (Sandbox)"))
    biller_biz = Biller(
        institution_id=inst_biz.id,
        biller_code="BLR-TECHSERVE",
        display_name="TechServe Solutions Invoices",
        category="business_invoice",
    )
    db.add(biller_biz)
    db.flush()
    inv_biz = Invoice(
        institution_id=inst_biz.id,
        biller_id=biller_biz.id,
        payer_user_id=citizen.id,
        invoice_number="INV-2026-881",
        account_reference="TSV-CUST-09",
        category="business_invoice",
        description="Annual Fiber & ICT Support",
        currency="USD",
        total_amount=Decimal("180.0000"),
        due_date=now + timedelta(days=10),
    )
    db.add(inv_biz)
    db.flush()

    # 8. Outstanding Bills & Initial Reminder
    db.add_all(
        [
            OutstandingBill(
                user_id=citizen.id,
                institution_id=inst_school.id,
                biller_id=biller_school.id,
                category="school_fees",
                account_reference=stu1.student_number,
                account_label="Kudzai Moyo (Form 3A) - St. George's College",
                currency="USD",
                amount_due=Decimal("450.0000"),
                due_date=now + timedelta(days=14),
            ),
            OutstandingBill(
                user_id=citizen.id,
                institution_id=inst_school.id,
                biller_id=biller_school.id,
                category="school_fees",
                account_reference=stu2.student_number,
                account_label="Rutendo Moyo (Form 1B) - St. George's College",
                currency="USD",
                amount_due=Decimal("320.0000"),
                due_date=now + timedelta(days=14),
            ),
            OutstandingBill(
                user_id=citizen.id,
                institution_id=inst_council.id,
                biller_id=biller_rates.id,
                category="council_rates",
                account_reference=prop.account_number,
                account_label="Harare City Council Rates - 18 Samora Machel Ave",
                currency="USD",
                amount_due=Decimal("125.0000"),
                due_date=now + timedelta(days=7),
            ),
            OutstandingBill(
                user_id=citizen.id,
                institution_id=inst_council.id,
                biller_id=biller_water_muni.id,
                category="water",
                account_reference=prop.account_number,
                account_label="Harare City Council Water - 18 Samora Machel Ave",
                currency="USD",
                amount_due=Decimal("42.5000"),
                due_date=now + timedelta(days=5),
            ),
            OutstandingBill(
                user_id=citizen.id,
                institution_id=inst_biz.id,
                biller_id=biller_biz.id,
                invoice_id=inv_biz.id,
                category="business_invoice",
                account_reference=inv_biz.invoice_number,
                account_label="TechServe Solutions - Annual Fiber & ICT Support",
                currency="USD",
                amount_due=Decimal("180.0000"),
                due_date=now + timedelta(days=10),
            ),
        ]
    )
    db.add(
        Reminder(
            user_id=citizen.id,
            biller_id=biller_rates.id,
            title="Monthly Harare Council Rates",
            category="council_rates",
            expected_amount=Decimal("125.0000"),
            currency="USD",
            remind_at=now + timedelta(days=30),
            recurrence_rule="monthly",
        )
    )

    # 9. Seed AI Intent & Model Metadata
    for intent_name in (
        "CHECK_BALANCE",
        "PAY_SCHOOL_FEES",
        "PAY_COUNCIL_RATES",
        "PAY_ELECTRICITY",
        "PAY_WATER",
        "PAY_BUSINESS_INVOICE",
        "VIEW_TRANSACTIONS",
        "GET_RECEIPT",
        "SCHEDULE_REMINDER",
        "VIEW_OUTSTANDING_BILLS",
        "CANCEL_PAYMENT_REQUEST",
        "PAY_PARTIAL_AMOUNT",
        "PAY_FULL_AMOUNT",
        "CHECK_PAYMENT_STATUS",
    ):
        db.add(
            AIIntent(
                name=intent_name,
                description=f"Canonical Shawn payment intent: {intent_name}",
                requires_authorization=intent_name.startswith("PAY_"),
            )
        )
    for entity_name in (
        "institution_name",
        "student_name",
        "student_number",
        "municipality",
        "property_account_number",
        "meter_number",
        "amount",
        "currency",
        "payment_category",
        "payment_date",
        "payment_method",
    ):
        db.add(AIEntity(name=entity_name, entity_type="slot", description=f"Extracted payment entity: {entity_name}"))

    ai_model = AIModel(
        name="shawn_multilingual_intent_ensemble",
        task_type="intent_classification",
        framework="scikit-learn",
        license_name="BSD-3-Clause",
        commercial_use_verified=True,
        description="Proprietary multilingual EN/SN/ND TF-IDF + Calibrated LinearSVC/LogReg ensemble.",
    )
    db.add(ai_model)
    db.flush()
    db.add(
        AIModelVersion(
            model_id=ai_model.id,
            version_tag="shawn-nlu-v1.0.0",
            dataset_version="v1.0.0-synthetic",
            artifact_path="ml/models/registry/shawn-nlu-v1.0.0/intent_ensemble.joblib",
            confidence_threshold=0.62,
            is_production=True,
        )
    )
    db.add(
        AITrainingDataset(
            dataset_name="shawn_multilingual_payment_intents",
            version_tag="v1.0.0-synthetic",
            source_type="synthetic",
            languages="en,sn,nd",
            sample_count=322,
            file_path="ml/datasets/synthetic/shawn_intents_v1.0.0-synthetic.jsonl",
            checksum_sha256="seeded-pending-generation",
            is_anonymized=True,
        )
    )

    db.commit()
    _ensure_directory_catalog(db, citizen)
    return {"seeded": True, "citizen_email": citizen.email}
