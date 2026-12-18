"""Central AI Agent Orchestrator implementing deterministic financial state workflows."""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.intelligence.financial_insights import conversational_transaction_search
from app.ai.nlu.engine import nlu_engine
from app.core.config import SHAWN_ROOT
from app.core.database import to_money
from app.core.logging import AI_INTENT_COUNTER
from app.core.redis_client import cache_client
from app.integrations.base import VerifiedBillItem
from app.integrations.registry import lookup_verified_bills
from app.models.ai_voice import Conversation, ConversationMessage, Reminder
from app.models.billing import BillStatus, OutstandingBill
from app.models.common import TransactionStatus
from app.models.institutions import GuardianStudent, Institution, Student
from app.models.payments import PaymentTransaction, Receipt
from app.models.users import Guardian, User
from app.payments.engine import (
    PaymentError,
    cancel_payment_request,
    initiate_payment,
)


def _parse_reminder_date(raw_date: str | None) -> datetime:
    now = datetime.now(timezone.utc)
    if not raw_date:
        return now + timedelta(days=30)
    low = raw_date.lower()
    if "next month" in low or "mwedzi" in low or "nyanga" in low:
        return now + timedelta(days=30)
    if "next week" in low or "svondo" in low or "viki" in low:
        return now + timedelta(days=7)
    if "tomorrow" in low:
        return now + timedelta(days=1)
    try:
        parsed = datetime.fromisoformat(raw_date)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return now + timedelta(days=30)


def _format_payment_summary_text(tx: PaymentTransaction, institution_name: str, language: str) -> str:
    amt = to_money(tx.amount)
    fee = to_money(tx.platform_fee)
    tot = to_money(tx.total_payable)
    if language == "sn":
        return (
            f"Ndapota ongororai mutengo wekubhadhara uyu:\n"
            f"- Sangano: {institution_name}\n"
            f"- Akaunti: {tx.account_reference}\n"
            f"- Mari yebhiri: {amt} {tx.currency}\n"
            f"- Muripo weplatform: {fee} {tx.currency}\n"
            f"- Mari yose inobhadharwa: {tot} {tx.currency}\n"
            f"Ndapota isai PIN yenyu kuti mutendere kubhadhara uku."
        )
    if language == "nd":
        return (
            f"Sicela uhlole isifinyezo sokubhadala:\n"
            f"- Inhlangano: {institution_name}\n"
            f"- I-akhawunti: {tx.account_reference}\n"
            f"- Imali yebhili: {amt} {tx.currency}\n"
            f"- Imali yesevisi: {fee} {tx.currency}\n"
            f"- Isamba esizabhadalwa: {tot} {tx.currency}\n"
            f"Sicela ufake i-PIN yakho ukuze uqinisekise lokhu kubhadala."
        )
    return (
        f"Please review and authorize your payment summary:\n"
        f"- Recipient Institution: {institution_name}\n"
        f"- Account / Reference: {tx.account_reference}\n"
        f"- Amount: {amt} {tx.currency}\n"
        f"- Transaction Fee: {fee} {tx.currency}\n"
        f"- Total Payable: {tot} {tx.currency}\n"
        f"Enter your payment PIN to confirm and execute this transaction."
    )


class ShawnAgentOrchestrator:
    """Deterministic multi-turn conversational workflow engine (AI never directly modifies balances)."""

    def _get_or_create_conversation(
        self,
        db: Session,
        *,
        user: User,
        conversation_id: str | None,
        channel: str,
        language: str,
    ) -> Conversation:
        if conversation_id:
            conv = db.get(Conversation, conversation_id)
            if conv and conv.user_id == user.id:
                return conv
        conv = Conversation(
            user_id=user.id,
            channel=channel,
            language=language or user.preferred_language,
            workflow_state="IDLE",
            context_json="{}",
        )
        db.add(conv)
        db.flush()
        return conv

    def _load_user_names(self, db: Session, user_id: str) -> tuple[list[str], list[str]]:
        student_rows = db.execute(
            select(Student.first_name, Student.last_name)
            .join(GuardianStudent, GuardianStudent.student_id == Student.id)
            .join(Guardian, GuardianStudent.guardian_id == Guardian.id)
            .where(Guardian.user_id == user_id)
        ).all()
        students = [f"{fn} {ln}" for fn, ln in student_rows]
        institutions = [row[0] for row in db.execute(select(Institution.name)).all()]
        return students, institutions

    def handle_message(
        self,
        db: Session,
        *,
        user: User,
        text: str,
        conversation_id: str | None = None,
        channel: str = "web",
        modality: str = "text",
        speech_confidence: float | None = None,
        preferred_language: str | None = None,
    ) -> dict[str, Any]:
        conv = self._get_or_create_conversation(
            db,
            user=user,
            conversation_id=conversation_id,
            channel=channel,
            language=preferred_language or user.preferred_language,
        )

        # Hydrate context from Redis first, fallback to DB context_json
        ctx: dict[str, Any] = cache_client.get_json(f"conv_ctx:{conv.id}") or json.loads(conv.context_json or "{}")
        known_students, known_institutions = self._load_user_names(db, user.id)

        nlu = nlu_engine.understand(
            text,
            preferred_language=preferred_language or conv.language or user.preferred_language,
            active_context=ctx,
            known_students=known_students,
            known_institutions=known_institutions,
        )

        conf_band = "high" if nlu.confidence >= 0.75 else ("medium" if nlu.confidence >= 0.62 else "low")
        AI_INTENT_COUNTER.labels(intent=nlu.intent, language=nlu.language, confidence_band=conf_band).inc()

        # Persist user message
        db.add(
            ConversationMessage(
                conversation_id=conv.id,
                sender="user",
                modality=modality,
                content=text,
                language=nlu.language,
                detected_intent=nlu.intent,
                confidence=nlu.confidence,
                speech_confidence=speech_confidence,
                entities_json=json.dumps(nlu.entities),
                needs_human_review=nlu.needs_human_review,
            )
        )

        if user.consent_ai_training:
            if str(SHAWN_ROOT) not in sys.path:
                sys.path.insert(0, str(SHAWN_ROOT))
            from ml.datasets.consented_capture import capture_consented_example

            capture_consented_example(
                utterance=text,
                predicted_intent=nlu.intent,
                corrected_intent=None,
                language=nlu.language,
                confidence=nlu.confidence,
                user_consented=True,
            )

        # Execute deterministic workflow handler based on intent + dialogue state
        reply_text, next_state, pending_auth, structured_data = self._dispatch_workflow(
            db, user=user, conv=conv, ctx=ctx, nlu=nlu, raw_text=text
        )

        conv.workflow_state = next_state
        conv.active_intent = nlu.intent
        conv.language = nlu.language
        conv.context_json = json.dumps(ctx)
        cache_client.set_json(f"conv_ctx:{conv.id}", ctx, ttl_seconds=3600)

        db.add(
            ConversationMessage(
                conversation_id=conv.id,
                sender="assistant",
                modality=modality,
                content=reply_text,
                language=nlu.language,
                detected_intent=nlu.intent,
                confidence=nlu.confidence,
                entities_json=json.dumps(structured_data or {}),
            )
        )
        db.commit()

        return {
            "conversation_id": conv.id,
            "workflow_state": next_state,
            "language": nlu.language,
            "intent": nlu.intent,
            "confidence": nlu.confidence,
            "needs_human_review": nlu.needs_human_review,
            "entities": nlu.entities,
            "reply": reply_text,
            "pending_authorization": pending_auth,
            "data": structured_data,
        }

    def _dispatch_workflow(
        self,
        db: Session,
        *,
        user: User,
        conv: Conversation,
        ctx: dict[str, Any],
        nlu: Any,
        raw_text: str,
    ) -> tuple[str, str, dict[str, Any] | None, dict[str, Any]]:
        entities = dict(nlu.entities)
        intent = nlu.intent
        lang = nlu.language

        # Follow-up continuity: if waiting for clarification/amount on an active bill
        if ctx.get("awaiting_slot") and ("amount" in entities or "meter_number" in entities or "student_name" in entities):
            merged = {**ctx.get("pending_entities", {}), **entities}
            entities = merged
            intent = ctx.get("pending_intent", intent)
            ctx.pop("awaiting_slot", None)

        # 1. Ambiguous with no entities -> ask clarification
        if nlu.is_ambiguous and not entities and not ctx.get("active_bill"):
            return nlu.clarification_prompt or "Could you please clarify your payment request?", "AWAITING_CLARIFICATION", None, {}

        # 2. CANCEL_PAYMENT_REQUEST
        if intent == "CANCEL_PAYMENT_REQUEST":
            pending_tx_id = ctx.get("pending_transaction_id")
            if pending_tx_id:
                try:
                    tx = cancel_payment_request(db, user=user, transaction_id=pending_tx_id)
                    ctx.pop("pending_transaction_id", None)
                    return (
                        f"Your payment request {tx.transaction_reference} has been cancelled. No funds were debited.",
                        "CANCELLED",
                        None,
                        {"transaction_reference": tx.transaction_reference, "status": tx.status},
                    )
                except PaymentError as exc:
                    return str(exc), "IDLE", None, {}
            return "There is no active pending payment request to cancel.", "IDLE", None, {}

        # 3. VIEW_OUTSTANDING_BILLS or CHECK_BALANCE
        if intent in ("VIEW_OUTSTANDING_BILLS", "CHECK_BALANCE"):
            category = entities.get("payment_category")
            acct_ref = (
                entities.get("student_number")
                or entities.get("property_account_number")
                or entities.get("meter_number")
                or entities.get("invoice_number")
            )
            query_name = entities.get("student_name") or entities.get("municipality") or entities.get("institution_name")
            bills = lookup_verified_bills(
                db, user_id=user.id, category=category, account_reference=acct_ref, query_name=query_name
            )
            if not bills:
                return (
                    "I checked your linked accounts and found no matching bills or balances. You can link a student, property, or meter in Accounts.",
                    "IDLE",
                    None,
                    {"bills": []},
                )
            # Save active bill in conversation context for seamless follow-up ("Pay 50 dollars")
            ctx["active_bill"] = {
                "institution_id": bills[0].institution_id,
                "institution_name": bills[0].institution_name,
                "biller_id": bills[0].biller_id,
                "category": bills[0].category,
                "account_reference": bills[0].account_reference,
                "amount_due": str(bills[0].amount_due),
                "currency": bills[0].currency,
                "outstanding_bill_id": bills[0].outstanding_bill_id,
            }
            lines = [f"• {b.account_label}: {b.amount_due} {b.currency}" for b in bills]
            summary = "Here are your verified balances:\n" + "\n".join(lines) + "\nSay e.g. 'Pay 50 dollars' or 'Pay full amount' to proceed."
            return summary, "BILL_RETRIEVED", None, {
                "bills": [
                    {
                        "institution_name": b.institution_name,
                        "category": b.category,
                        "account_reference": b.account_reference,
                        "account_label": b.account_label,
                        "amount_due": str(b.amount_due),
                        "currency": b.currency,
                    }
                    for b in bills
                ]
            }

        # 4. VIEW_TRANSACTIONS
        if intent == "VIEW_TRANSACTIONS":
            count_m = re.search(r"\b(\d+)\b", raw_text)
            limit = min(20, int(count_m.group(1))) if count_m else 5
            txs = conversational_transaction_search(db, user_id=user.id, query=raw_text, limit=limit)
            if not txs:
                return "You have no transactions recorded yet.", "IDLE", None, {"transactions": []}
            lines = [
                f"• {t.transaction_reference}: {to_money(t.amount)} {t.currency} ({t.category}) — {t.status}"
                for t in txs[:limit]
            ]
            return "Your recent transactions:\n" + "\n".join(lines), "IDLE", None, {
                "transactions": [
                    {
                        "transaction_reference": t.transaction_reference,
                        "amount": str(to_money(t.amount)),
                        "currency": t.currency,
                        "category": t.category,
                        "status": t.status,
                    }
                    for t in txs[:limit]
                ]
            }

        # 5. CHECK_PAYMENT_STATUS
        if intent == "CHECK_PAYMENT_STATUS":
            tx_ref = entities.get("transaction_reference")
            stmt = select(PaymentTransaction).where(PaymentTransaction.user_id == user.id)
            if tx_ref:
                stmt = stmt.where(PaymentTransaction.transaction_reference == tx_ref)
            else:
                stmt = stmt.order_by(PaymentTransaction.created_at.desc())
            tx = db.execute(stmt).scalars().first()
            if not tx:
                return "I could not find a matching transaction reference on your account.", "IDLE", None, {}
            return (
                f"Transaction {tx.transaction_reference} for {to_money(tx.amount)} {tx.currency} ({tx.account_reference}) is currently {tx.status}.",
                "IDLE",
                None,
                {"transaction_reference": tx.transaction_reference, "status": tx.status},
            )

        # 6. GET_RECEIPT
        if intent == "GET_RECEIPT":
            rcp_num = entities.get("receipt_number")
            stmt = select(Receipt).where(Receipt.user_id == user.id)
            if rcp_num:
                stmt = stmt.where(Receipt.receipt_number == rcp_num)
            else:
                stmt = stmt.order_by(Receipt.created_at.desc())
            rcp = db.execute(stmt).scalars().first()
            if not rcp:
                return "No payment receipt found yet.", "IDLE", None, {}
            msg = f"Receipt {rcp.receipt_number} for {to_money(rcp.amount)} {rcp.currency} is ready."
            if rcp.utility_token:
                msg += f" Electricity token: {rcp.utility_token}."
            return msg, "IDLE", None, {
                "receipt_number": rcp.receipt_number,
                "amount": str(to_money(rcp.amount)),
                "currency": rcp.currency,
                "utility_token": rcp.utility_token,
            }

        # 7. SCHEDULE_REMINDER
        if intent == "SCHEDULE_REMINDER":
            if nlu.missing_slots:
                ctx["awaiting_slot"] = nlu.missing_slots[0]
                ctx["pending_intent"] = intent
                ctx["pending_entities"] = entities
                return nlu.clarification_prompt or "When and for which bill should I remind you?", "COLLECTING_SLOTS", None, {}

            category = entities.get("payment_category", "council_rates")
            remind_at = _parse_reminder_date(entities.get("payment_date"))
            expected_amt = Decimal(entities["amount"]) if entities.get("amount") else None
            rem = Reminder(
                user_id=user.id,
                title=f"Shawn Reminder: {category.replace('_', ' ').title()}",
                category=category,
                expected_amount=expected_amt,
                currency=entities.get("currency", "USD"),
                remind_at=remind_at,
                recurrence_rule="monthly" if "month" in (entities.get("payment_date") or "") else "once",
                auto_pay_authorized=False,
            )
            db.add(rem)
            db.flush()
            return (
                f"Reminder scheduled for {remind_at.strftime('%Y-%m-%d')} ({category.replace('_', ' ')}). "
                "No automatic debit will occur without your explicit authorization; you can cancel anytime.",
                "IDLE",
                None,
                {"reminder_id": rem.id, "remind_at": remind_at.isoformat(), "category": category},
            )

        # 8. Payment Intents -> Prepare Payment Request & Require Explicit Authorization
        return self._prepare_payment_flow(db, user=user, conv=conv, ctx=ctx, intent=intent, entities=entities, nlu=nlu)

    def _prepare_payment_flow(
        self,
        db: Session,
        *,
        user: User,
        conv: Conversation,
        ctx: dict[str, Any],
        intent: str,
        entities: dict[str, Any],
        nlu: Any,
    ) -> tuple[str, str, dict[str, Any] | None, dict[str, Any]]:
        category_map = {
            "PAY_SCHOOL_FEES": "school_fees",
            "PAY_COUNCIL_RATES": "council_rates",
            "PAY_ELECTRICITY": "electricity",
            "PAY_WATER": "water",
            "PAY_BUSINESS_INVOICE": "business_invoice",
        }
        category = entities.get("payment_category") or category_map.get(intent)
        if not category and ctx.get("active_bill"):
            category = ctx["active_bill"]["category"]

        # Multi-bill "pay all outstanding bills" or "pay fees for two children"
        if entities.get("batch_scope") == "multiple" and intent in ("PAY_FULL_AMOUNT", "PAY_SCHOOL_FEES"):
            bills = lookup_verified_bills(db, user_id=user.id, category=category)
            unpaid = [b for b in bills if b.amount_due > Decimal("0.00")]
            if not unpaid:
                return "You currently have no unpaid balances for that selection.", "IDLE", None, {"bills": []}
            # Prepare first bill & list all targets cleanly for explicit step-by-step PIN authorization
            first = unpaid[0]
            tx = initiate_payment(
                db,
                user=user,
                institution_id=first.institution_id,
                biller_id=first.biller_id,
                category=first.category,
                account_reference=first.account_reference,
                amount=first.amount_due,
                currency=first.currency,
                idempotency_key=f"ai-{conv.id}-{first.account_reference}-{first.amount_due}",
                outstanding_bill_id=first.outstanding_bill_id,
                conversation_id=conv.id,
                provider_code=self._resolve_provider_code(entities.get("payment_method")),
            )
            ctx["pending_transaction_id"] = tx.id
            summary = (
                f"Found {len(unpaid)} unpaid accounts. Preparing payment 1 of {len(unpaid)}:\n"
                + _format_payment_summary_text(tx, first.institution_name, nlu.language)
            )
            return summary, "AWAITING_AUTHORIZATION", self._build_auth_payload(tx, first.institution_name), {
                "batch_count": len(unpaid)
            }

        # Check electricity missing meter/amount
        if intent == "PAY_ELECTRICITY" and nlu.missing_slots:
            bills = lookup_verified_bills(db, user_id=user.id, category="electricity")
            if "meter_number" in nlu.missing_slots and bills:
                entities["meter_number"] = bills[0].account_reference
                nlu.missing_slots = [s for s in nlu.missing_slots if s != "meter_number"]
            if nlu.missing_slots:
                ctx["awaiting_slot"] = nlu.missing_slots[0]
                ctx["pending_intent"] = intent
                ctx["pending_entities"] = entities
                return nlu.clarification_prompt or "Please provide your meter number and amount.", "COLLECTING_SLOTS", None, {}

        # Lookup target verified bill
        acct_ref = (
            entities.get("student_number")
            or entities.get("property_account_number")
            or entities.get("meter_number")
            or entities.get("invoice_number")
        )
        query_name = entities.get("student_name") or entities.get("municipality") or entities.get("institution_name")

        target_bill: VerifiedBillItem | None = None
        if ctx.get("active_bill") and not acct_ref and not query_name:
            ab = ctx["active_bill"]
            bills = lookup_verified_bills(
                db, user_id=user.id, category=ab["category"], account_reference=ab["account_reference"]
            )
            if bills:
                target_bill = bills[0]

        if not target_bill:
            bills = lookup_verified_bills(
                db, user_id=user.id, category=category, account_reference=acct_ref, query_name=query_name
            )
            if len(bills) > 1 and not entities.get("amount"):
                options = "\n".join(f"• {b.account_label}: {b.amount_due} {b.currency}" for b in bills)
                ctx["awaiting_slot"] = "account_choice"
                ctx["pending_intent"] = intent
                ctx["pending_entities"] = entities
                return (
                    f"I found multiple matching accounts. Please specify which one (or share the account number):\n{options}",
                    "AWAITING_CLARIFICATION",
                    None,
                    {"options": [b.account_reference for b in bills]},
                )
            if bills:
                target_bill = bills[0]

        if not target_bill:
            ctx["awaiting_slot"] = "account_reference"
            ctx["pending_intent"] = intent
            ctx["pending_entities"] = entities
            return (
                "I could not find a linked account for that request. Please provide the student number, property account, or meter number.",
                "COLLECTING_SLOTS",
                None,
                {},
            )

        # Determine amount: explicit entity, or full balance if PAY_FULL_AMOUNT / unpaid bill
        raw_amount = entities.get("amount")
        if raw_amount:
            pay_amount = to_money(raw_amount)
        elif intent == "PAY_FULL_AMOUNT" or (target_bill.amount_due > Decimal("0.00") and category != "electricity"):
            pay_amount = target_bill.amount_due
        else:
            ctx["active_bill"] = {
                "institution_id": target_bill.institution_id,
                "institution_name": target_bill.institution_name,
                "biller_id": target_bill.biller_id,
                "category": target_bill.category,
                "account_reference": target_bill.account_reference,
                "amount_due": str(target_bill.amount_due),
                "currency": target_bill.currency,
                "outstanding_bill_id": target_bill.outstanding_bill_id,
            }
            ctx["awaiting_slot"] = "amount"
            ctx["pending_intent"] = intent
            ctx["pending_entities"] = entities
            return (
                f"Account {target_bill.account_label} has balance {target_bill.amount_due} {target_bill.currency}. How much would you like to pay?",
                "COLLECTING_SLOTS",
                None,
                {},
            )

        if pay_amount <= Decimal("0.00"):
            return (
                f"The verified balance for {target_bill.account_label} is already 0.00 {target_bill.currency}. Please specify an amount if you want to make a credit payment.",
                "IDLE",
                None,
                {},
            )

        currency = entities.get("currency") or target_bill.currency
        # Currency clarification if user mentions an explicit currency different from account currency without confirming
        provider_code = self._resolve_provider_code(entities.get("payment_method"))
        idem_key = f"ai-{conv.id}-{conv.messages[-1].id if conv.messages else ''}-{target_bill.account_reference}-{pay_amount}-{currency}"

        tx = initiate_payment(
            db,
            user=user,
            institution_id=target_bill.institution_id,
            biller_id=target_bill.biller_id,
            category=target_bill.category,
            account_reference=target_bill.account_reference,
            amount=pay_amount,
            currency=currency,
            idempotency_key=idem_key,
            provider_code=provider_code,
            outstanding_bill_id=target_bill.outstanding_bill_id,
            conversation_id=conv.id,
        )
        ctx["pending_transaction_id"] = tx.id
        ctx["active_bill"] = {
            "institution_id": target_bill.institution_id,
            "institution_name": target_bill.institution_name,
            "biller_id": target_bill.biller_id,
            "category": target_bill.category,
            "account_reference": target_bill.account_reference,
            "amount_due": str(target_bill.amount_due),
            "currency": currency,
            "outstanding_bill_id": target_bill.outstanding_bill_id,
        }
        return (
            _format_payment_summary_text(tx, target_bill.institution_name, nlu.language),
            "AWAITING_AUTHORIZATION",
            self._build_auth_payload(tx, target_bill.institution_name),
            {"transaction_reference": tx.transaction_reference},
        )

    @staticmethod
    def _resolve_provider_code(method: str | None) -> str:
        if method in ("ecocash", "onemoney", "innbucks"):
            return "ecocash_sandbox"
        if method == "zimswitch":
            return "zimswitch_sandbox"
        return "paynow_sandbox"

    @staticmethod
    def _build_auth_payload(tx: PaymentTransaction, institution_name: str) -> dict[str, Any]:
        return {
            "transaction_id": tx.id,
            "transaction_reference": tx.transaction_reference,
            "recipient_institution": institution_name,
            "account_reference": tx.account_reference,
            "category": tx.category,
            "amount": str(to_money(tx.amount)),
            "currency": tx.currency,
            "platform_fee": str(to_money(tx.platform_fee)),
            "total_payable": str(to_money(tx.total_payable)),
            "status": tx.status,
            "requires_pin": True,
        }


agent_orchestrator = ShawnAgentOrchestrator()
