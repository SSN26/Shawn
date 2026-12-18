"""Institution Management Portals: School, Council/Municipality, and Business endpoints."""

from __future__ import annotations

import csv
import io
import json
import secrets
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.intelligence.financial_insights import compute_invoice_duplicate_hash, detect_duplicate_invoice
from app.api.deps import enforce_rate_limit, get_current_user
from app.core.database import get_db, to_money
from app.models.billing import BillStatus, Invoice, InvoiceItem, OutstandingBill
from app.models.common import TransactionStatus, UserRole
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
)
from app.models.payments import PaymentTransaction, Reconciliation
from app.models.security import AuditLog
from app.models.users import Guardian, User
from app.schemas.all import (
    BusinessInvoiceCreateRequest,
    PropertyCreateRequest,
    SchoolInvoiceCreateRequest,
    StudentCreateRequest,
)


router = APIRouter(prefix="/portals", tags=["Institution Portals"], dependencies=[Depends(enforce_rate_limit)])


def _get_user_institution(db: Session, user: User, expected_type: str) -> Institution:
    row = db.execute(
        select(Institution)
        .join(InstitutionUser, InstitutionUser.institution_id == Institution.id)
        .where(
            InstitutionUser.user_id == user.id,
            InstitutionUser.is_active.is_(True),
            Institution.institution_type == expected_type,
        )
    ).scalar_one_or_none()
    if row:
        return row
    if user.role in (UserRole.HQ_SUPERADMIN.value, UserRole.HQ_CHECKER.value, UserRole.HQ_ANALYST.value):
        fallback = db.execute(select(Institution).where(Institution.institution_type == expected_type)).scalars().first()
        if fallback:
            return fallback
    raise HTTPException(status_code=403, detail=f"No active {expected_type} institution membership found.")


def _reconcile_institution(db: Session, inst: Institution) -> dict:
    txs = db.execute(
        select(PaymentTransaction)
        .where(
            PaymentTransaction.institution_id == inst.id,
            PaymentTransaction.status == TransactionStatus.SUCCESSFUL.value,
        )
        .order_by(PaymentTransaction.created_at.desc())
    ).scalars().all()
    total = sum((to_money(t.amount) for t in txs), Decimal("0.00"))
    rec = Reconciliation(
        institution_id=inst.id,
        period_start=datetime.now(timezone.utc),
        period_end=datetime.now(timezone.utc),
        currency="USD",
        matched_count=len(txs),
        unmatched_count=0,
        total_matched_amount=total,
        discrepancy_amount=Decimal("0.00"),
        status="reconciled",
        report_json=json.dumps({"references": [t.transaction_reference for t in txs[:50]]}),
    )
    db.add(rec)
    db.commit()
    return {
        "reconciliation_id": rec.id,
        "institution_name": inst.name,
        "matched_count": len(txs),
        "total_matched_amount": str(to_money(total)),
        "currency": "USD",
        "status": "reconciled",
    }


# ---------------- SCHOOL PORTAL ----------------
@router.get("/school/overview")
def school_overview(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    inst = _get_user_institution(db, current_user, "school")
    school = db.execute(select(School).where(School.institution_id == inst.id)).scalar_one()
    students = db.execute(select(Student).where(Student.school_id == school.id)).scalars().all()
    txs = db.execute(
        select(PaymentTransaction).where(PaymentTransaction.institution_id == inst.id).order_by(PaymentTransaction.created_at.desc()).limit(25)
    ).scalars().all()
    total_outstanding = sum((to_money(s.fee_balance) for s in students), Decimal("0.00"))
    return {
        "school": {
            "id": school.id,
            "institution_id": inst.id,
            "school_code": school.school_code,
            "name": school.name,
            "current_term": school.current_term,
            "tuition_fee_default": str(to_money(school.tuition_fee_default)),
            "levy_fee_default": str(to_money(school.levy_fee_default)),
            "total_outstanding": str(to_money(total_outstanding)),
        },
        "students": [
            {
                "id": s.id,
                "student_number": s.student_number,
                "name": f"{s.first_name} {s.last_name}",
                "grade_or_form": s.grade_or_form,
                "fee_balance": str(to_money(s.fee_balance)),
                "currency": s.currency,
            }
            for s in students
        ],
        "payments": [
            {
                "transaction_reference": t.transaction_reference,
                "account_reference": t.account_reference,
                "amount": str(to_money(t.amount)),
                "currency": t.currency,
                "status": t.status,
                "created_at": t.created_at.isoformat(),
            }
            for t in txs
        ],
    }


@router.post("/school/students", status_code=201)
def register_student(
    payload: StudentCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    inst = _get_user_institution(db, current_user, "school")
    school = db.execute(select(School).where(School.institution_id == inst.id)).scalar_one()
    biller = db.execute(select(Biller).where(Biller.institution_id == inst.id)).scalars().first()
    stu = Student(
        school_id=school.id,
        student_number=payload.student_number.upper(),
        first_name=payload.first_name,
        last_name=payload.last_name,
        grade_or_form=payload.grade_or_form,
        fee_balance=to_money(payload.fee_balance),
        currency=payload.currency,
    )
    db.add(stu)
    db.flush()

    if payload.guardian_email:
        g_user = db.execute(select(User).where(User.email == payload.guardian_email.lower())).scalar_one_or_none()
        if g_user and g_user.guardian_record:
            db.add(GuardianStudent(guardian_id=g_user.guardian_record.id, student_id=stu.id))
            if biller and to_money(payload.fee_balance) > Decimal("0.00"):
                db.add(
                    OutstandingBill(
                        user_id=g_user.id,
                        institution_id=inst.id,
                        biller_id=biller.id,
                        category="school_fees",
                        account_reference=stu.student_number,
                        account_label=f"{stu.first_name} {stu.last_name} - {school.name}",
                        currency=stu.currency,
                        amount_due=to_money(payload.fee_balance),
                        due_date=datetime.now(timezone.utc),
                    )
                )
    db.commit()
    return {"id": stu.id, "student_number": stu.student_number}


@router.post("/school/invoices", status_code=201)
def create_school_invoice(
    payload: SchoolInvoiceCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    inst = _get_user_institution(db, current_user, "school")
    school = db.execute(select(School).where(School.institution_id == inst.id)).scalar_one()
    biller = db.execute(select(Biller).where(Biller.institution_id == inst.id)).scalars().first()
    stu = db.execute(
        select(Student).where(Student.school_id == school.id, Student.student_number == payload.student_number.upper())
    ).scalar_one_or_none()
    if not stu:
        raise HTTPException(status_code=404, detail="Student not found.")

    amt = to_money(payload.amount)
    dup = detect_duplicate_invoice(
        db,
        institution_id=inst.id,
        account_reference=stu.student_number,
        total_amount=amt,
        currency=payload.currency,
        description=payload.description,
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Duplicate invoice detected: {dup.invoice_number}")

    inv = Invoice(
        institution_id=inst.id,
        biller_id=biller.id,
        invoice_number=f"INV-SCH-{secrets.token_hex(3).upper()}",
        account_reference=stu.student_number,
        category="school_fees",
        description=payload.description,
        currency=payload.currency,
        total_amount=amt,
        due_date=payload.due_date,
        duplicate_hash=compute_invoice_duplicate_hash(
            institution_id=inst.id,
            account_reference=stu.student_number,
            total_amount=amt,
            currency=payload.currency,
            description=payload.description,
        ),
    )
    db.add(inv)
    db.flush()
    db.add(
        InvoiceItem(
            invoice_id=inv.id,
            item_code="TUITION",
            description=payload.description,
            quantity=1,
            unit_amount=amt,
            line_total=amt,
        )
    )
    stu.fee_balance = to_money(stu.fee_balance) + amt
    db.commit()
    return {"invoice_number": inv.invoice_number, "new_student_balance": str(to_money(stu.fee_balance))}


@router.post("/school/reconcile")
def reconcile_school(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    inst = _get_user_institution(db, current_user, "school")
    return _reconcile_institution(db, inst)


@router.get("/school/report.csv")
def export_school_csv(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Response:
    inst = _get_user_institution(db, current_user, "school")
    txs = db.execute(select(PaymentTransaction).where(PaymentTransaction.institution_id == inst.id)).scalars().all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["transaction_reference", "account_reference", "amount", "currency", "status", "created_at"])
    for t in txs:
        writer.writerow([t.transaction_reference, t.account_reference, str(to_money(t.amount)), t.currency, t.status, t.created_at.isoformat()])
    return Response(content=buf.getvalue(), media_type="text/csv")


# ---------------- COUNCIL / MUNICIPALITY PORTAL ----------------
@router.get("/council/overview")
def council_overview(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    inst = _get_user_institution(db, current_user, "municipality")
    muni = db.execute(select(Municipality).where(Municipality.institution_id == inst.id)).scalar_one()
    props = db.execute(select(Property).where(Property.municipality_id == muni.id)).scalars().all()
    txs = db.execute(
        select(PaymentTransaction).where(PaymentTransaction.institution_id == inst.id).order_by(PaymentTransaction.created_at.desc()).limit(25)
    ).scalars().all()
    return {
        "municipality": {"id": muni.id, "council_code": muni.council_code, "name": muni.name, "province": muni.province},
        "properties": [
            {
                "id": p.id,
                "account_number": p.account_number,
                "stand_number": p.stand_number,
                "address": p.address,
                "rates_balance": str(to_money(p.rates_balance)),
                "water_balance": str(to_money(p.water_balance)),
                "currency": p.currency,
            }
            for p in props
        ],
        "payments": [
            {
                "transaction_reference": t.transaction_reference,
                "category": t.category,
                "account_reference": t.account_reference,
                "amount": str(to_money(t.amount)),
                "currency": t.currency,
                "status": t.status,
            }
            for t in txs
        ],
    }


@router.post("/council/properties", status_code=201)
def create_property(
    payload: PropertyCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    inst = _get_user_institution(db, current_user, "municipality")
    muni = db.execute(select(Municipality).where(Municipality.institution_id == inst.id)).scalar_one()
    owner_id = None
    if payload.owner_email:
        owner = db.execute(select(User).where(User.email == payload.owner_email.lower())).scalar_one_or_none()
        if owner:
            owner_id = owner.id
    prop = Property(
        municipality_id=muni.id,
        owner_user_id=owner_id,
        account_number=payload.account_number.upper(),
        stand_number=payload.stand_number,
        address=payload.address,
        property_category=payload.property_category,
        rates_balance=to_money(payload.rates_balance),
        water_balance=to_money(payload.water_balance),
        currency=payload.currency,
    )
    db.add(prop)
    db.commit()
    return {"id": prop.id, "account_number": prop.account_number}


@router.post("/council/import-csv")
async def import_council_billing_csv(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Import billing records for municipalities that lack live REST APIs."""
    inst = _get_user_institution(db, current_user, "municipality")
    muni = db.execute(select(Municipality).where(Municipality.institution_id == inst.id)).scalar_one()
    text = (await file.read()).decode("utf-8")
    reader = csv.DictReader(io.StringIO(text))
    updated = 0
    for row in reader:
        acct = (row.get("account_number") or "").strip().upper()
        if not acct:
            continue
        prop = db.execute(
            select(Property).where(Property.municipality_id == muni.id, Property.account_number == acct)
        ).scalar_one_or_none()
        if prop:
            if row.get("rates_balance"):
                prop.rates_balance = to_money(row["rates_balance"])
            if row.get("water_balance"):
                prop.water_balance = to_money(row["water_balance"])
            updated += 1
    db.add(
        AuditLog(
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            action="council.csv_imported",
            resource_type="municipality",
            resource_id=muni.id,
            details_json=json.dumps({"records_updated": updated}),
        )
    )
    db.commit()
    return {"records_updated": updated}


@router.post("/council/reconcile")
def reconcile_council(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    inst = _get_user_institution(db, current_user, "municipality")
    return _reconcile_institution(db, inst)


# ---------------- BUSINESS PORTAL ----------------
@router.get("/business/overview")
def business_overview(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    inst = _get_user_institution(db, current_user, "business")
    biz = db.execute(select(BusinessAccount).where(BusinessAccount.institution_id == inst.id)).scalar_one()
    invoices = db.execute(select(Invoice).where(Invoice.institution_id == inst.id).order_by(Invoice.created_at.desc())).scalars().all()
    txs = db.execute(
        select(PaymentTransaction).where(PaymentTransaction.institution_id == inst.id).order_by(PaymentTransaction.created_at.desc())
    ).scalars().all()
    return {
        "business": {"id": biz.id, "merchant_code": biz.merchant_code, "business_name": biz.business_name, "category": biz.category},
        "invoices": [
            {
                "id": i.id,
                "invoice_number": i.invoice_number,
                "account_reference": i.account_reference,
                "description": i.description,
                "total_amount": str(to_money(i.total_amount)),
                "paid_amount": str(to_money(i.paid_amount)),
                "currency": i.currency,
                "status": i.status,
            }
            for i in invoices
        ],
        "payments": [
            {
                "transaction_reference": t.transaction_reference,
                "account_reference": t.account_reference,
                "amount": str(to_money(t.amount)),
                "currency": t.currency,
                "status": t.status,
            }
            for t in txs
        ],
    }


@router.post("/business/invoices", status_code=201)
def create_business_invoice(
    payload: BusinessInvoiceCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    inst = _get_user_institution(db, current_user, "business")
    biller = db.execute(select(Biller).where(Biller.institution_id == inst.id)).scalars().first()
    amt = to_money(payload.amount)
    dup = detect_duplicate_invoice(
        db,
        institution_id=inst.id,
        account_reference=payload.account_reference,
        total_amount=amt,
        currency=payload.currency,
        description=payload.description,
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Duplicate invoice detected: {dup.invoice_number}")

    payer_id = None
    if payload.payer_email:
        payer = db.execute(select(User).where(User.email == payload.payer_email.lower())).scalar_one_or_none()
        if payer:
            payer_id = payer.id

    inv = Invoice(
        institution_id=inst.id,
        biller_id=biller.id,
        payer_user_id=payer_id,
        invoice_number=payload.invoice_number.upper(),
        account_reference=payload.account_reference,
        category="business_invoice",
        description=payload.description,
        currency=payload.currency,
        total_amount=amt,
        due_date=payload.due_date,
        duplicate_hash=compute_invoice_duplicate_hash(
            institution_id=inst.id,
            account_reference=payload.account_reference,
            total_amount=amt,
            currency=payload.currency,
            description=payload.description,
        ),
    )
    db.add(inv)
    db.commit()
    return {"invoice_number": inv.invoice_number, "status": inv.status}
