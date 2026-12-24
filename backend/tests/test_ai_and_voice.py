"""Tests for Shawn proprietary NLU (EN/SN/ND), Voice DSP/STT/TTS, WebSocket, and WhatsApp."""

from __future__ import annotations

import base64
from pathlib import Path

import numpy as np

from app.ai.nlu.engine import nlu_engine
from app.voice.audio_dsp import analyze_vad, detect_barge_in, encode_pcm16_to_wav, suppress_background_noise
from app.voice.pipeline import VOICE_BIOMETRICS_SUFFICIENT_FOR_PAYMENT, voice_pipeline
from ml.datasets.consented_capture import anonymize_utterance, capture_consented_example
from tests.conftest import SHAWN_ROOT, auth_headers


def test_zero_openai_dependency_in_shawn_codebase():
    forbidden = ("import openai", "from openai", "langchain_openai", "api.openai.com")
    for folder in ("backend/app", "ml"):
        for py_file in (SHAWN_ROOT / folder).rglob("*.py"):
            content = py_file.read_text(encoding="utf-8", errors="ignore").lower()
            for needle in forbidden:
                assert needle not in content, f"Forbidden OpenAI reference '{needle}' in {py_file}"


def test_multilingual_nlu_and_entities():
    en = nlu_engine.understand("Purchase electricity worth $20 for meter 14253647586")
    assert en.intent == "PAY_ELECTRICITY"
    assert en.entities["amount"] == "20.00"
    assert en.entities["currency"] == "USD"
    assert en.entities["meter_number"] == "14253647586"

    sn = nlu_engine.understand("Bhadhara mari yechikoro yemwana wangu neEcoCash")
    assert sn.language == "sn"
    assert sn.intent == "PAY_SCHOOL_FEES"
    assert sn.entities.get("payment_method") == "ecocash"

    nd = nlu_engine.understand("Ngikhombise zonke izikwelede zami ezingabhadalwanga")
    assert nd.language == "nd"
    assert nd.intent == "VIEW_OUTSTANDING_BILLS"

    sn_zesa = nlu_engine.understand("Tenga magetsi eZESA emadhora 20 pamita 14253647586")
    assert sn_zesa.language == "sn"
    assert sn_zesa.intent == "PAY_ELECTRICITY"
    assert sn_zesa.entities["amount"] == "20.00"
    assert sn_zesa.entities["meter_number"] == "14253647586"

    nd_zesa = nlu_engine.understand("Thenga ugesi weZESA wamadola angu 20 kumitha 14253647586")
    assert nd_zesa.language == "nd"
    assert nd_zesa.intent == "PAY_ELECTRICITY"
    assert nd_zesa.entities["amount"] == "20.00"
    assert nd_zesa.entities["meter_number"] == "14253647586"


def test_shona_and_ndebele_full_orchestrator_flows(client):
    headers = auth_headers(client, "tendai.moyo@shawn.local", "ShawnCitizen2026!")

    # Shona multi-turn: check council -> pay 50 -> cancel
    sn1 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Tarisa mari yekanzuru", "language": "sn"}).json()
    assert sn1["language"] == "sn"
    assert sn1["intent"] == "CHECK_BALANCE"
    assert "Heano mabhiri enyu" in sn1["reply"]

    sn2 = client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={"message": "Bhadhara madhora 50", "conversation_id": sn1["conversation_id"], "language": "sn"},
    ).json()
    assert sn2["language"] == "sn"
    assert sn2["workflow_state"] == "AWAITING_AUTHORIZATION"
    assert sn2["pending_authorization"]["amount"] == "50.00"
    assert "Ndapota ongororai mutengo wekubhadhara uyu" in sn2["reply"]

    sn3 = client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={"message": "Kanzura bhadharo iroro", "conversation_id": sn1["conversation_id"], "language": "sn"},
    ).json()
    assert sn3["language"] == "sn"
    assert sn3["workflow_state"] == "CANCELLED"
    assert "chakanzurwa" in sn3["reply"]

    # Ndebele multi-turn: check council -> pay 50 -> cancel
    nd1 = client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={"message": "Ngikweleda malini ekhansilini?", "language": "nd"},
    ).json()
    assert nd1["language"] == "nd"
    assert nd1["intent"] == "CHECK_BALANCE"
    assert "Nanka amabhili akho" in nd1["reply"]

    nd2 = client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={"message": "Bhadala amadola angu 50", "conversation_id": nd1["conversation_id"], "language": "nd"},
    ).json()
    assert nd2["language"] == "nd"
    assert nd2["workflow_state"] == "AWAITING_AUTHORIZATION"
    assert nd2["pending_authorization"]["amount"] == "50.00"
    assert "Sicela uhlole isifinyezo sokubhadala" in nd2["reply"]

    nd3 = client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={"message": "Khansela ukubhadala kwami", "conversation_id": nd1["conversation_id"], "language": "nd"},
    ).json()
    assert nd3["language"] == "nd"
    assert nd3["workflow_state"] == "CANCELLED"
    assert "sesikhanseliwe" in nd3["reply"]


def test_biller_catalog_wifi_insurance_and_ai_memory(client):
    headers = auth_headers(client, "tendai.moyo@shawn.local", "ShawnCitizen2026!")

    # 1. Verify /bills/catalog includes Schools, Councils, WiFi (TelOne, Liquid Home, ZOL), Insurance (CIMAS, Moonlight, Nyaradzo, Doves)
    catalog = client.get("/api/v1/bills/catalog", headers=headers).json()["billers"]
    names = " | ".join(b["display_name"] for b in catalog)
    for expected in (
        "St. George's College",
        "Arundel School",
        "Harare City Council",
        "Bulawayo City Council",
        "TelOne Fibre & WiFi",
        "Liquid Home WiFi",
        "ZOL Zimbabwe Fibre",
        "CIMAS Medical Aid",
        "Moonlight Funeral Assurance",
        "Nyaradzo Life & Funeral",
        "Doves Funeral Services",
    ):
        assert expected in names, f"Missing {expected} in catalog"

    # 2. List schools & councils via AI
    schools_q = client.post("/api/v1/ai/chat", headers=headers, json={"message": "List all schools I can pay"}).json()
    assert schools_q["intent"] == "LIST_BILLERS"
    assert "Arundel School" in schools_q["reply"]

    councils_q = client.post("/api/v1/ai/chat", headers=headers, json={"message": "List all city councils"}).json()
    assert councils_q["intent"] == "LIST_BILLERS"
    assert "Bulawayo City Council" in councils_q["reply"]

    # 3. Typo-tolerant WiFi ("lquis") & Insurance ("nyarazdo") + PIN execution + memory recall
    lquis_prep = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Pay my lquis wifi"}).json()
    assert lquis_prep["intent"] == "PAY_WIFI"
    assert lquis_prep["workflow_state"] == "AWAITING_AUTHORIZATION"
    assert "Liquid Home" in lquis_prep["pending_authorization"]["recipient_institution"]

    nyar_prep = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Pay nyarazdo policy $25"}).json()
    assert nyar_prep["intent"] == "PAY_INSURANCE"
    assert nyar_prep["workflow_state"] == "AWAITING_AUTHORIZATION"
    tx_id = nyar_prep["pending_authorization"]["transaction_id"]

    auth_res = client.post(
        f"/api/v1/payments/{tx_id}/authorize",
        headers=headers,
        json={"pin": "1234", "confirmed": True},
    )
    assert auth_res.status_code == 200
    assert auth_res.json()["status"] == "SUCCESSFUL"

    # 4. Recall receipt by biller name + remember transactions + repeat last insurance payment + reminders
    rcp_q = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Get my Nyaradzo receipt"}).json()
    assert rcp_q["intent"] == "GET_RECEIPT"
    assert auth_res.json()["receipt"]["receipt_number"] in rcp_q["reply"]

    repeat_q = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Pay Nyaradzo again"}).json()
    assert repeat_q["workflow_state"] == "AWAITING_AUTHORIZATION"
    assert repeat_q["pending_authorization"]["amount"] == "25.00"

    rem_add = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Remind me to pay CIMAS next month"}).json()
    assert rem_add["intent"] == "SCHEDULE_REMINDER"
    rem_list = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Show my reminders"}).json()
    assert rem_list["intent"] == "VIEW_REMINDERS"
    assert "Reminder" in rem_list["reply"]


def test_guided_council_school_zesa_validation_and_pdf_receipt(client):
    headers = auth_headers(client, "tendai.moyo@shawn.local", "ShawnCitizen2026!")

    # 1. Guided Pay Council -> Bindura -> validate BND-100100 -> 30
    c1 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Pay Council"}).json()
    assert c1["workflow_state"] == "COLLECTING_SLOTS"
    assert "Bindura" in c1["reply"]
    conv_c = c1["conversation_id"]

    c2 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Bindura", "conversation_id": conv_c}).json()
    assert "account" in c2["reply"].lower()

    c3 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "BND-100100", "conversation_id": conv_c}).json()
    assert "BND-100100" in c3["reply"]

    c4 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "30", "conversation_id": conv_c}).json()
    assert c4["workflow_state"] == "AWAITING_AUTHORIZATION"
    assert c4["pending_authorization"]["amount"] == "30.00"

    # 2. Guided Pay School Fees -> NUST -> validate NUST-2026-001 -> 200
    s1 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Pay School Fees"}).json()
    assert "NUST" in s1["reply"] and "UZ" in s1["reply"] and "MSU" in s1["reply"]
    conv_s = s1["conversation_id"]

    s2 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "NUST", "conversation_id": conv_s}).json()
    assert "NUST" in s2["reply"]

    s3 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "NUST-2026-001", "conversation_id": conv_s}).json()
    assert "NUST-2026-001" in s3["reply"]

    s4 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "200", "conversation_id": conv_s}).json()
    assert s4["workflow_state"] == "AWAITING_AUTHORIZATION"
    assert s4["pending_authorization"]["amount"] == "200.00"

    # 3. Direct /bills/validate + ZESA token + downloadable PDF receipt
    catalog = client.get("/api/v1/bills/catalog", headers=headers).json()["billers"]
    zesa = next(b for b in catalog if b["category"] == "electricity")

    bad_val = client.post(
        "/api/v1/bills/validate",
        headers=headers,
        json={"institution_id": zesa["institution_id"], "category": "electricity", "account_reference": "123"},
    )
    assert bad_val.status_code == 400

    ok_val = client.post(
        "/api/v1/bills/validate",
        headers=headers,
        json={"institution_id": zesa["institution_id"], "category": "electricity", "account_reference": "14253647586"},
    )
    assert ok_val.status_code == 200
    assert ok_val.json()["valid"] is True

    init_z = client.post(
        "/api/v1/payments/initiate",
        headers=headers,
        json={
            "institution_id": zesa["institution_id"],
            "biller_id": zesa["biller_id"],
            "category": "electricity",
            "account_reference": "14253647586",
            "amount": "15.00",
            "currency": "USD",
            "idempotency_key": "idem-zesa-pdf-001",
        },
    ).json()
    auth_z = client.post(
        f"/api/v1/payments/{init_z['transaction_id']}/authorize",
        headers=headers,
        json={"pin": "1234", "confirmed": True},
    ).json()
    assert auth_z["status"] == "SUCCESSFUL"
    assert auth_z["receipt"]["utility_token"] is not None

    pdf_resp = client.get(f"/api/v1/receipts/{auth_z['receipt']['id']}/pdf", headers=headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-1.4")
    assert b"%%EOF" in pdf_resp.content


def test_consented_anonymization_and_opt_out(tmp_path: Path):
    out_file = tmp_path / "consented.jsonl"
    denied = capture_consented_example(
        utterance="Pay $20 for +263771234567 meter 14253647586",
        predicted_intent="PAY_ELECTRICITY",
        corrected_intent=None,
        language="en",
        confidence=0.9,
        user_consented=False,
        output_file=out_file,
    )
    assert denied is None
    assert not out_file.exists()

    redacted = anonymize_utterance("Pay $20 for +263771234567 meter 14253647586 STU-2026-001 test@example.com")
    assert "+263771234567" not in redacted
    assert "14253647586" not in redacted
    assert "STU-2026-001" not in redacted
    assert "test@example.com" not in redacted


def test_voice_dsp_vad_noise_suppression_and_tts():
    assert VOICE_BIOMETRICS_SUFFICIENT_FOR_PAYMENT is False
    sr = 16000
    t = np.linspace(0, 0.5, int(sr * 0.5), endpoint=False)
    speech_sim = (6000 * np.sin(2 * np.pi * 240 * t) + 150 * np.random.default_rng(42).normal(size=len(t))).astype(np.int16)
    cleaned = suppress_background_noise(speech_sim, sr)
    vad = analyze_vad(cleaned, sr)
    assert vad.is_speech is True
    assert detect_barge_in(cleaned, sr) is True

    wav_bytes = encode_pcm16_to_wav(speech_sim, sr)
    stt = voice_pipeline.transcribe_audio(wav_bytes, language="en", hint_transcript="Check my council rates")
    assert stt.noise_suppressed is True
    assert stt.speech_confidence > 0.5

    tts, b64 = voice_pipeline.build_tts_payload("Your council balance is 125 USD.", language="en")
    raw_wav = base64.b64decode(b64)
    assert raw_wav[:4] == b"RIFF"
    assert tts.duration_ms > 0


def test_multiturn_context_and_voice_endpoint(client):
    headers = auth_headers(client, "tendai.moyo@shawn.local", "ShawnCitizen2026!")

    # Step 1: Voice query "Check my council rates"
    sr = 16000
    t = np.linspace(0, 0.4, int(sr * 0.4), endpoint=False)
    pcm = (5000 * np.sin(2 * np.pi * 220 * t)).astype(np.int16)
    wav_bytes = encode_pcm16_to_wav(pcm, sr)

    r1 = client.post(
        "/api/v1/voice/interact",
        headers=headers,
        files={"audio": ("cmd.wav", wav_bytes, "audio/wav")},
        data={"language": "en", "transcript_hint": "Check my council rates"},
    )
    assert r1.status_code == 200, r1.text
    d1 = r1.json()
    assert d1["voice_biometrics_sufficient_for_payment"] is False
    assert d1["workflow_state"] == "BILL_RETRIEVED"
    assert "125.00" in d1["reply"]
    conv_id = d1["conversation_id"]

    # Step 2: Follow-up in context "Pay 50 dollars" -> prepares AWAITING_AUTHORIZATION without executing!
    r2 = client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={"message": "Pay 50 dollars", "conversation_id": conv_id},
    )
    assert r2.status_code == 200, r2.text
    d2 = r2.json()
    assert d2["workflow_state"] == "AWAITING_AUTHORIZATION"
    assert d2["pending_authorization"]["amount"] == "50.00"
    assert d2["pending_authorization"]["requires_pin"] is True

    # Step 3: Cancel via natural language
    r3 = client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={"message": "Cancel that payment request", "conversation_id": conv_id},
    )
    assert r3.status_code == 200
    assert r3.json()["workflow_state"] == "CANCELLED"

    # Step 4: WebSocket real-time assistant check
    token = headers["Authorization"].split(" ")[1]
    with client.websocket_connect(f"/ws/voice?token={token}") as ws:
        ready = ws.receive_json()
        assert ready["type"] == "ready"
        assert ready["voice_biometrics_sufficient_for_payment"] is False
        ws.send_json({"text": "Show me all my outstanding bills", "language": "en"})
        resp = ws.receive_json()
        assert resp["type"] == "assistant_response"
        assert resp["intent"] == "VIEW_OUTSTANDING_BILLS"

    # Step 5: WhatsApp webhook check
    wa = client.post(
        "/api/v1/channels/whatsapp/webhook",
        json={"from": "+263771234567", "text": "Remind me to pay my rates next month"},
    )
    assert wa.status_code == 200
    assert wa.json()["intent"] == "SCHEDULE_REMINDER"


def test_spoken_nlu_normalization_and_real_vosk_stt_without_hint(client):
    from app.ai.nlu.spoken_normalizer import normalize_account_input, normalize_spoken_text
    from app.voice.tts import WindowsSAPITTSEngine

    # 1. Spoken homophones, EN/SN/ND number words, and spaced IDs
    assert "20" in normalize_spoken_text("by electricity worth twenty dollars")
    assert "buy electricity" in normalize_spoken_text("by electricity worth twenty dollars").lower()
    assert "NUST-2026-001" in normalize_spoken_text("nust 2026 001")
    assert "14253647586" in normalize_spoken_text("1425 3647 586")
    assert normalize_account_input("nust two zero two six zero zero one") == "NUST-2026-001"
    assert normalize_account_input("b n d 100 100") == "BND-100100"

    en_spoken = nlu_engine.understand("by electricity worth twenty dollars for meter 1425 3647 586")
    assert en_spoken.intent == "PAY_ELECTRICITY"
    assert en_spoken.entities["amount"] == "20.00"
    assert en_spoken.entities["meter_number"] == "14253647586"

    sn_num = nlu_engine.understand("Bhadhara makumi mashanu", preferred_language="sn")
    assert sn_num.entities["amount"] == "50.00"

    nd_num = nlu_engine.understand("Bhadala amashumi amabili", preferred_language="nd")
    assert nd_num.entities["amount"] == "20.00"

    # 2. Multi-turn spoken student fees flow + spoken "yes confirm" keeps PIN gate + spoken "no" cancels
    headers = auth_headers(client, "tendai.moyo@shawn.local", "ShawnCitizen2026!")
    g1 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Pay school fees"}).json()
    conv = g1["conversation_id"]
    g2 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "NUST", "conversation_id": conv}).json()
    assert g2["workflow_state"] == "COLLECTING_SLOTS"
    g3 = client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={"message": "nust two zero two six zero zero one", "conversation_id": conv},
    ).json()
    assert "NUST-2026-001" in g3["reply"]

    g4 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "two hundred", "conversation_id": conv}).json()
    assert g4["workflow_state"] == "AWAITING_AUTHORIZATION"
    assert g4["pending_authorization"]["amount"] == "200.00"

    # Voice affirmation must NEVER bypass PIN
    g5 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "yes confirm", "conversation_id": conv}).json()
    assert g5["workflow_state"] == "AWAITING_AUTHORIZATION"
    assert "PIN" in g5["reply"]

    g6 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "no", "conversation_id": conv}).json()
    assert g6["workflow_state"] == "CANCELLED"

    # 3. Genuine acoustic roundtrip WITHOUT transcript_hint: synthesize speech WAV -> POST /voice/interact -> Vosk decodes
    tts_sample = WindowsSAPITTSEngine().synthesize("Check my council rates", language="en")
    if tts_sample.backend_name == "windows_sapi_tts":
        vr = client.post(
            "/api/v1/voice/interact",
            headers=headers,
            files={"audio": ("spoken.wav", tts_sample.audio_wav_bytes, "audio/wav")},
            data={"language": "en"},
        )
        assert vr.status_code == 200, vr.text
        vd = vr.json()
        assert vd["stt_backend"] == "vosk_offline_kaldi"
        assert "council" in vd["transcript"].lower() or "rates" in vd["transcript"].lower()
        assert vd["intent"] in ("CHECK_BALANCE", "VIEW_OUTSTANDING_BILLS")
        assert vd["voice_biometrics_sufficient_for_payment"] is False


def test_username_login_and_swahili_french_portuguese_german_flows(client):
    # 1. Seeded citizen login via username + new registration with username
    login_seeded = client.post(
        "/api/v1/auth/login",
        json={"identifier": "tendai.moyo", "password": "ShawnCitizen2026!"},
    )
    assert login_seeded.status_code == 200, login_seeded.text
    assert login_seeded.json()["user"]["username"] == "tendai.moyo"

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "amina.kweli@shawn.local",
            "username": "amina_kweli",
            "phone_number": "+263779991122",
            "password": "ShawnPassword2026!",
            "first_name": "Amina",
            "last_name": "Kweli",
            "pin": "5678",
            "preferred_language": "sw",
        },
    )
    assert reg.status_code == 201, reg.text
    assert reg.json()["user"]["username"] == "amina_kweli"

    login_new = client.post(
        "/api/v1/auth/login",
        json={"username": "amina_kweli", "password": "ShawnPassword2026!"},
    )
    assert login_new.status_code == 200, login_new.text

    headers = {"Authorization": f"Bearer {login_seeded.json()['access_token']}"}

    # 2. Swahili (sw)
    sw1 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Lipa baraza la Harare dola 30", "language": "sw"}).json()
    assert sw1["language"] == "sw"
    assert sw1["workflow_state"] == "AWAITING_AUTHORIZATION"
    assert "Muhtasari wako" in sw1["reply"] or "Harare" in sw1["reply"]
    sw_cancel = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Ghairi", "conversation_id": sw1["conversation_id"], "language": "sw"}).json()
    assert sw_cancel["workflow_state"] == "CANCELLED"

    # 3. French (fr)
    fr1 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Payer la mairie de Harare 40 dollars", "language": "fr"}).json()
    assert fr1["language"] == "fr"
    assert fr1["workflow_state"] == "AWAITING_AUTHORIZATION"
    assert "Votre résumé" in fr1["reply"] or "résumé de votre paiement" in fr1["reply"]
    fr_cancel = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Annuler", "conversation_id": fr1["conversation_id"], "language": "fr"}).json()
    assert fr_cancel["workflow_state"] == "CANCELLED"

    # 4. Portuguese (pt)
    pt1 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Pagar ao município de Harare 35 dólares", "language": "pt"}).json()
    assert pt1["language"] == "pt"
    assert pt1["workflow_state"] == "AWAITING_AUTHORIZATION"
    assert "resumo do seu pagamento" in pt1["reply"]
    pt_cancel = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Cancelar", "conversation_id": pt1["conversation_id"], "language": "pt"}).json()
    assert pt_cancel["workflow_state"] == "CANCELLED"

    # 5. German (de)
    de1 = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Stadtverwaltung Harare 45 Dollar bezahlen", "language": "de"}).json()
    assert de1["language"] == "de"
    assert de1["workflow_state"] == "AWAITING_AUTHORIZATION"
    assert "Zahlungsübersicht" in de1["reply"]
    de_cancel = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Abbrechen", "conversation_id": de1["conversation_id"], "language": "de"}).json()
    assert de_cancel["workflow_state"] == "CANCELLED"


def test_pin_login_username_phone_quiet_vad_and_greetings(client):
    # 1. Login by username + PIN
    u_pin = client.post("/api/v1/auth/login", json={"identifier": "tendai.moyo", "pin": "1234"})
    assert u_pin.status_code == 200, u_pin.text
    assert u_pin.json()["user"]["phone_number"] == "+263771234567"

    # 2. Login by international +263 and local 07 phone number + PIN
    p1 = client.post("/api/v1/auth/login", json={"identifier": "+263771234567", "pin": "1234"})
    assert p1.status_code == 200, p1.text
    p2 = client.post("/api/v1/auth/login", json={"identifier": "0771234567", "pin": "1234"})
    assert p2.status_code == 200, p2.text

    # Wrong PIN fails 401
    bad_pin = client.post("/api/v1/auth/login", json={"identifier": "0771234567", "pin": "0000"})
    assert bad_pin.status_code == 401

    # Reset failed attempts back to 0 via valid login
    assert client.post("/api/v1/auth/login", json={"identifier": "tendai.moyo", "pin": "1234"}).status_code == 200

    # 3. Greeting & help responses work across languages
    headers = {"Authorization": f"Bearer {u_pin.json()['access_token']}"}
    hi = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Hello", "language": "en"}).json()
    assert "$hawn Assistant" in hi["reply"]
    sw_hi = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Habari", "language": "sw"}).json()
    assert "Habari!" in sw_hi["reply"]
    fr_hi = client.post("/api/v1/ai/chat", headers=headers, json={"message": "Bonjour", "language": "fr"}).json()
    assert "Bonjour !" in fr_hi["reply"]

    # 4. Quiet microphone speech gets AGC boosted cleanly for VAD & Vosk
    sr = 16000
    t = np.linspace(0, 0.5, int(sr * 0.5), endpoint=False)
    quiet_speech = (450 * np.sin(2 * np.pi * 240 * t)).astype(np.int16)
    boosted = suppress_background_noise(quiet_speech, sr)
    vad = analyze_vad(boosted, sr)
    assert vad.is_speech is True
    assert vad.peak_amplitude > 1000

    # 5. Registration supports spaced username normalization + PIN-only login + fresh dashboard endpoints
    reg_spaces = client.post(
        "/api/v1/auth/register",
        json={
            "email": " nyasha.banda@shawn.local ",
            "username": "Nyasha Banda",
            "phone_number": " +263778881122 ",
            "password": "pass12",
            "first_name": "Nyasha",
            "last_name": "Banda",
            "pin": "2468",
        },
    )
    assert reg_spaces.status_code == 201, reg_spaces.text
    assert reg_spaces.json()["user"]["username"] == "nyasha.banda"
    new_tok = client.post("/api/v1/auth/login", json={"identifier": "nyasha.banda", "pin": "2468"})
    assert new_tok.status_code == 200, new_tok.text
    h_new = {"Authorization": f"Bearer {new_tok.json()['access_token']}"}
    for ep in ("/api/v1/bills/outstanding", "/api/v1/bills/catalog", "/api/v1/payments/history", "/api/v1/receipts", "/api/v1/reminders", "/api/v1/auth/me"):
        assert client.get(ep, headers=h_new).status_code == 200

