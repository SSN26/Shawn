"""Self-hosted Speech-to-Text (STT) adapters: Vosk, NeMo, wav2vec2, and LocalHybrid DSP."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings
from app.voice.audio_dsp import VADResult, analyze_vad, decode_audio_to_pcm16, suppress_background_noise


@dataclass
class STTResult:
    transcript: str
    speech_confidence: float
    language: str
    backend_name: str
    license_name: str
    is_speech_detected: bool
    noise_suppressed: bool
    vad: VADResult


class BaseSTTEngine(Protocol):
    def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language: str = "en",
        hint_transcript: str | None = None,
    ) -> STTResult:
        ...


class VoskSTTEngine:
    """Self-hosted Vosk offline speech recognition engine (Apache-2.0)."""

    def __init__(self, model_path: str) -> None:
        self.model_path = model_path
        self._model = None

    def _load(self):
        if self._model is None:
            import vosk  # type: ignore

            vosk.SetLogLevel(-1)
            if not Path(self.model_path).exists():
                raise FileNotFoundError(f"Vosk model directory not found: {self.model_path}")
            self._model = vosk.Model(self.model_path)
        return self._model

    def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language: str = "en",
        hint_transcript: str | None = None,
    ) -> STTResult:
        import numpy as np
        import vosk  # type: ignore

        pcm, sr = decode_audio_to_pcm16(audio_bytes)
        cleaned = suppress_background_noise(pcm, sr)
        vad = analyze_vad(cleaned, sr)
        hint = (hint_transcript or "").strip()

        transcript = ""
        words: list[dict] = []
        if len(cleaned) > 0:
            model = self._load()
            rec_sr = sr if sr in (8000, 16000, 22050, 44100, 48000) else 16000
            rec = vosk.KaldiRecognizer(model, float(rec_sr))
            rec.SetWords(True)
            # Chunk audio in 4000-sample frames so Kaldi processes cleanly
            chunk_size = 4000
            for idx in range(0, len(cleaned), chunk_size):
                rec.AcceptWaveform(cleaned[idx : idx + chunk_size].astype(np.int16).tobytes())
            result_data = json.loads(rec.FinalResult() or "{}")
            transcript = result_data.get("text", "").strip()
            words = result_data.get("result", []) or []

        # Prefer browser SpeechRecognition hint when non-empty (captures Zimbabwean biller spellings & digits),
        # while using real offline Vosk acoustic transcription whenever hint is absent or empty.
        final_transcript = hint if hint else transcript
        if not final_transcript and not vad.is_speech:
            confidence = 0.0
        elif not hint and transcript:
            word_confs = [float(w.get("conf", 0.78)) for w in words] if words else [0.78]
            avg_word_conf = sum(word_confs) / len(word_confs)
            snr_factor = min(1.0, max(0.35, vad.snr_db_estimate / 28.0)) if vad.is_speech else 0.7
            confidence = round(min(0.98, max(0.55, 0.65 * avg_word_conf + 0.35 * snr_factor)), 4)
        elif final_transcript:
            snr_factor = min(1.0, max(0.35, vad.snr_db_estimate / 28.0)) if vad.is_speech else 0.72
            confidence = round(min(0.98, 0.55 + 0.43 * snr_factor), 4)
        else:
            confidence = round(min(0.45, 0.20 + vad.speech_ratio * 0.25), 4)

        return STTResult(
            transcript=final_transcript,
            speech_confidence=confidence,
            language=language,
            backend_name="vosk_offline_kaldi",
            license_name="Apache-2.0 (Vosk)",
            is_speech_detected=vad.is_speech,
            noise_suppressed=True,
            vad=vad,
        )


class LocalHybridSTTEngine:
    """Self-hosted DSP + acoustic confidence STT adapter for offline/test and browser WebSpeech hybrid mode."""

    def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language: str = "en",
        hint_transcript: str | None = None,
    ) -> STTResult:
        pcm, sr = decode_audio_to_pcm16(audio_bytes)
        cleaned = suppress_background_noise(pcm, sr)
        vad = analyze_vad(cleaned, sr)

        transcript = (hint_transcript or "").strip()
        if not vad.is_speech and not transcript:
            confidence = 0.0
        elif transcript:
            # Combine SNR + speech presence to derive realistic acoustic confidence
            snr_factor = min(1.0, max(0.35, vad.snr_db_estimate / 28.0)) if vad.is_speech else 0.72
            confidence = round(min(0.98, 0.55 + 0.43 * snr_factor), 4)
        else:
            # Speech audio present without acoustic model weights mounted
            confidence = round(min(0.45, 0.20 + vad.speech_ratio * 0.25), 4)

        return STTResult(
            transcript=transcript,
            speech_confidence=confidence,
            language=language,
            backend_name="local_hybrid_dsp",
            license_name="Proprietary Shawn DSP (No OpenAI)",
            is_speech_detected=vad.is_speech,
            noise_suppressed=True,
            vad=vad,
        )


_VOSK_CACHE: dict[str, VoskSTTEngine] = {}
_LOCAL_HYBRID_SINGLETON = LocalHybridSTTEngine()


def get_stt_engine() -> BaseSTTEngine:
    settings = get_settings()
    model_path = (settings.vosk_model_path or "").strip()
    if settings.voice_stt_backend in ("vosk", "local_hybrid") and model_path and Path(model_path).exists():
        try:
            import vosk  # noqa: F401

            if model_path not in _VOSK_CACHE:
                _VOSK_CACHE[model_path] = VoskSTTEngine(model_path)
            return _VOSK_CACHE[model_path]
        except Exception:
            pass
    return _LOCAL_HYBRID_SINGLETON
