"""AI Conversation, Voice-First audio interaction, WhatsApp channel, and WebSocket endpoints."""

from __future__ import annotations

import json
import time

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.nlu.spoken_normalizer import normalize_spoken_text
from app.ai.orchestrator.agent import agent_orchestrator
from app.api.deps import enforce_rate_limit, get_current_user
from app.core.database import SessionLocal, get_db
from app.core.logging import VOICE_LATENCY
from app.core.security import decode_token
from app.models.ai_voice import Conversation, ConversationMessage
from app.models.users import User
from app.schemas.all import AIChatRequest
from app.voice.pipeline import (
    LOW_SPEECH_CONFIDENCE_MESSAGES,
    VOICE_BIOMETRICS_SUFFICIENT_FOR_PAYMENT,
    voice_pipeline,
)


router = APIRouter(tags=["AI & Voice Assistant"], dependencies=[Depends(enforce_rate_limit)])


@router.post("/ai/chat")
def ai_chat(
    payload: AIChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return agent_orchestrator.handle_message(
        db,
        user=current_user,
        text=payload.message,
        conversation_id=payload.conversation_id,
        channel=payload.channel,
        modality="text",
        preferred_language=payload.language,
    )


@router.get("/ai/conversations")
def list_conversations(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    convs = db.execute(
        select(Conversation).where(Conversation.user_id == current_user.id).order_by(Conversation.updated_at.desc()).limit(20)
    ).scalars().all()
    return {
        "conversations": [
            {
                "id": c.id,
                "channel": c.channel,
                "language": c.language,
                "workflow_state": c.workflow_state,
                "active_intent": c.active_intent,
                "updated_at": c.updated_at.isoformat(),
            }
            for c in convs
        ]
    }


@router.get("/ai/conversations/{conversation_id}/messages")
def get_conversation_messages(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    conv = db.get(Conversation, conversation_id)
    if not conv or conv.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    msgs = db.execute(
        select(ConversationMessage)
        .where(ConversationMessage.conversation_id == conv.id)
        .order_by(ConversationMessage.created_at.asc())
    ).scalars().all()
    return {
        "messages": [
            {
                "id": m.id,
                "sender": m.sender,
                "modality": m.modality,
                "content": m.content,
                "language": m.language,
                "detected_intent": m.detected_intent,
                "confidence": m.confidence,
                "speech_confidence": m.speech_confidence,
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ]
    }


@router.post("/voice/interact")
async def voice_interact(
    audio: UploadFile = File(...),
    language: str = Form(default="en"),
    conversation_id: str | None = Form(default=None),
    transcript_hint: str | None = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Process uploaded WAV/PCM16 audio through VAD, noise suppression, self-hosted STT, AI orchestration, and TTS."""
    t0 = time.perf_counter()
    audio_bytes = await audio.read()
    stt_res = voice_pipeline.transcribe_audio(
        audio_bytes, language=language, hint_transcript=transcript_hint
    )
    VOICE_LATENCY.labels(stage="stt").observe(time.perf_counter() - t0)

    if not stt_res.transcript or stt_res.speech_confidence < 0.35:
        reply_text = LOW_SPEECH_CONFIDENCE_MESSAGES.get(language, LOW_SPEECH_CONFIDENCE_MESSAGES["en"])
        tts_res, audio_b64 = voice_pipeline.build_tts_payload(reply_text, language=language)
        return {
            "transcript": stt_res.transcript,
            "speech_confidence": stt_res.speech_confidence,
            "stt_backend": stt_res.backend_name,
            "vad": {
                "is_speech": stt_res.is_speech_detected,
                "snr_db": stt_res.vad.snr_db_estimate,
                "noise_suppressed": stt_res.noise_suppressed,
            },
            "reply": reply_text,
            "tts_backend": tts_res.backend_name,
            "tts_audio_base64": audio_b64,
            "voice_biometrics_sufficient_for_payment": VOICE_BIOMETRICS_SUFFICIENT_FOR_PAYMENT,
        }

    cleaned_transcript = normalize_spoken_text(stt_res.transcript) or stt_res.transcript

    t1 = time.perf_counter()
    orch_out = agent_orchestrator.handle_message(
        db,
        user=current_user,
        text=cleaned_transcript,
        conversation_id=conversation_id,
        channel="voice",
        modality="voice",
        speech_confidence=stt_res.speech_confidence,
        preferred_language=language,
    )
    VOICE_LATENCY.labels(stage="orchestration").observe(time.perf_counter() - t1)

    t2 = time.perf_counter()
    tts_res, audio_b64 = voice_pipeline.build_tts_payload(orch_out["reply"], language=orch_out["language"])
    VOICE_LATENCY.labels(stage="tts").observe(time.perf_counter() - t2)

    return {
        **orch_out,
        "transcript": cleaned_transcript,
        "speech_confidence": stt_res.speech_confidence,
        "stt_backend": stt_res.backend_name,
        "vad": {
            "is_speech": stt_res.is_speech_detected,
            "snr_db": stt_res.vad.snr_db_estimate,
            "noise_suppressed": stt_res.noise_suppressed,
        },
        "tts_backend": tts_res.backend_name,
        "tts_audio_base64": audio_b64,
        "voice_biometrics_sufficient_for_payment": VOICE_BIOMETRICS_SUFFICIENT_FOR_PAYMENT,
    }


@router.post("/channels/whatsapp/webhook")
def whatsapp_webhook(payload: dict, db: Session = Depends(get_db)) -> dict:
    """WhatsApp channel adapter mapping sender phone number to registered Shawn user."""
    phone = str(payload.get("from") or "").strip()
    text = str(payload.get("text") or "").strip()
    if not phone or not text:
        raise HTTPException(status_code=400, detail="Missing 'from' phone or 'text'.")
    user = db.execute(select(User).where(User.phone_number == phone)).scalar_one_or_none()
    if not user:
        return {
            "channel": "whatsapp",
            "to": phone,
            "reply": "Welcome to $hawn! Please register at the Shawn app or web portal first to link your phone number and PIN.",
        }
    out = agent_orchestrator.handle_message(db, user=user, text=text, channel="whatsapp", modality="text")
    return {"channel": "whatsapp", "to": phone, **out}


async def websocket_voice_handler(websocket: WebSocket, token: str) -> None:
    """Real-time WebSocket endpoint for streaming text/voice frames with interruption support."""
    await websocket.accept()
    db = SessionLocal()
    try:
        try:
            decoded = decode_token(token)
            user = db.get(User, decoded.get("sub"))
        except Exception:
            await websocket.send_json({"type": "error", "detail": "Authentication failed."})
            await websocket.close(code=1008)
            return
        if not user or not user.is_active:
            await websocket.send_json({"type": "error", "detail": "Inactive user."})
            await websocket.close(code=1008)
            return

        await websocket.send_json(
            {
                "type": "ready",
                "assistant": "$hawn",
                "language": user.preferred_language,
                "voice_biometrics_sufficient_for_payment": VOICE_BIOMETRICS_SUFFICIENT_FOR_PAYMENT,
            }
        )

        while True:
            msg = await websocket.receive()
            if msg["type"] == "websocket.disconnect":
                break
            if "bytes" in msg and msg["bytes"] is not None:
                audio_bytes = msg["bytes"]
                barge_in = voice_pipeline.check_interruption(audio_bytes)
                stt_res = voice_pipeline.transcribe_audio(audio_bytes, language=user.preferred_language)
                await websocket.send_json(
                    {
                        "type": "vad_status",
                        "is_speech": stt_res.is_speech_detected,
                        "barge_in": barge_in,
                        "speech_confidence": stt_res.speech_confidence,
                        "snr_db": stt_res.vad.snr_db_estimate,
                    }
                )
            elif "text" in msg and msg["text"] is not None:
                data = json.loads(msg["text"])
                text = str(data.get("text") or "").strip()
                if not text:
                    continue
                out = agent_orchestrator.handle_message(
                    db,
                    user=user,
                    text=text,
                    conversation_id=data.get("conversation_id"),
                    channel="voice_ws",
                    modality=data.get("modality", "voice"),
                    speech_confidence=data.get("speech_confidence"),
                    preferred_language=data.get("language"),
                )
                tts_res, audio_b64 = voice_pipeline.build_tts_payload(out["reply"], language=out["language"])
                await websocket.send_json(
                    {
                        "type": "assistant_response",
                        **out,
                        "tts_audio_base64": audio_b64,
                        "tts_backend": tts_res.backend_name,
                    }
                )
    except WebSocketDisconnect:
        pass
    finally:
        db.close()
