"""End-to-end Voice Pipeline: Audio -> VAD -> Noise Suppression -> STT -> TTS."""

from __future__ import annotations

import base64
from dataclasses import dataclass

from app.voice.audio_dsp import analyze_vad, decode_audio_to_pcm16, detect_barge_in
from app.voice.stt import STTResult, get_stt_engine
from app.voice.tts import TTSResult, get_tts_engine


# Security invariant: Voice biometrics or spoken confirmation NEVER authorize financial execution alone.
VOICE_BIOMETRICS_SUFFICIENT_FOR_PAYMENT = False


LOW_SPEECH_CONFIDENCE_MESSAGES = {
    "en": "I could not hear that clearly due to background noise or low audio. Please repeat your request or type it.",
    "sn": "Handina kunzwa zvakajeka nekuda kweruzha. Ndapota dzokororai kana kunyora chikumbiro chenyu.",
    "nd": "Angizwanga kahle ngenxa yomsindo. Sicela uphinde isicelo sakho noma usibhale.",
    "sw": "Sikusikia vizuri kutokana na kelele au sauti ndogo. Tafadhali rudia ombi lako au uliandike.",
    "fr": "Je n'ai pas bien entendu en raison du bruit de fond ou d'un son faible. Veuillez répéter ou saisir votre demande.",
    "pt": "Não consegui ouvir claramente devido ao ruído de fundo ou áudio baixo. Por favor, repita ou escreva o seu pedido.",
    "de": "Ich konnte Sie wegen Hintergrundgeräuschen oder geringer Lautstärke nicht klar verstehen. Bitte wiederholen oder tippen Sie Ihre Anfrage.",
}


@dataclass
class VoiceTurnOutput:
    stt: STTResult
    tts: TTSResult | None
    audio_base64: str | None
    barge_in_detected: bool
    voice_biometrics_sufficient_for_payment: bool = VOICE_BIOMETRICS_SUFFICIENT_FOR_PAYMENT


class ShawnVoicePipeline:
    """Coordinates audio ingress, VAD/noise filtering, STT, and spoken TTS synthesis."""

    def transcribe_audio(
        self,
        audio_bytes: bytes,
        *,
        language: str = "en",
        hint_transcript: str | None = None,
    ) -> STTResult:
        engine = get_stt_engine()
        return engine.transcribe(audio_bytes, language=language, hint_transcript=hint_transcript)

    def synthesize_reply(self, text: str, *, language: str = "en") -> TTSResult:
        engine = get_tts_engine()
        return engine.synthesize(text, language=language)

    def check_interruption(self, audio_bytes: bytes) -> bool:
        pcm, sr = decode_audio_to_pcm16(audio_bytes)
        return detect_barge_in(pcm, sr)

    def build_tts_payload(self, text: str, *, language: str = "en") -> tuple[TTSResult, str]:
        tts = self.synthesize_reply(text, language=language)
        return tts, base64.b64encode(tts.audio_wav_bytes).decode("ascii")


voice_pipeline = ShawnVoicePipeline()
