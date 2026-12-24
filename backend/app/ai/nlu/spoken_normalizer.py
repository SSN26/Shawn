"""Normalizers for spoken STT transcripts across English, ChiShona, and isiNdebele."""

from __future__ import annotations

import re

_UNITS: dict[str, int] = {
    "zero": 0, "oh": 0,
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}

_TENS: dict[str, int] = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}

_SAFE_SMALL_WORDS = set(_UNITS.keys())
_ALWAYS_NUMBER_WORDS = set(_TENS.keys()) | {
    "eleven", "twelve", "thirteen", "fourteen", "fifteen",
    "sixteen", "seventeen", "eighteen", "nineteen", "ten",
    "hundred", "thousand",
}
_PRE_NUMBER_CUES = {
    "pay", "worth", "for", "towards", "of", "amount", "send", "buy",
    "bhadhara", "bhadala", "isa", "faka", "tenga", "thenga", "dollar", "dollars",
}
_CURRENCY_FOLLOWERS = {
    "dollar", "dollars", "usd", "zig", "zwg", "zar", "rand", "rands",
    "buck", "bucks", "madhora", "amadola",
}
_NON_MONEY_FOLLOWERS = {
    "children", "child", "kids", "kid", "students", "bills", "accounts",
    "months", "weeks", "days", "times", "vana", "abantwana",
}

# Homophone corrections for small offline acoustic STT models (zero OpenAI)
_HOMOPHONE_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bby\s+(electricity|zesa|power|water|magetsi|ugesi|wifi)\b", re.IGNORECASE), r"buy \1"),
    (re.compile(r"\b(?:see\s+sir|zeesa|zisa|zissa|ceasar|caesar|zeta)\b", re.IGNORECASE), "ZESA"),
    (re.compile(r"\b(?:console|cancel|councils?)\s+rates\b", re.IGNORECASE), "council rates"),
    (re.compile(r"\b(?:console|counsel)\b", re.IGNORECASE), "council"),
    (re.compile(r"\b(?:hurrah\s+ray|her\s+array|hara\s+ray|harari)\b", re.IGNORECASE), "Harare"),
    (re.compile(r"\b(?:bull\s+away\s+oh|bula\s+wayo|bulawayo)\b", re.IGNORECASE), "Bulawayo"),
    (re.compile(r"\b(?:been\s+dura|bin\s+dura|bind\s+ura)\b", re.IGNORECASE), "Bindura"),
    (re.compile(r"\b(?:moo\s+tare|muh\s+tare|mutari)\b", re.IGNORECASE), "Mutare"),
    (re.compile(r"\b(?:echo\s+cash|eco\s+cash)\b", re.IGNORECASE), "EcoCash"),
    (re.compile(r"\b(?:tell\s+one|tel\s+one)\b", re.IGNORECASE), "TelOne"),
    (re.compile(r"\b(?:sea\s+mas|see\s+mas)\b", re.IGNORECASE), "CIMAS"),
    (re.compile(r"\b(?:n\s+u\s+s\s+t)\b", re.IGNORECASE), "NUST"),
    (re.compile(r"\b(?:u\s+z)\b", re.IGNORECASE), "UZ"),
    (re.compile(r"\b(?:m\s+s\s+u)\b", re.IGNORECASE), "MSU"),
    (re.compile(r"\b(?:b\s+n\s+d)\b", re.IGNORECASE), "BND"),
]

# Multilingual Shona / Ndebele spoken number phrases -> digits
_LOCAL_NUMBER_PHRASES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bmazana\s+maviri\b", re.IGNORECASE), "200"),
    (re.compile(r"\bamakhulu\s+amabili\b", re.IGNORECASE), "200"),
    (re.compile(r"\bmazana\s+matatu\b", re.IGNORECASE), "300"),
    (re.compile(r"\bamakhulu\s+amathathu\b", re.IGNORECASE), "300"),
    (re.compile(r"\bmazana\s+mashanu\b", re.IGNORECASE), "500"),
    (re.compile(r"\bamakhulu\s+amahlanu\b", re.IGNORECASE), "500"),
    (re.compile(r"\b(?:zana|ikhulu)\b", re.IGNORECASE), "100"),
    (re.compile(r"\bmakumi\s+maviri\b", re.IGNORECASE), "20"),
    (re.compile(r"\bamashumi\s+amabili\b", re.IGNORECASE), "20"),
    (re.compile(r"\bmakumi\s+matatu\b", re.IGNORECASE), "30"),
    (re.compile(r"\bamashumi\s+amathathu\b", re.IGNORECASE), "30"),
    (re.compile(r"\bmakumi\s+mana\b", re.IGNORECASE), "40"),
    (re.compile(r"\bamashumi\s+amane\b", re.IGNORECASE), "40"),
    (re.compile(r"\bmakumi\s+mashanu\b", re.IGNORECASE), "50"),
    (re.compile(r"\bamashumi\s+amahlanu\b", re.IGNORECASE), "50"),
    (re.compile(r"\b(?:gumi|itshumi)\b", re.IGNORECASE), "10"),
    # Swahili / French / Portuguese / German common monetary numbers
    (re.compile(r"\b(?:ishirini|vingt|vinte|zwanzig)\b", re.IGNORECASE), "20"),
    (re.compile(r"\b(?:thelathini|trente|trinta|dreissig|dreißig)\b", re.IGNORECASE), "30"),
    (re.compile(r"\b(?:arobaini|quarante|quarenta|vierzig)\b", re.IGNORECASE), "40"),
    (re.compile(r"\b(?:hamsini|cinquante|cinquenta|fünfzig|fuenfzig)\b", re.IGNORECASE), "50"),
    (re.compile(r"\b(?:mia\s+mbili|deux\s+cents?|duzentos|zweihundert)\b", re.IGNORECASE), "200"),
    (re.compile(r"\b(?:mia\s+moja|mia|cent|cem|einhundert|hundert)\b", re.IGNORECASE), "100"),
]

_AFFIRMATIVES = {
    "yes", "yeah", "yep", "confirm", "confirmed", "proceed", "go ahead",
    "approve", "pay it", "do it", "okay", "ok", "please", "sure",
    "ehe", "hongu", "yebo", "qhubeka",
    "ndiyo", "sawa", "oui", "confirmer", "sim", "confirmar", "ja", "bestätigen", "bestaetigen",
}
_NEGATIVES = {
    "no", "nope", "cancel", "cancel it", "stop", "abort", "never mind",
    "nevermind", "thanks", "thank you", "aiwa", "kwete", "hatidi", "cha", "hayi", "yekela",
    "hapana", "ghairi", "non", "annuler", "não", "nao", "cancelar", "nein", "abbrechen", "stornieren",
}
_AFFIRM_PREFIXES = ("yes", "yeah", "yep", "ok", "okay", "confirm", "proceed", "ehe", "hongu", "yebo", "ndiyo", "oui", "sim", "ja")
_NEG_PREFIXES = ("no", "nope", "cancel", "stop", "abort", "aiwa", "kwete", "hatidi", "cha", "hayi", "yekela", "hapana", "ghairi", "non", "annuler", "não", "nao", "nein", "abbrechen")


def _parse_number_words(tokens: list[str], start: int) -> tuple[int, int] | None:
    """Parse an English compound integer phrase starting at tokens[start]."""
    total = 0
    current = 0
    idx = start
    matched = False
    while idx < len(tokens):
        w = tokens[idx].lower()
        if w == "and" and matched and current > 0:
            idx += 1
            continue
        if w == "a" and idx + 1 < len(tokens) and tokens[idx + 1].lower() in ("hundred", "thousand"):
            current = 1
            matched = True
            idx += 1
            continue
        if w in _UNITS:
            current += _UNITS[w]
            matched = True
            idx += 1
        elif w in _TENS:
            current += _TENS[w]
            matched = True
            idx += 1
        elif w == "hundred":
            current = (current or 1) * 100
            matched = True
            idx += 1
        elif w == "thousand":
            total += (current or 1) * 1000
            current = 0
            matched = True
            idx += 1
        else:
            break
    if not matched:
        return None
    # Strip trailing unconsumed "and"
    if idx > start and tokens[idx - 1].lower() == "and":
        idx -= 1
    return (total + current, idx)


def normalize_spoken_text(text: str) -> str:
    """Normalize acoustic homophones, spoken EN/SN/ND numbers, and spaced IDs."""
    out = " ".join((text or "").strip().split())
    if not out:
        return ""

    for pattern, repl in _HOMOPHONE_RULES:
        out = pattern.sub(repl, out)
    for pattern, repl in _LOCAL_NUMBER_PHRASES:
        out = pattern.sub(repl, out)

    # Convert spoken digit sequences (4+ consecutive single-digit words, e.g. "two zero two six zero zero one")
    raw_tokens = out.split(" ")
    digit_seq_rebuilt: list[str] = []
    idx = 0
    while idx < len(raw_tokens):
        run_end = idx
        while run_end < len(raw_tokens) and raw_tokens[run_end].lower() in _DIGIT_WORD_MAP:
            run_end += 1
        if run_end - idx >= 4:
            digits = "".join(_DIGIT_WORD_MAP[raw_tokens[k].lower()] for k in range(idx, run_end))
            # Format 7-digit student ID following university/school prefix e.g. NUST + 2026001 -> NUST-2026-001
            prev_up = digit_seq_rebuilt[-1].upper() if digit_seq_rebuilt else ""
            if len(digits) == 7 and prev_up in {"NUST", "UZ", "MSU", "BUSE", "STU"}:
                digit_seq_rebuilt[-1] = f"{prev_up}-{digits[:4]}-{digits[4:]}"
            elif prev_up in {"HCC", "BCC", "MCC", "BND", "GCC", "TEL", "LIQ", "ZOL", "CIM", "MNL", "NYR", "DOV", "MTR", "WTR"}:
                digit_seq_rebuilt[-1] = f"{prev_up}-{digits}"
            else:
                digit_seq_rebuilt.append(digits)
            idx = run_end
            continue
        digit_seq_rebuilt.append(raw_tokens[idx])
        idx += 1
    out = " ".join(digit_seq_rebuilt)

    # Convert English spoken number phrases in monetary/standalone context
    tokens = out.split(" ")
    rebuilt: list[str] = []
    i = 0
    while i < len(tokens):
        tok_low = tokens[i].lower()
        if tok_low in _SAFE_SMALL_WORDS or tok_low in _ALWAYS_NUMBER_WORDS or (
            tok_low == "a" and i + 1 < len(tokens) and tokens[i + 1].lower() in ("hundred", "thousand")
        ):
            parsed = _parse_number_words(tokens, i)
            if parsed is not None:
                val, next_i = parsed
                phrase_tokens = [t.lower() for t in tokens[i:next_i]]
                prev_tok = tokens[i - 1].lower() if i > 0 else ""
                next_tok = tokens[next_i].lower() if next_i < len(tokens) else ""
                is_single_small = len(phrase_tokens) == 1 and phrase_tokens[0] in _SAFE_SMALL_WORDS
                should_convert = (
                    (not is_single_small)
                    or len(tokens) == 1
                    or next_tok in _CURRENCY_FOLLOWERS
                    or (prev_tok in _PRE_NUMBER_CUES and next_tok not in _NON_MONEY_FOLLOWERS)
                )
                if should_convert and next_tok not in _NON_MONEY_FOLLOWERS:
                    rebuilt.append(str(val))
                    i = next_i
                    continue
        rebuilt.append(tokens[i])
        i += 1
    out = " ".join(rebuilt)

    # Collapse spoken spaced biller references: "nust 2026 001" -> "NUST-2026-001", "bnd 100 100" -> "BND-100100"
    out = re.sub(
        r"\b(STU|SG|AR|ARND|PE|NUST|UZ|BUSE|MSU|DCH|FLC|CSS|HEL|GTH)\s+(\d{4})\s+(\d{3,4})\b",
        lambda m: f"{m.group(1).upper()}-{m.group(2)}-{m.group(3)}",
        out,
        flags=re.IGNORECASE,
    )
    out = re.sub(
        r"\b(HCC|BCC|MCC|BND|GCC|CHIT|VFCC|MVCC|PROP|TEL|LIQ|ZOL|CIM|MNL|NYR|DOV|MTR|WTR)\s+(\d{3})\s+(\d{3})\b",
        lambda m: f"{m.group(1).upper()}-{m.group(2)}{m.group(3)}",
        out,
        flags=re.IGNORECASE,
    )
    out = re.sub(
        r"\b(HCC|BCC|MCC|BND|GCC|CHIT|VFCC|MVCC|PROP|TEL|LIQ|ZOL|CIM|MNL|NYR|DOV|MTR|WTR)\s+(\d{5,8})\b",
        lambda m: f"{m.group(1).upper()}-{m.group(2)}",
        out,
        flags=re.IGNORECASE,
    )
    # Collapse 11-digit ZESA meter spoken in chunks like "1425 3647 586"
    out = re.sub(
        r"\b(\d{4})\s+(\d{4})\s+(\d{3})\b",
        r"\1\2\3",
        out,
    )
    return out


_DIGIT_WORD_MAP = {
    "zero": "0", "oh": "0", "o": "0",
    "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
}


def normalize_account_input(text: str) -> str:
    """Normalize a spoken or typed account/student/meter reference into uppercase canonical token."""
    raw_tokens = " ".join((text or "").strip().split()).split(" ")
    converted = [_DIGIT_WORD_MAP.get(t.lower(), t) for t in raw_tokens]
    digit_count = sum(1 for t in converted if t.isdigit())
    # If >= 3 individual digit tokens were spoken (e.g. "nust two zero two six zero zero one"), keep digit conversion
    base_text = " ".join(converted) if digit_count >= 3 else text
    norm = normalize_spoken_text(base_text)
    tokens = norm.split()
    # If all tokens are single digits or numbers, join them (e.g., spoken "1 4 2 5 3 6 4 7 5 8 6")
    if tokens and all(t.isdigit() for t in tokens):
        return "".join(tokens)
    # Convert single-digit runs glued to prefix e.g. "BND 1 0 0 1 0 0" -> "BND-100100"
    if len(tokens) >= 2 and tokens[0].isalpha() and all(t.isdigit() for t in tokens[1:]):
        joined = "".join(tokens[1:])
        if len(joined) == 7 and tokens[0].upper() in {"NUST", "UZ", "MSU", "BUSE", "STU"}:
            return f"{tokens[0].upper()}-{joined[:4]}-{joined[4:]}"
        return f"{tokens[0].upper()}-{joined}"
    return norm.strip().upper()


def is_spoken_affirmative(text: str) -> bool:
    cleaned = re.sub(r"[^\w\s]", "", (text or "").lower()).strip()
    if not cleaned:
        return False
    if cleaned in _AFFIRMATIVES:
        return True
    words = cleaned.split()
    return words[0] in _AFFIRM_PREFIXES and all(w in _AFFIRMATIVES or w in {"go", "ahead", "it", "now"} for w in words)


def is_spoken_negative(text: str) -> bool:
    cleaned = re.sub(r"[^\w\s]", "", (text or "").lower()).strip()
    if not cleaned:
        return False
    if cleaned in _NEGATIVES:
        return True
    words = cleaned.split()
    return words[0] in _NEG_PREFIXES and all(w in _NEGATIVES or w in {"it", "please", "now", "thank", "you"} for w in words)
