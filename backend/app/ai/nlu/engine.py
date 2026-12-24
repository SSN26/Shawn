"""Proprietary Shawn NLU Engine combining trained Scikit-learn ensemble + domain rules."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from app.ai.nlu.entity_extractor import detect_language, extract_entities
from app.ai.nlu.spoken_normalizer import is_spoken_negative, normalize_spoken_text
from app.core.config import SHAWN_ROOT, get_settings


INTENT_REQUIRED_SLOTS: dict[str, list[str]] = {
    "PAY_SCHOOL_FEES": ["student_or_institution"],
    "PAY_COUNCIL_RATES": ["municipality_or_property"],
    "PAY_ELECTRICITY": ["meter_number", "amount"],
    "PAY_WATER": ["account_or_institution"],
    "PAY_BUSINESS_INVOICE": ["invoice_or_institution"],
    "PAY_PARTIAL_AMOUNT": ["amount", "payment_category_or_active_bill"],
    "SCHEDULE_REMINDER": ["payment_category", "payment_date"],
}


LOCALIZED_CLARIFICATIONS: dict[str, dict[str, str]] = {
    "en": {
        "ambiguous": "I want to make sure I help you accurately. Could you clarify whether you want to check a balance, pay a bill, view transactions, or set a reminder?",
        "meter_number": "Please provide your electricity meter number (for example, 14253647586).",
        "amount": "How much would you like to pay, and in which currency (USD or ZiG)?",
        "student_or_institution": "Which student or school would you like to pay fees for?",
        "municipality_or_property": "Which city council or property account number would you like to pay?",
        "account_or_institution": "Which water account number or utility provider should I check?",
        "invoice_or_institution": "Which business or invoice number (e.g. INV-2026-881) would you like to pay?",
        "payment_category_or_active_bill": "Which bill or institution should this partial payment go towards?",
        "payment_category": "Which bill should I remind you about (school fees, council rates, electricity, or water)?",
        "payment_date": "When should I remind you (for example, next month or 2027-01-15)?",
    },
    "sn": {
        "ambiguous": "Ndinoda kuve nechokwadi chekuti ndabatsira nemazvo. Munoda kutarisa chikwereti, kubhadhara bhiri, kuona mabhadharo, kana kuisa yeuchidzo here?",
        "meter_number": "Ndapota ipai nhamba yemita yenyu yemagetsi (semuenzaniso 14253647586).",
        "amount": "Munoda kubhadhara marii, uye mumari ipi (USD kana ZiG)?",
        "student_or_institution": "Ndeupi mwana kana chikoro chamunoda kubhadharira mari yechikoro?",
        "municipality_or_property": "Ndeipi kanzuru kana nhamba yeakaunti yemusha yamunoda kubhadhara?",
        "account_or_institution": "Ndeipi nhamba yeakaunti yemvura yamunoda kubhadhara?",
        "invoice_or_institution": "Ndeipi kambani kana nhamba yeinivoisi yamunoda kubhadhara?",
        "payment_category_or_active_bill": "Mari iyi inofanira kuenda kubhiri ripi?",
        "payment_category": "Ndikuyeuchidzei nezvebhiri ripi (mari yechikoro, kanzuru, magetsi, kana mvura)?",
        "payment_date": "Ndikuyeuchidzei rini (semuenzaniso mwedzi unouya kana 2027-01-15)?",
    },
    "nd": {
        "ambiguous": "Ngifuna ukuqiniseka ukuthi ngikusiza ngendlela efaneleyo. Ufuna ukuhlola ibhalansi, ukubhadala ibhili, ukubona umlando, noma ukufaka isikhumbuzo?",
        "meter_number": "Sicela unikeze inombolo yemitha yakho kagesi (isibonelo 14253647586).",
        "amount": "Ufuna ukubhadala malini, njalo ngayiphi imali (USD noma ZiG)?",
        "student_or_institution": "Ngumuphi umntwana noma isikolo ofuna ukusibhadalela imali yesikolo?",
        "municipality_or_property": "Yiliphi ikhansili noma inombolo ye-akhawunti yendlu ofuna ukuyibhadala?",
        "account_or_institution": "Yiyiphi inombolo ye-akhawunti yamanzi ofuna ukuyibhadala?",
        "invoice_or_institution": "Yiliphi ibhizinisi noma inombolo ye-invoyisi ofuna ukuyibhadala?",
        "payment_category_or_active_bill": "Le mali kumele iye kuliphi ibhili?",
        "payment_category": "Ngikukhumbuze ngaliphi ibhili (imali yesikolo, ikhansili, ugesi, noma amanzi)?",
        "payment_date": "Ngikukhumbuze nini (isibonelo ngenyanga ezayo noma 2027-01-15)?",
    },
    "sw": {
        "ambiguous": "Ninataka kuhakikisha ninakusaidia ipasavyo. Tafadhali fafanua kama unataka kuangalia salio, kulipa bili, kuona miamala, au kuweka ukumbusho.",
        "meter_number": "Tafadhali weka nambari yako ya mita ya umeme (kwa mfano 14253647586).",
        "amount": "Ungependa kulipa kiasi gani, na kwa sarafu ipi (USD au ZiG)?",
        "student_or_institution": "Ni mwanafunzi au shule ipi unayotaka kulipia ada?",
        "municipality_or_property": "Ni baraza la mji au nambari ya akaunti ya mali ipi unayotaka kulipa?",
        "account_or_institution": "Ni nambari ya akaunti ya maji ipi niikague?",
        "invoice_or_institution": "Ni biashara au nambari ya ankara ipi (mfano INV-2026-881) unayotaka kulipa?",
        "payment_category_or_active_bill": "Malipo haya ya sehemu yaende kwa bili au taasisi ipi?",
        "payment_category": "Nikukumbushe kuhusu bili ipi (ada ya shule, kodi ya baraza, umeme, au maji)?",
        "payment_date": "Nikukumbushe lini (kwa mfano mwezi ujao au 2027-01-15)?",
    },
    "fr": {
        "ambiguous": "Je veux m'assurer de bien vous aider. Précisez si vous souhaitez vérifier un solde, payer une facture, voir vos transactions ou définir un rappel.",
        "meter_number": "Veuillez fournir votre numéro de compteur électrique (par exemple 14253647586).",
        "amount": "Combien souhaitez-vous payer, et dans quelle devise (USD ou ZiG) ?",
        "student_or_institution": "Pour quel étudiant ou quelle école souhaitez-vous payer les frais ?",
        "municipality_or_property": "Quelle municipalité ou quel numéro de compte souhaitez-vous payer ?",
        "account_or_institution": "Quel numéro de compte d'eau dois-je vérifier ?",
        "invoice_or_institution": "Quelle entreprise ou quel numéro de facture (ex. INV-2026-881) souhaitez-vous payer ?",
        "payment_category_or_active_bill": "À quelle facture ou institution ce paiement partiel est-il destiné ?",
        "payment_category": "Pour quelle facture dois-je vous rappeler (frais scolaires, taxes municipales, électricité ou eau) ?",
        "payment_date": "Quand dois-je vous le rappeler (par exemple le mois prochain ou 2027-01-15) ?",
    },
    "pt": {
        "ambiguous": "Quero garantir que o ajudo corretamente. Pode esclarecer se deseja verificar saldo, pagar uma conta, ver transações ou definir um lembrete?",
        "meter_number": "Por favor, informe o número do seu contador de eletricidade (por exemplo 14253647586).",
        "amount": "Quanto gostaria de pagar e em que moeda (USD ou ZiG)?",
        "student_or_institution": "Para qual aluno ou escola gostaria de pagar as propinas?",
        "municipality_or_property": "Qual câmara municipal ou número de conta gostaria de pagar?",
        "account_or_institution": "Qual número de conta de água devo verificar?",
        "invoice_or_institution": "Qual empresa ou número de fatura (ex. INV-2026-881) deseja pagar?",
        "payment_category_or_active_bill": "A que conta ou instituição se destina este pagamento parcial?",
        "payment_category": "Sobre qual conta devo lembrá-lo (propinas escolares, taxas municipais, eletricidade ou água)?",
        "payment_date": "Quando devo lembrá-lo (por exemplo no próximo mês ou 2027-01-15)?",
    },
    "de": {
        "ambiguous": "Ich möchte Ihnen genau helfen. Bitte geben Sie an, ob Sie einen Kontostand prüfen, eine Rechnung bezahlen, Transaktionen ansehen oder eine Erinnerung setzen möchten.",
        "meter_number": "Bitte geben Sie Ihre Stromzählernummer an (zum Beispiel 14253647586).",
        "amount": "Wie viel möchten Sie bezahlen und in welcher Währung (USD oder ZiG)?",
        "student_or_institution": "Für welchen Schüler oder welche Schule möchten Sie die Gebühren bezahlen?",
        "municipality_or_property": "Welche Stadtverwaltung oder Kontonummer möchten Sie bezahlen?",
        "account_or_institution": "Welche Wasserkontonummer soll ich prüfen?",
        "invoice_or_institution": "Welches Unternehmen oder welche Rechnungsnummer (z. B. INV-2026-881) möchten Sie bezahlen?",
        "payment_category_or_active_bill": "Für welche Rechnung oder Institution ist diese Teilzahlung bestimmt?",
        "payment_category": "An welche Rechnung soll ich Sie erinnern (Schulgebühren, Gemeindegebühren, Strom oder Wasser)?",
        "payment_date": "Wann soll ich Sie erinnern (z. B. nächsten Monat oder 2027-01-15)?",
    },
}


@dataclass
class NLUResult:
    intent: str
    confidence: float
    secondary_intent: str
    secondary_confidence: float
    language: str
    entities: dict[str, Any]
    is_ambiguous: bool
    needs_human_review: bool
    missing_slots: list[str]
    clarification_prompt: str | None
    model_version: str


class ShawnNLUEngine:
    """Self-hosted multilingual NLU engine using Shawn's trained ensemble artifact."""

    def __init__(self, registry_dir: Path | None = None) -> None:
        settings = get_settings()
        self.registry_dir = registry_dir or Path(settings.ai_model_dir)
        self.confidence_threshold = settings.ai_confidence_threshold
        self._bundle: dict[str, Any] | None = None

    def _ensure_loaded(self) -> dict[str, Any]:
        if self._bundle is not None:
            return self._bundle
        active_file = self.registry_dir / "active_model.json"
        if not active_file.exists():
            if str(SHAWN_ROOT) not in sys.path:
                sys.path.insert(0, str(SHAWN_ROOT))
            from ml.pipelines.train_intent_model import train_and_register

            train_and_register(registry_dir=self.registry_dir)

        active_meta = json.loads(active_file.read_text(encoding="utf-8"))
        artifact_path = Path(active_meta["artifact_path"])
        if not artifact_path.exists():
            artifact_path = self.registry_dir / active_meta["active_version"] / "intent_ensemble.joblib"
        self._bundle = joblib.load(artifact_path)
        return self._bundle

    def reload(self) -> str:
        self._bundle = None
        bundle = self._ensure_loaded()
        return str(bundle["version_tag"])

    def understand(
        self,
        text: str,
        *,
        preferred_language: str = "en",
        active_context: dict[str, Any] | None = None,
        known_students: list[str] | None = None,
        known_institutions: list[str] | None = None,
    ) -> NLUResult:
        bundle = self._ensure_loaded()
        cleaned = normalize_spoken_text(text)
        language = detect_language(cleaned, default=preferred_language or "en")
        entities = extract_entities(
            cleaned,
            known_students=known_students,
            known_institutions=known_institutions,
        )

        classes = bundle["classes"]
        p1 = bundle["primary_model"].predict_proba([cleaned])[0]
        p2 = bundle["secondary_model"].predict_proba([cleaned])[0]
        probs = bundle["weights"]["primary"] * p1 + bundle["weights"]["secondary"] * p2

        ranked = np.argsort(probs)[::-1]
        top_idx, second_idx = int(ranked[0]), int(ranked[1])
        intent = str(classes[top_idx])
        confidence = float(probs[top_idx])
        secondary_intent = str(classes[second_idx])
        secondary_confidence = float(probs[second_idx])

        # Contextual disambiguation when user answers a follow-up (e.g., "Pay 50 dollars")
        ctx = active_context or {}
        if ctx.get("active_bill") and "amount" in entities and intent in {"PAY_PARTIAL_AMOUNT", "PAY_FULL_AMOUNT", "PAY_COUNCIL_RATES", "PAY_SCHOOL_FEES"}:
            if "payment_category" not in entities and ctx["active_bill"].get("category"):
                entities["payment_category"] = ctx["active_bill"]["category"]

        # Guard against initiating a payment when user clearly asked a balance/list/reminder inquiry without a pay/buy verb
        low_text = cleaned.lower()
        has_list_cue = any(k in low_text for k in (
            "list ", "which ", "what bills can", "supported", "pick a ",
            "orodhesha", "lister", "quelles ", "listar", "quais ", "auflisten", "welche ",
            "zvikoro zvose", "makanzuru ose", "makambani", "izikolo ezikhona", "amakhansili", "izinkampani",
        ))
        has_reminder_view_cue = any(k in low_text for k in (
            "my reminders", "scheduled reminders", "what reminders",
            "vikumbusho vyangu", "mes rappels", "meus lembretes", "meine erinnerungen", "zahlungs-erinnerungen", "zahlungserinnerungen",
            "mayeuchidzo angu", "mareminders", "izikhumbuzo zami",
        ))
        has_inquiry_cue = any(
            k in low_text
            for k in (
                "check ", "how much", "what is my", "what do i owe", "show ", "list ",
                "angalia", "kiasi gani", "ninadaiwa", "nionyeshe", "onyesha",
                "vérifier", "verifier", "combien", "afficher", "voir ",
                "verificar", "quanto", "mostrar",
                "prüfen", "pruefen", "wie viel", "anzeigen", "zeige",
                "tarisa", "checka", "ndiratidze", "ratidza", "ndiudze", "ndinokwereta", "yakawanda sei", "marii",
                "hlola", "ngikhombise", "ngibonise", "bonisa", "ngitshela", "ngikweleda", "malini", "yimalini",
            )
        )
        has_pay_verb = any(
            k in low_text
            for k in (
                "pay ", "buy ", "purchase", "settle", "clear ",
                "lipa ", "kulipa", "nunua", "kununua",
                "payer", "acheter", "régler", "regler",
                "pagar", "comprar", "liquidar",
                "bezahlen", "zahlen", "kaufen", "begleichen",
                "bhadhara", "ndibhadharire", "tenga", "nditengere", "isa ",
                "bhadala", "ngibhadalele", "thenga", "ngithengele", "faka ",
            )
        )
        has_receipt_cue = any(k in low_text for k in ("receipt", "risiti", "irisithi", "reçu", "recu", "recibo", "quittung", "beleg", "proof of payment", "humbowo", "ubufakazi"))
        has_history_cue = any(k in low_text for k in ("transactions", "payment history", "what did i pay", "miamala", "historia", "historique", "transações", "transacoes", "histórico", "zahlungsverlauf", "transaktionen", "mabhadharo", "nhoroondo", "umlando"))
        if has_receipt_cue and not has_pay_verb:
            intent = "GET_RECEIPT"
            confidence = max(confidence, 0.80)
        elif has_history_cue and not has_pay_verb:
            intent = "VIEW_TRANSACTIONS"
            confidence = max(confidence, 0.80)
        elif has_list_cue and not has_pay_verb:
            intent = "LIST_BILLERS"
            confidence = max(confidence, 0.78)
        elif has_reminder_view_cue and not has_pay_verb:
            intent = "VIEW_REMINDERS"
            confidence = max(confidence, 0.78)
        elif is_spoken_negative(cleaned):
            intent = "CANCEL_PAYMENT_REQUEST"
            confidence = max(confidence, 0.86)
        elif has_inquiry_cue and not has_pay_verb and intent.startswith("PAY_"):
            if any(k in low_text for k in ("all ", "bills", "zote", "toutes", "todas", "alle ", "ose", "mabhiri", "zvikwereti", "wonke", "zonke", "amabhili", "izikwelede")):
                intent = "VIEW_OUTSTANDING_BILLS"
            else:
                intent = "CHECK_BALANCE"
            confidence = max(confidence, 0.74)

        # Direct entity disambiguation for WiFi & Insurance names when classifier leans generic
        if has_pay_verb or entities.get("amount"):
            if entities.get("payment_category") == "wifi_internet" and intent not in ("CHECK_BALANCE", "VIEW_TRANSACTIONS", "GET_RECEIPT", "SCHEDULE_REMINDER"):
                intent = "PAY_WIFI"
                confidence = max(confidence, 0.78)
            elif entities.get("payment_category") == "insurance" and intent not in ("CHECK_BALANCE", "VIEW_TRANSACTIONS", "GET_RECEIPT", "SCHEDULE_REMINDER"):
                intent = "PAY_INSURANCE"
                confidence = max(confidence, 0.78)

        # Short single-word institution/follow-up replies when awaiting a slot
        if ctx.get("awaiting_slot"):
            if "institution_name" in entities or "municipality" in entities:
                confidence = max(confidence, 0.85)
                is_ambiguous = False
            elif "account_reference" in entities or "student_number" in entities or "property_account_number" in entities or "meter_number" in entities or "amount" in entities:
                confidence = max(confidence, 0.85)
                is_ambiguous = False

        # Standalone numeric reply when following up on an active bill or awaiting amount
        if "amount" not in entities and (ctx.get("awaiting_slot") == "amount" or ctx.get("active_bill")):
            import re
            from decimal import Decimal, InvalidOperation

            num_only = re.fullmatch(r"\$?\s*(\d+(?:[.,]\d{1,2})?)", cleaned)
            if num_only:
                try:
                    val = Decimal(num_only.group(1).replace(",", ""))
                    if val > 0:
                        entities["amount"] = str(val.quantize(Decimal("0.01")))
                except InvalidOperation:
                    pass

        # Deterministic slot & ambiguity checks
        threshold = float(bundle.get("confidence_threshold", self.confidence_threshold))
        is_ambiguous = confidence < get_settings().ai_clarification_threshold or (confidence - secondary_confidence < 0.08 and confidence < 0.55)
        needs_human_review = confidence < threshold

        missing_slots = self._compute_missing_slots(intent, entities, ctx)
        clarification_prompt = None
        lang_msgs = LOCALIZED_CLARIFICATIONS.get(language, LOCALIZED_CLARIFICATIONS["en"])
        if is_ambiguous and not entities:
            clarification_prompt = lang_msgs["ambiguous"]
        elif missing_slots:
            clarification_prompt = lang_msgs.get(missing_slots[0], lang_msgs["ambiguous"])

        return NLUResult(
            intent=intent,
            confidence=round(confidence, 4),
            secondary_intent=secondary_intent,
            secondary_confidence=round(secondary_confidence, 4),
            language=language,
            entities=entities,
            is_ambiguous=is_ambiguous,
            needs_human_review=needs_human_review,
            missing_slots=missing_slots,
            clarification_prompt=clarification_prompt,
            model_version=str(bundle["version_tag"]),
        )

    @staticmethod
    def _compute_missing_slots(intent: str, entities: dict[str, Any], ctx: dict[str, Any]) -> list[str]:
        missing: list[str] = []
        if intent == "PAY_ELECTRICITY":
            if not entities.get("meter_number") and not ctx.get("default_meter_number"):
                missing.append("meter_number")
            if not entities.get("amount"):
                missing.append("amount")
        elif intent == "PAY_PARTIAL_AMOUNT":
            if not entities.get("amount"):
                missing.append("amount")
            if not (entities.get("payment_category") or entities.get("institution_name") or ctx.get("active_bill")):
                missing.append("payment_category_or_active_bill")
        elif intent == "SCHEDULE_REMINDER":
            if not (entities.get("payment_category") or entities.get("institution_name")):
                missing.append("payment_category")
            if not entities.get("payment_date"):
                missing.append("payment_date")
        return missing


nlu_engine = ShawnNLUEngine()
