"""Multilingual (English, Shona, Ndebele) entity extraction and language identification."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any


ENGLISH_MARKERS = {
    "check", "pay", "show", "balance", "rates", "school", "fees", "electricity",
    "water", "receipt", "transactions", "remind", "reminders", "cancel", "invoice",
    "outstanding", "bills", "dollars", "worth", "please", "much", "owe", "my",
    "list", "schools", "councils", "wifi", "insurance", "which", "what",
}

SHONA_MARKERS = {
    "mari", "yechikoro", "mwana", "vana", "kanzuru", "makanzuru", "yekanzuru", "dzekanzuru", "wekanzuru",
    "mutero", "marates", "magetsi", "mvura", "yemvura", "remvura", "bhadhara", "kubhadhara",
    "ndibhadharirewo", "ndibhadharire", "ndinoda", "ndiratidze", "ratidza", "tarisa",
    "risiti", "yeuchidzo", "mayeuchidzo", "ndiyeuchidze", "mwedzi", "unouya", "chikwereti", "zvikwereti",
    "madhora", "emadhora", "yemadhora", "nemadhora", "mabhiri", "bhiri", "kanzura",
    "chidimbu", "chikamu", "izvozvi", "yese", "zvose", "chose", "ose", "ndipe", "ndipewo",
    "tenga", "kutenga", "nditengerewo", "pamita", "akaunti", "kuchikoro", "zvikoro", "fizi",
    "ndinokwereta", "ndiudze", "yakawanda", "marii", "yasara", "akasara", "rakapfuura",
    "mangwana", "svondo", "inivoisi", "mutengesi", "kubhanga", "chete", "inishuwarenzi",
}

NDEBELE_MARKERS = {
    "imali", "imbadalo", "yesikolo", "esikolweni", "isikolo", "izikolo", "umntwana", "abantwana",
    "ikhansili", "amakhansili", "yekhansili", "ekhansilini", "kumasipala", "imithelo", "emithelweni",
    "ugesi", "kagesi", "amanzi", "yamanzi", "lamanzi", "bhadala", "ukubhadala",
    "ngibhadalele", "ngifuna", "ngicela", "ngikhombise", "ngibonise", "khombisa",
    "bonisa", "hlola", "irisithi", "ngiphe", "ngikhumbuze", "isikhumbuzo", "izikhumbuzo", "nyanga",
    "ngenyanga", "ezayo", "izikwelede", "isikwelede", "amadola", "wamadola", "yamadola",
    "ngamadola", "amabhili", "ibhili", "khansela", "yekela", "ingxenye", "enxenyeni",
    "khathesi", "konke", "wonke", "zonke", "sonke", "amafizi", "ngikweleda", "malini",
    "yimalini", "thenga", "ukuthenga", "ngithengele", "kumitha", "itokheni", "eseleyo",
    "asele", "kuphela", "kusasa", "ngeviki", "elizayo", "umlando", "ngebhanga",
    "umthengisi", "kuphumelele", "isifikile", "ngitshela",
}

SWAHILI_MARKERS = {
    "angalia", "salio", "ada", "shule", "mtoto", "watoto", "baraza", "jiji", "manispaa",
    "kodi", "umeme", "maji", "lipa", "kulipa", "nunua", "kununua", "nikumbushe", "ukumbusho",
    "vikumbusho", "risiti", "miamala", "historia", "malipo", "dola", "kiasi", "gani",
    "orodhesha", "ghairi", "bima", "bili", "zote", "ninadaiwa", "mwezi", "ujao", "kesho",
}

FRENCH_MARKERS = {
    "vérifier", "verifier", "solde", "frais", "scolaires", "scolarité", "enfant", "école", "ecole",
    "conseil", "mairie", "municipalité", "municipalite", "taxes", "électricité", "electricite",
    "eau", "facture", "factures", "payer", "acheter", "combien", "rappel", "rappels", "demain",
    "mois", "prochain", "reçu", "recu", "transactions", "historique", "annuler", "assurance",
    "impayées", "impayees", "jeton", "compteur", "montant", "statut", "lister", "afficher",
}

PORTUGUESE_MARKERS = {
    "verificar", "saldo", "propinas", "escolares", "escola", "filho", "câmara", "camara",
    "município", "municipio", "conselho", "taxas", "impostos", "eletricidade", "energia",
    "água", "agua", "conta", "contas", "fatura", "faturas", "pagar", "comprar", "quanto",
    "lembrete", "lembretes", "lembre", "amanhã", "amanha", "próximo", "proximo", "mês", "mes",
    "recibo", "transações", "transacoes", "histórico", "historico", "cancelar", "seguro",
    "pendentes", "contador", "valor", "listar", "mostrar", "dólares", "dolares",
}

GERMAN_MARKERS = {
    "prüfen", "pruefen", "kontostand", "schulgebühren", "schulgebuehren", "schulgeld", "kind",
    "schule", "stadtverwaltung", "gemeinde", "gemeindegebühren", "grundsteuer", "strom",
    "wasser", "rechnung", "rechnungen", "bezahlen", "kaufen", "erinnere", "erinnerung",
    "erinnerungen", "morgen", "monat", "quittung", "beleg", "transaktionen", "zahlungsverlauf",
    "abbrechen", "stornieren", "versicherung", "zähler", "zaehler", "betrag", "auflisten", "anzeigen",
}

MUNICIPALITIES = [
    "Harare",
    "Bulawayo",
    "Mutare",
    "Bindura",
    "Gweru",
    "Chitungwiza",
    "Victoria Falls",
    "Masvingo",
    "Kwekwe",
]

KNOWN_INSTITUTIONS = [
    # Universities & Schools
    ("NUST (National University of Science & Technology)", "school_fees", ["nust", "national university of science"]),
    ("UZ (University of Zimbabwe)", "school_fees", ["university of zimbabwe", " uz ", "uz "]),
    ("Bindura University (BUSE)", "school_fees", ["bindura university", "buse"]),
    ("MSU (Midlands State University)", "school_fees", ["msu", "midlands state"]),
    ("St. George's College", "school_fees", ["st. george", "st george", "st georges"]),
    ("Arundel School", "school_fees", ["arundel"]),
    ("Prince Edward School", "school_fees", ["prince edward"]),
    ("Dominican Convent High School", "school_fees", ["dominican", "convent"]),
    ("Falcon College", "school_fees", ["falcon"]),
    ("Chisipite Senior School", "school_fees", ["chisipite"]),
    ("Hellenic Academy", "school_fees", ["hellenic"]),
    ("Gateway High School", "school_fees", ["gateway"]),
    # Councils
    ("Harare City Council", "council_rates", ["harare city council", "harare council", "kanzuru yeharare", "ikhansili yeharare"]),
    ("Bulawayo City Council", "council_rates", ["bulawayo city council", "bulawayo council"]),
    ("Mutare City Council", "council_rates", ["mutare city council", "mutare council"]),
    ("Bindura Municipality", "council_rates", ["bindura municipality", "bindura council", "bindura town"]),
    ("Gweru City Council", "council_rates", ["gweru city council", "gweru council"]),
    ("Chitungwiza Municipality", "council_rates", ["chitungwiza municipality", "chitungwiza council"]),
    ("Victoria Falls City Council", "council_rates", ["victoria falls council", "victoria falls city council"]),
    ("Masvingo City Council", "council_rates", ["masvingo city council", "masvingo council"]),
    # WiFi / Internet
    ("TelOne Fibre & WiFi", "wifi_internet", ["telone", "tel one", "tel-one"]),
    ("Liquid Home WiFi", "wifi_internet", ["liquid", "lquis", "liquid home", "liquid telecom"]),
    ("ZOL Zimbabwe Fibre", "wifi_internet", ["zol"]),
    # Insurance
    ("CIMAS Medical Aid", "insurance", ["cimas"]),
    ("Moonlight Funeral Assurance", "insurance", ["moonlight"]),
    ("Nyaradzo Life & Funeral", "insurance", ["nyaradzo", "nyarazdo"]),
    ("Doves Funeral Services", "insurance", ["doves"]),
    # Utilities & Business
    ("ZETDC (ZESA)", "electricity", ["zesa", "zetdc", "izesa", "magetsi", "ugesi"]),
    ("Harare Water", "water", ["harare water"]),
    ("TechServe Solutions", "business_invoice", ["techserve", "tech serve"]),
    ("ZimNet Fiber", "business_invoice", ["zimnet", "zim net"]),
]

PAYMENT_METHOD_MAP = {
    "ecocash": ["ecocash", "eco cash"],
    "onemoney": ["onemoney", "one money"],
    "innbucks": ["innbucks", "inn bucks"],
    "paynow": ["paynow", "pay now"],
    "zimswitch": ["zimswitch", "zim switch", "bank transfer", "kubhanga", "ngebhanga", "bank", "card", "swipe"],
}


def detect_language(text: str, default: str = "en") -> str:
    """Identify EN/SN/ND/SW/FR/PT/DE, respecting default on neutral inputs."""
    tokens = set(re.findall(r"[a-zA-ZÀ-ÿ']+", text.lower()))
    scores = {
        "sn": len(tokens & SHONA_MARKERS),
        "nd": len(tokens & NDEBELE_MARKERS),
        "sw": len(tokens & SWAHILI_MARKERS),
        "fr": len(tokens & FRENCH_MARKERS),
        "pt": len(tokens & PORTUGUESE_MARKERS),
        "de": len(tokens & GERMAN_MARKERS),
        "en": len(tokens & ENGLISH_MARKERS),
    }
    best_lang, best_hits = max(scores.items(), key=lambda kv: kv[1])
    if best_hits >= 1:
        # Tie-break prefers non-English explicit marker hits or current default
        if best_lang == "en":
            for cand in ("sn", "nd", "sw", "fr", "pt", "de"):
                if scores[cand] == best_hits:
                    return cand
        return best_lang
    return default if default in ("en", "sn", "nd", "sw", "fr", "pt", "de") else "en"


def extract_entities(
    text: str,
    *,
    known_students: list[str] | None = None,
    known_institutions: list[str] | None = None,
) -> dict[str, Any]:
    """Extract structured payment entities across English, Shona, and Ndebele."""
    entities: dict[str, Any] = {}
    lowered = text.lower()

    # 1. Currency detection
    if re.search(r"\b(?:zig|zwg|zimbabwe\s+gold|bond)\b", lowered):
        entities["currency"] = "ZiG"
    elif re.search(r"\b(?:zar|rands?|marandi)\b", lowered):
        entities["currency"] = "ZAR"
    elif "$" in text or re.search(
        r"\b(?:usd|us\$|dollars?|dola|dolares|dólares|[eywn]?a?madhora|[wnya]?amadola)\b", lowered
    ):
        entities["currency"] = "USD"

    # 2. Monetary amount extraction
    amount_patterns = [
        r"\$\s*(\d+(?:[.,]\d{1,2})?)",
        r"(\d+(?:[.,]\d{1,2})?)\s*(?:usd|zig|zwg|zar|dollars?|dola|dolares|dólares|euros?|[eywn]?a?madhora|[wnya]?amadola(?:\s+angu)?|rands?)\b",
        r"(?:pay|worth|of|towards|lipa|nunua|payer|acheter|pagar|comprar|bezahlen|kaufen|bhadhara|bhadala|isa|faka|tenga|thenga|[eywn]?a?madhora|[wnya]?amadola(?:\s+angu)?)\s+(?:u-)?\$?(\d+(?:[.,]\d{1,2})?)\b",
    ]
    for pattern in amount_patterns:
        m = re.search(pattern, lowered)
        if m:
            raw_num = m.group(1).replace(",", "")
            try:
                dec = Decimal(raw_num)
                if dec > 0:
                    entities["amount"] = str(dec.quantize(Decimal("0.01")))
                    break
            except InvalidOperation:
                pass

    # 3. References (transactions, receipts, invoices, WiFi, Insurance policies)
    tx_ref = re.search(r"\b(SHN-\d{8}-[A-Z0-9]+|SHN-[A-Z0-9]+)\b", text, re.IGNORECASE)
    if tx_ref:
        entities["transaction_reference"] = tx_ref.group(1).upper()
    rcp_ref = re.search(r"\b(RCP-[A-Z0-9-]+)\b", text, re.IGNORECASE)
    if rcp_ref:
        entities["receipt_number"] = rcp_ref.group(1).upper()
    inv_ref = re.search(r"\b(INV-[A-Z0-9-]+)\b", text, re.IGNORECASE)
    if inv_ref:
        entities["invoice_number"] = inv_ref.group(1).upper()
    policy_or_wifi = re.search(r"\b((?:TEL|LIQ|ZOL|CIM|MNL|NYR|DOV)-[A-Z0-9-]+)\b", text, re.IGNORECASE)
    if policy_or_wifi:
        entities["account_reference"] = policy_or_wifi.group(1).upper()

    # 4. Student number & property account & meter number
    stu_num = re.search(r"\b((?:STU|SG|AR|ARND|PE|NUST|UZ|BUSE|MSU|DCH|FLC|CSS|HEL|GTH)-[A-Z0-9-]+|[NRBM]\d{5,8}[A-Z]?)\b", text, re.IGNORECASE)
    if stu_num:
        entities["student_number"] = stu_num.group(1).upper()

    prop_acct = re.search(r"\b((?:HCC|BCC|MCC|BND|GCC|CHIT|VFCC|MVCC|PROP)-[A-Z0-9-]+)\b", text, re.IGNORECASE)
    if prop_acct:
        entities["property_account_number"] = prop_acct.group(1).upper()
    else:
        stand_m = re.search(r"\bstand\s+(?:number\s+)?(\d{3,8})\b", lowered)
        if stand_m:
            entities["property_account_number"] = f"STAND-{stand_m.group(1)}"

    # Exact short token match for "UZ" since "uz" is 2 letters
    if "institution_name" not in entities and re.search(r"\buz\b", lowered):
        entities["institution_name"] = "UZ (University of Zimbabwe)"
        entities.setdefault("payment_category", "school_fees")

    meter_m = re.search(r"\b((?:MTR|WTR)-[A-Z0-9-]+|\d{11})\b", text, re.IGNORECASE)
    if meter_m:
        entities["meter_number"] = meter_m.group(1).upper()

    # 5. Municipality detection
    for city in MUNICIPALITIES:
        if city.lower() in lowered:
            entities["municipality"] = city
            break

    # 6. Institution name & category inference
    for inst_name, category, aliases in KNOWN_INSTITUTIONS:
        if any(alias in lowered for alias in aliases):
            entities["institution_name"] = inst_name
            entities.setdefault("payment_category", category)
            break

    if "institution_name" not in entities and known_institutions:
        for inst in known_institutions:
            clean_inst = inst.replace(" (Sandbox)", "").strip()
            if clean_inst.lower() in lowered:
                entities["institution_name"] = clean_inst
                break

    # 7. Payment category explicit lexical clues (EN/SN/ND/SW/FR/PT/DE)
    if "payment_category" not in entities:
        if any(k in lowered for k in ["school", "tuition", "levy", "shule", "ada ", "école", "ecole", "scolaire", "escola", "propina", "schule", "schulgeld", "schulgeb", "yechikoro", "kuchikoro", "chikoro", "zvikoro", "yesikolo", "esikolweni", "isikolo", "izikolo", "fizi", "amafizi"]):
            entities["payment_category"] = "school_fees"
        elif any(k in lowered for k in ["rate", "council", "municipality", "baraza", "manispaa", "kodi ya", "mairie", "conseil", "municipalit", "câmara", "camara", "município", "municipio", "stadtverwaltung", "gemeinde", "grundsteuer", "kanzuru", "makanzuru", "mutero", "marates", "ikhansili", "amakhansili", "ekhansilini", "imithelo", "emithelweni", "irayithi", "masipala"]):
            entities["payment_category"] = "council_rates"
        elif any(k in lowered for k in ["wifi", "wi-fi", "internet", "fibre", "fiber", "wlan", "glasfaser", "intaneti", "telone", "liquid", "lquis", "zol"]):
            entities["payment_category"] = "wifi_internet"
        elif any(k in lowered for k in ["insurance", "policy", "medical aid", "funeral", "bima", "assurance", "police", "seguro", "apólice", "versicherung", "cimas", "moonlight", "nyaradzo", "nyarazdo", "doves", "inishuwarenzi"]):
            entities["payment_category"] = "insurance"
        elif any(k in lowered for k in ["electric", "zesa", "zetdc", "power", "umeme", "électricité", "electricite", "courant", "eletricidade", "energia", "strom", "magetsi", "ugesi", "kagesi", "token", "itokheni", "jeton"]):
            entities["payment_category"] = "electricity"
        elif any(k in lowered for k in ["water", "maji", "eau", "água", "agua", "wasser", "mvura", "amanzi"]):
            entities["payment_category"] = "water"
        elif any(k in lowered for k in ["invoice", "supplier", "merchant", "vendor", "business", "ankara", "facture", "fatura", "rechnung", "inivoisi", "invoyisi", "bhizimisi", "bhizinisi"]):
            entities["payment_category"] = "business_invoice"

    # 8. Student name matching
    if known_students:
        for student in known_students:
            first = student.split()[0].lower()
            if student.lower() in lowered or (len(first) >= 3 and re.search(rf"\b{re.escape(first)}\b", lowered)):
                entities["student_name"] = student
                break
    if "student_name" not in entities:
        stu_name_m = re.search(
            r"(?:for\s+student|for\s+my\s+child|for|ya|dza|ka|sika)\s+([A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})?)",
            text,
        )
        if stu_name_m:
            candidate = stu_name_m.group(1)
            if candidate not in {"City", "Council", "Harare", "Bulawayo", "EcoCash", "Paynow", "ZESA", "USD", "ZiG", "TelOne", "Liquid", "ZOL", "CIMAS", "Moonlight", "Nyaradzo", "Doves"}:
                entities["student_name"] = candidate

    # 9. Payment date / schedule phrase
    date_m = re.search(
        r"\b(\d{4}-\d{2}-\d{2}|next\s+month|next\s+week|tomorrow|today|mwezi\s+ujao|wiki\s+ijayo|kesho|mois\s+prochain|semaine\s+prochaine|demain|pr[oó]ximo\s+m[eê]s|amanh[aã]|n[aä]chsten\s+monat|morgen|mwedzi\s+unouya|svondo\s+rinouya|mangwana|ngenyanga\s+ezayo|ngeviki\s+elizayo|kusasa|(?:january|february|march|april|may|june|july|august|september|october|november|december|ndira|masingana)\s+\d{1,2})\b",
        lowered,
    )
    if date_m:
        entities["payment_date"] = date_m.group(1)

    # 10. Payment method
    for method, aliases in PAYMENT_METHOD_MAP.items():
        if any(a in lowered for a in aliases):
            entities["payment_method"] = method
            break

    # 11. Repeat / Multi-child / Batch flags
    if any(k in lowered for k in ["two children", "all children", "both children", "watoto wawili", "deux enfants", "dois filhos", "zwei kinder", "vana vaviri", "abantwana ababili", "all my outstanding", "bili zangu zote", "toutes mes factures", "todas as minhas contas", "alle meine offenen", "mabhiri angu ose", "wonke amabhili", "zvikwereti zvose", "zonke izikwelede"]):
        entities["batch_scope"] = "multiple"
    if any(k in lowered for k in ["again", "repeat", "same amount", "same as last", "tena", "encore", "novamente", "nochmal", "zvakare", "futhi"]):
        entities["repeat_last"] = True

    return entities
