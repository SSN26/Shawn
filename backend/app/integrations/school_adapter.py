"""School payments integration adapter (student lookup, termly fees, levies, reconciliation)."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import to_money
from app.integrations.base import InstitutionPostingResult, VerifiedBillItem
from app.models.billing import BillStatus, OutstandingBill
from app.models.institutions import Biller, GuardianStudent, Institution, School, Student
from app.models.users import Guardian


class SchoolAdapter:
    """Adapter for school fee lookups and verified student balance settlement."""

    def lookup_accounts(
        self,
        db: Session,
        *,
        user_id: str,
        account_reference: str | None = None,
        query_name: str | None = None,
    ) -> list[VerifiedBillItem]:
        stmt = (
            select(Student, School, Institution, Biller)
            .join(School, Student.school_id == School.id)
            .join(Institution, School.institution_id == Institution.id)
            .join(Biller, Biller.institution_id == Institution.id)
            .join(GuardianStudent, GuardianStudent.student_id == Student.id)
            .join(Guardian, GuardianStudent.guardian_id == Guardian.id)
            .where(Guardian.user_id == user_id, Student.is_active.is_(True))
        )
        if account_reference:
            stmt = stmt.where(Student.student_number == account_reference.upper())

        rows = db.execute(stmt).all()
        items: list[VerifiedBillItem] = []
        for student, school, inst, biller in rows:
            full_name = f"{student.first_name} {student.last_name}"
            if query_name and query_name.lower() not in full_name.lower() and query_name.lower() not in school.name.lower():
                continue
            bill = db.execute(
                select(OutstandingBill).where(
                    OutstandingBill.user_id == user_id,
                    OutstandingBill.account_reference == student.student_number,
                    OutstandingBill.status != BillStatus.PAID.value,
                )
            ).scalar_one_or_none()
            items.append(
                VerifiedBillItem(
                    institution_id=inst.id,
                    institution_name=school.name,
                    biller_id=biller.id,
                    category="school_fees",
                    account_reference=student.student_number,
                    account_label=f"{full_name} ({student.grade_or_form}) - {school.name}",
                    amount_due=to_money(student.fee_balance),
                    currency=student.currency,
                    supports_partial=biller.supports_partial_payment,
                    outstanding_bill_id=bill.id if bill else None,
                    metadata={"student_id": student.id, "school_code": school.school_code, "term": school.current_term},
                )
            )
        return items

    def apply_payment(
        self,
        db: Session,
        *,
        institution_id: str,
        account_reference: str,
        amount: Decimal,
        currency: str,
        transaction_reference: str,
    ) -> InstitutionPostingResult:
        school = db.execute(select(School).where(School.institution_id == institution_id)).scalar_one_or_none()
        if not school:
            return InstitutionPostingResult(posted=False, institution_receipt_ref="", message="School not found")

        student = db.execute(
            select(Student).where(
                Student.school_id == school.id,
                Student.student_number == account_reference,
            )
        ).scalar_one_or_none()
        if not student:
            return InstitutionPostingResult(posted=False, institution_receipt_ref="", message="Student account not found")

        paid = to_money(amount)
        new_balance = max(Decimal("0.00"), to_money(student.fee_balance) - paid)
        student.fee_balance = new_balance
        return InstitutionPostingResult(
            posted=True,
            institution_receipt_ref=f"SCH-{school.school_code}-{transaction_reference[-8:]}",
            message=f"Applied {paid} {currency} to {student.first_name} {student.last_name}; remaining balance {new_balance} {currency}.",
        )
