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
from app.ai.nlu.spoken_normalizer import is_spoken_affirmative, is_spoken_negative, normalize_account_input
from app.ai.orchestrator.i18n import t_msg
from app.core.config import SHAWN_ROOT
from app.core.database import to_money
from app.core.logging import AI_INTENT_COUNTER
from app.core.redis_client import cache_client
from app.integrations.base import VerifiedBillItem
from app.integrations.directory_adapter import list_biller_catalog
from app.integrations.registry import lookup_verified_bills
from app.integrations.validation import validate_biller_account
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
    if "next month" in low or "mwedzi" in low or "nyanga" in low or "mwezi" in low or "mois prochain" in low or "próximo mês" in low or "proximo mes" in low or "nächsten monat" in low or "naechsten monat" in low:
        return now + timedelta(days=30)
    if "next week" in low or "svondo" in low or "viki" in low or "wiki" in low or "semaine prochaine" in low or "próxima semana" in low or "nächste woche" in low:
        return now + timedelta(days=7)
    if "tomorrow" in low or "kesho" in low or "demain" in low or "amanhã" in low or "amanha" in low or "morgen" in low:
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
    if language == "sw":
        return (
            f"Tafadhali kagua na uidhinishe muhtasari wako wa malipo:\n"
            f"- Taasisi Pokeaji: {institution_name}\n"
            f"- Akaunti / Kumbukumbu: {tx.account_reference}\n"
            f"- Kiasi: {amt} {tx.currency}\n"
            f"- Ada ya Muamala: {fee} {tx.currency}\n"
            f"- Jumla ya Kulipwa: {tot} {tx.currency}\n"
            f"Weka PIN yako ya malipo ili kuthibitisha na kukamilisha muamala huu."
        )
    if language == "fr":
        return (
            f"Veuillez vérifier et autoriser le résumé de votre paiement :\n"
            f"- Institution bénéficiaire : {institution_name}\n"
            f"- Compte / Référence : {tx.account_reference}\n"
            f"- Montant : {amt} {tx.currency}\n"
            f"- Frais de transaction : {fee} {tx.currency}\n"
            f"- Total à payer : {tot} {tx.currency}\n"
            f"Saisissez votre code PIN de paiement pour confirmer et exécuter cette transaction."
        )
    if language == "pt":
        return (
            f"Por favor, reveja e autorize o resumo do seu pagamento:\n"
            f"- Instituição Beneficiária: {institution_name}\n"
            f"- Conta / Referência: {tx.account_reference}\n"
            f"- Valor: {amt} {tx.currency}\n"
            f"- Taxa de Transação: {fee} {tx.currency}\n"
            f"- Total a Pagar: {tot} {tx.currency}\n"
            f"Introduza o seu PIN de pagamento para confirmar e executar esta transação."
        )
    if language == "de":
        return (
            f"Bitte prüfen und autorisieren Sie Ihre Zahlungsübersicht:\n"
            f"- Empfängerinstitution: {institution_name}\n"
            f"- Konto / Referenz: {tx.account_reference}\n"
            f"- Betrag: {amt} {tx.currency}\n"
            f"- Transaktionsgebühr: {fee} {tx.currency}\n"
            f"- Gesamtbetrag: {tot} {tx.currency}\n"
            f"Geben Sie Ihre Zahlungs-PIN ein, um diese Transaktion zu bestätigen und auszuführen."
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

        # Follow-up continuity: if waiting for clarification/amount/account_reference on an active bill or selected catalog biller
        awaiting_slot = ctx.get("awaiting_slot")
        has_explicit_ref = any(
            k in entities for k in ("meter_number", "student_number", "property_account_number", "account_reference")
        )
        if awaiting_slot in ("catalog_account_reference", "meter_number") and not has_explicit_ref and raw_text.strip():
            cleaned_ref = normalize_account_input(raw_text)
            slot_key = "meter_number" if awaiting_slot == "meter_number" else "account_reference"
            entities = {**ctx.get("pending_entities", {}), **entities, slot_key: cleaned_ref}
            intent = ctx.get("pending_intent", "PAY_SCHOOL_FEES")
            ctx.pop("awaiting_slot", None)
        elif awaiting_slot and (
            "amount" in entities
            or has_explicit_ref
            or "student_name" in entities
            or "institution_name" in entities
            or "municipality" in entities
        ):
            merged = {**ctx.get("pending_entities", {}), **entities}
            entities = merged
            intent = ctx.get("pending_intent", intent)
            ctx.pop("awaiting_slot", None)
        elif ctx.get("listed_category") and ("institution_name" in entities or "municipality" in entities) and not intent.startswith("PAY_"):
            cat_to_intent = {
                "school_fees": "PAY_SCHOOL_FEES",
                "council_rates": "PAY_COUNCIL_RATES",
                "electricity": "PAY_ELECTRICITY",
                "wifi_internet": "PAY_WIFI",
                "insurance": "PAY_INSURANCE",
            }
            intent = cat_to_intent.get(ctx["listed_category"], "PAY_SCHOOL_FEES")
            entities.setdefault("payment_category", ctx["listed_category"])
            ctx.pop("listed_category", None)

        # 0. Voice safety guard: spoken "yes / confirm / ehe / yebo" keeps AWAITING_AUTHORIZATION and requires PIN
        if ctx.get("pending_transaction_id") and is_spoken_affirmative(raw_text) and not entities:
            tx = db.get(PaymentTransaction, ctx["pending_transaction_id"])
            if tx and tx.status == TransactionStatus.AWAITING_AUTHORIZATION.value:
                inst_obj = db.get(Institution, tx.institution_id)
                inst_name = inst_obj.name if inst_obj else "Biller"
                return (
                    t_msg(lang, "pin_required_voice", amt=to_money(tx.amount), ccy=tx.currency, inst=inst_name),
                    "AWAITING_AUTHORIZATION",
                    self._build_auth_payload(tx, inst_name),
                    {"requires_pin": True, "voice_biometrics_sufficient_for_payment": False},
                )
        if ctx.get("pending_transaction_id") and is_spoken_negative(raw_text) and not entities:
            intent = "CANCEL_PAYMENT_REQUEST"

        # 0b. Conversational greeting / capability / help recognition across all 7 languages
        clean_low = re.sub(r"[^\w\s]", "", raw_text.lower()).strip()
        greeting_phrases = {
            "hi", "hello", "hey", "hi shawn", "hello shawn", "good morning", "good afternoon",
            "good evening", "help", "what can you do", "thank you", "thanks", "how are you",
            "mhoro", "mhoroi", "mangwanani", "masikati", "manheru", "mazvita", "ndatenda",
            "salibonani", "sawubona", "livukile", "ngiyabonga",
            "habari", "hujambo", "mambo", "asante", "msaada",
            "bonjour", "salut", "merci", "aide",
            "ola", "olá", "bom dia", "obrigado", "ajuda",
            "hallo", "guten tag", "danke", "hilfe",
        }
        if not entities and not awaiting_slot and clean_low in greeting_phrases:
            return t_msg(lang, "greeting"), "IDLE", None, {"assistant_ready": True}

        # 1. Ambiguous with no entities -> ask clarification
        if nlu.is_ambiguous and not entities and not ctx.get("active_bill") and not ctx.get("awaiting_slot"):
            return nlu.clarification_prompt or t_msg(lang, "clarify_fallback"), "AWAITING_CLARIFICATION", None, {}

        # 1b. LIST_BILLERS (schools, councils, wifi, insurance, all)
        if intent == "LIST_BILLERS":
            cat = entities.get("payment_category")
            billers = list_biller_catalog(db, category=cat)
            ctx["listed_category"] = cat
            lines = [f"• {b['display_name']} ({b['category'].replace('_', ' ')}) — {b['city']}" for b in billers]
            summary = f"{t_msg(lang, 'billers_header')}\n" + "\n".join(lines) + f"\n{t_msg(lang, 'billers_footer')}"
            return summary, "BILLERS_LISTED", None, {"billers": billers}

        # 1c. VIEW_REMINDERS (recall scheduled reminders)
        if intent == "VIEW_REMINDERS":
            rems = db.execute(
                select(Reminder)
                .where(Reminder.user_id == user.id, Reminder.status != "cancelled")
                .order_by(Reminder.remind_at.asc())
            ).scalars().all()
            if not rems:
                return t_msg(lang, "no_reminders"), "IDLE", None, {"reminders": []}
            lines = [
                f"• {r.title} ({r.category.replace('_', ' ')}) — {r.remind_at.strftime('%Y-%m-%d')}"
                + (f" [{to_money(r.expected_amount)} {r.currency}]" if r.expected_amount else "")
                + f" ({r.status})"
                for r in rems
            ]
            return f"{t_msg(lang, 'reminders_header')}\n" + "\n".join(lines), "IDLE", None, {
                "reminders": [
                    {
                        "id": r.id,
                        "title": r.title,
                        "category": r.category,
                        "remind_at": r.remind_at.isoformat(),
                        "status": r.status,
                    }
                    for r in rems
                ]
            }

        # 2. CANCEL_PAYMENT_REQUEST
        if intent == "CANCEL_PAYMENT_REQUEST":
            pending_tx_id = ctx.get("pending_transaction_id")
            if pending_tx_id:
                try:
                    tx = cancel_payment_request(db, user=user, transaction_id=pending_tx_id)
                    ctx.pop("pending_transaction_id", None)
                    return (
                        t_msg(lang, "cancelled", ref=tx.transaction_reference),
                        "CANCELLED",
                        None,
                        {"transaction_reference": tx.transaction_reference, "status": tx.status},
                    )
                except PaymentError as exc:
                    return str(exc), "IDLE", None, {}
            return t_msg(lang, "no_pending_cancel"), "IDLE", None, {}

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
                    t_msg(lang, "no_bills"),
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
            summary = f"{t_msg(lang, 'balances_header')}\n" + "\n".join(lines) + f"\n{t_msg(lang, 'balances_footer')}"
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
                return t_msg(lang, "no_transactions"), "IDLE", None, {"transactions": []}
            lines = [
                f"• {t.transaction_reference}: {to_money(t.amount)} {t.currency} ({t.category}) — {t.status}"
                for t in txs[:limit]
            ]
            return f"{t_msg(lang, 'transactions_header')}\n" + "\n".join(lines), "IDLE", None, {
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
                return t_msg(lang, "tx_not_found"), "IDLE", None, {}
            return (
                t_msg(
                    lang,
                    "tx_status",
                    ref=tx.transaction_reference,
                    amt=to_money(tx.amount),
                    ccy=tx.currency,
                    acct=tx.account_reference,
                    status=tx.status,
                ),
                "IDLE",
                None,
                {"transaction_reference": tx.transaction_reference, "status": tx.status},
            )

        # 6. GET_RECEIPT (supports receipt_number, institution/biller filter, or latest)
        if intent == "GET_RECEIPT":
            rcp_num = entities.get("receipt_number")
            inst_filter = entities.get("institution_name")
            cat_filter = entities.get("payment_category")
            stmt = select(Receipt).where(Receipt.user_id == user.id)
            if rcp_num:
                stmt = stmt.where(Receipt.receipt_number == rcp_num)
                rcp = db.execute(stmt).scalars().first()
            elif inst_filter or cat_filter:
                all_rcps = db.execute(stmt.order_by(Receipt.created_at.desc())).scalars().all()
                rcp = None
                for cand in all_rcps:
                    inst_obj = db.get(Institution, cand.institution_id)
                    tx_obj = db.get(PaymentTransaction, cand.transaction_id)
                    if inst_filter and inst_obj and inst_filter.lower().split()[0] in inst_obj.name.lower():
                        rcp = cand
                        break
                    if cat_filter and tx_obj and tx_obj.category == cat_filter:
                        rcp = cand
                        break
                if rcp is None and all_rcps:
                    rcp = all_rcps[0]
            else:
                rcp = db.execute(stmt.order_by(Receipt.created_at.desc())).scalars().first()
            if not rcp:
                return t_msg(lang, "no_receipt"), "IDLE", None, {}
            msg = t_msg(lang, "receipt_ready", rcp=rcp.receipt_number, amt=to_money(rcp.amount), ccy=rcp.currency)
            if rcp.utility_token:
                msg += t_msg(lang, "receipt_token", token=rcp.utility_token)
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
                return nlu.clarification_prompt or t_msg(lang, "reminder_ask"), "COLLECTING_SLOTS", None, {}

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
                recurrence_rule="monthly" if any(k in (entities.get("payment_date") or "") for k in ("month", "mwedzi", "nyanga")) else "once",
                auto_pay_authorized=False,
            )
            db.add(rem)
            db.flush()
            return (
                t_msg(lang, "reminder_scheduled", date=remind_at.strftime("%Y-%m-%d"), category=category.replace("_", " ")),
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
            "PAY_WIFI": "wifi_internet",
            "PAY_INSURANCE": "insurance",
            "PAY_BUSINESS_INVOICE": "business_invoice",
        }
        category = entities.get("payment_category") or category_map.get(intent)
        if not category and ctx.get("active_bill"):
            category = ctx["active_bill"]["category"]

        # Intelligent repeat-last-payment recall from transaction history
        if entities.get("repeat_last"):
            hist_stmt = select(PaymentTransaction).where(
                PaymentTransaction.user_id == user.id,
                PaymentTransaction.status == TransactionStatus.SUCCESSFUL.value,
            )
            if category:
                hist_stmt = hist_stmt.where(PaymentTransaction.category == category)
            prev_tx = db.execute(hist_stmt.order_by(PaymentTransaction.created_at.desc())).scalars().first()
            if prev_tx:
                inst_obj = db.get(Institution, prev_tx.institution_id)
                entities.setdefault("amount", str(to_money(prev_tx.amount)))
                entities.setdefault("currency", prev_tx.currency)
                entities.setdefault("account_reference", prev_tx.account_reference)
                if inst_obj:
                    entities.setdefault("institution_name", inst_obj.name)
                category = prev_tx.category

        lang = nlu.language
        # Multi-bill "pay all outstanding bills" or "pay fees for two children"
        if entities.get("batch_scope") == "multiple" and intent in ("PAY_FULL_AMOUNT", "PAY_SCHOOL_FEES"):
            bills = lookup_verified_bills(db, user_id=user.id, category=category)
            unpaid = [b for b in bills if b.amount_due > Decimal("0.00")]
            if not unpaid:
                return t_msg(lang, "batch_none"), "IDLE", None, {"bills": []}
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
                f"{t_msg(lang, 'batch_preparing', count=len(unpaid))}\n"
                + _format_payment_summary_text(tx, first.institution_name, lang)
            )
            return summary, "AWAITING_AUTHORIZATION", self._build_auth_payload(tx, first.institution_name), {
                "batch_count": len(unpaid)
            }

        # Check electricity missing meter/amount -> ask & validate meter explicitly when meter not provided
        if intent == "PAY_ELECTRICITY" and not entities.get("meter_number") and not entities.get("account_reference"):
            ctx["awaiting_slot"] = "meter_number"
            ctx["pending_intent"] = intent
            ctx["pending_entities"] = entities
            return (
                t_msg(lang, "ask_zesa_meter"),
                "COLLECTING_SLOTS",
                None,
                {"requires_validation": "electricity"},
            )

        # Lookup target verified bill
        acct_ref = (
            entities.get("student_number")
            or entities.get("property_account_number")
            or entities.get("meter_number")
            or entities.get("invoice_number")
            or entities.get("account_reference")
        )
        query_name = entities.get("student_name") or entities.get("municipality") or entities.get("institution_name")

        # Guided picker if user said "Pay Council" or "Pay School Fees" generically without choosing a council/school or account
        if intent == "PAY_COUNCIL_RATES" and not query_name and not acct_ref:
            ctx.pop("active_bill", None)
            councils = [
                c
                for c in list_biller_catalog(db, category="council_rates")
                if any(k in c["display_name"].lower() for k in ("harare", "bulawayo", "mutare", "bindura"))
            ]
            ctx["listed_category"] = "council_rates"
            ctx["awaiting_slot"] = "institution_choice"
            ctx["pending_intent"] = intent
            ctx["pending_entities"] = entities
            lines = "\n".join(f"• {c['display_name']} ({c['city']})" for c in councils)
            return (
                t_msg(lang, "choose_council", lines=lines),
                "COLLECTING_SLOTS",
                None,
                {"billers": councils},
            )

        if intent == "PAY_SCHOOL_FEES" and not query_name and not acct_ref:
            ctx.pop("active_bill", None)
            schools = [
                s
                for s in list_biller_catalog(db, category="school_fees")
                if any(k in s["display_name"].lower() for k in ("nust", "uz", "bindura", "msu", "arundel"))
            ]
            ctx["listed_category"] = "school_fees"
            ctx["awaiting_slot"] = "institution_choice"
            ctx["pending_intent"] = intent
            ctx["pending_entities"] = entities
            lines = "\n".join(f"• {s['display_name']}" for s in schools)
            return (
                t_msg(lang, "choose_school", lines=lines),
                "COLLECTING_SLOTS",
                None,
                {"billers": schools},
            )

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
                    f"{t_msg(lang, 'multi_account')}\n{options}",
                    "AWAITING_CLARIFICATION",
                    None,
                    {"options": [b.account_reference for b in bills]},
                )
            if bills:
                target_bill = bills[0]

        # Catalog fallback + real-time account/student/meter validation!
        if not target_bill and (query_name or category):
            catalog = list_biller_catalog(db, category=category)
            matched_cat = None
            if query_name:
                q_low = query_name.lower().replace(" (sandbox)", "")
                for item in catalog:
                    if q_low in item["display_name"].lower() or q_low in item["institution_name"].lower():
                        matched_cat = item
                        break
            elif category == "electricity" and catalog:
                matched_cat = catalog[0]

            if matched_cat:
                if not acct_ref:
                    ctx["awaiting_slot"] = "catalog_account_reference"
                    ctx["pending_intent"] = intent
                    ctx["pending_entities"] = {**entities, "institution_name": matched_cat["display_name"], "payment_category": matched_cat["category"]}
                    return (
                        t_msg(lang, "ask_catalog_account", inst=matched_cat["display_name"]),
                        "COLLECTING_SLOTS",
                        None,
                        {"biller": matched_cat},
                    )
                val = validate_biller_account(
                    db,
                    institution_id=matched_cat["institution_id"],
                    category=matched_cat["category"],
                    account_reference=acct_ref,
                    language=lang,
                )
                if not val["valid"]:
                    ctx["awaiting_slot"] = "catalog_account_reference"
                    ctx["pending_intent"] = intent
                    ctx["pending_entities"] = {**entities, "institution_name": matched_cat["display_name"], "payment_category": matched_cat["category"]}
                    return val["message"], "COLLECTING_SLOTS", None, {"biller": matched_cat}

                target_bill = VerifiedBillItem(
                    institution_id=matched_cat["institution_id"],
                    institution_name=matched_cat["institution_name"],
                    biller_id=matched_cat["biller_id"],
                    category=matched_cat["category"],
                    account_reference=val["account_reference"],
                    account_label=f"{matched_cat['display_name']} — {val['account_holder']} ({val['account_reference']})",
                    amount_due=to_money(entities["amount"]) if entities.get("amount") else to_money(val["balance"]),
                    currency=entities.get("currency", val["currency"]),
                    supports_partial=matched_cat["supports_partial"],
                )
                if not entities.get("amount"):
                    ctx["active_bill"] = {
                        "institution_id": target_bill.institution_id,
                        "institution_name": target_bill.institution_name,
                        "biller_id": target_bill.biller_id,
                        "category": target_bill.category,
                        "account_reference": target_bill.account_reference,
                        "amount_due": str(target_bill.amount_due),
                        "currency": target_bill.currency,
                        "outstanding_bill_id": None,
                    }
                    ctx["awaiting_slot"] = "amount"
                    ctx["pending_intent"] = intent
                    ctx["pending_entities"] = {**entities, "institution_name": matched_cat["display_name"], "account_reference": val["account_reference"]}
                    return f"{val['message']} {t_msg(lang, 'how_much_pay')}", "COLLECTING_SLOTS", None, {"validation": val}

        if not target_bill:
            ctx["awaiting_slot"] = "account_reference"
            ctx["pending_intent"] = intent
            ctx["pending_entities"] = entities
            return (
                t_msg(lang, "account_not_found"),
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
                t_msg(lang, "ask_amount", label=target_bill.account_label, due=target_bill.amount_due, ccy=target_bill.currency),
                "COLLECTING_SLOTS",
                None,
                {},
            )

        if pay_amount <= Decimal("0.00"):
            return (
                t_msg(lang, "zero_balance", label=target_bill.account_label, ccy=target_bill.currency),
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
