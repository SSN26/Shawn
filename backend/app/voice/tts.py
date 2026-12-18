"""Self-hosted Text-to-Speech (TTS) adapters: Piper (MIT) and LocalSynth WAV synthesizer."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

from app.core.config import get_settings
from app.voice.audio_dsp import encode_pcm16_to_wav


@dataclass
class TTSResult:
    audio_wav_bytes: bytes
    duration_ms: int
    sample_rate: int
    language: str
    backend_name: str
    license_name: str


class BaseTTSEngine(Protocol):
    def synthesize(self, text: str, *, language: str = "en") -> TTSResult:
        ...


class PiperTTSEngine:
    """Self-hosted Piper neural TTS adapter (MIT license)."""

    def __init__(self, model_path: str, piper_binary: str = "piper") -> None:
        self.model_path = model_path
        self.piper_binary = piper_binary

    def synthesize(self, text: str, *, language: str = "en") -> TTSResult:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            out_path = Path(tmp.name)
        try:
            subprocess.run(
                [self.piper_binary, "--model", self.model_path, "--output_file", str(out_path)],
                input=text.encode("utf-8"),
                check=True,
                capture_output=True,
                timeout=20,
            )
            wav_bytes = out_path.read_bytes()
            return TTSResult(
                audio_wav_bytes=wav_bytes,
                duration_ms=max(200, len(text) * 55),
                sample_rate=22050,
                language=language,
                backend_name="piper_tts",
                license_name="MIT",
            )
        finally:
            if out_path.exists():
                out_path.unlink(missing_ok=True)


class LocalSynthTTSEngine:
    """Self-contained deterministic WAV audio synthesizer for offline/CI environments."""

    LANG_BASE_FREQ = {"en": 210.0, "sn": 195.0, "nd": 185.0}

    def synthesize(self, text: str, *, language: str = "en") -> TTSResult:
        sample_rate = 16000
        words = max(1, len(text.split()))
        duration_sec = min(4.0, max(0.35, words * 0.12))
        t = np.linspace(0.0, duration_sec, int(sample_rate * duration_sec), endpoint=False)
        base_f = self.LANG_BASE_FREQ.get(language, 200.0)
        envelope = np.sin(np.pi * np.linspace(0.0, 1.0, len(t))) ** 0.5
        prosody = 1.0 + 0.08 * np.sin(2.0 * np.pi * 3.0 * t)
        waveform = 0.25 * envelope * (
            0.7 * np.sin(2.0 * np.pi * base_f * prosody * t)
            + 0.3 * np.sin(2.0 * np.pi * (base_f * 2.0) * t)
        )
        pcm = (waveform * 32767.0).astype(np.int16)
        wav_bytes = encode_pcm16_to_wav(pcm, sample_rate=sample_rate)
        return TTSResult(
            audio_wav_bytes=wav_bytes,
            duration_ms=int(duration_sec * 1000),
            sample_rate=sample_rate,
            language=language,
            backend_name="local_synth_wav",
            license_name="Proprietary Shawn DSP (No OpenAI)",
        )


class WindowsSAPITTSEngine:
    """Offline Windows COM SAPI speech synthesizer producing spoken WAV audio (no OpenAI)."""

    def synthesize(self, text: str, *, language: str = "en") -> TTSResult:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            out_path = Path(tmp.name)
        try:
            # Strip risky chars and use single-quoted PowerShell literal so '$' is never expanded
            clean_text = " ".join(text.replace('"', "").replace("`", "").replace("\r", " ").replace("\n", " ").split())[:500]
            ps_literal = clean_text.replace("'", "''")
            out_literal = str(out_path).replace("'", "''")
            ps_script = (
                f"$s = New-Object -ComObject SAPI.SpFileStream; "
                f"$v = New-Object -ComObject SAPI.SpVoice; "
                f"$v.Rate = 1; "
                f"$s.Open('{out_literal}', 3); "
                f"$v.AudioOutputStream = $s; "
                f"$v.Speak('{ps_literal}') | Out-Null; "
                f"$s.Close()"
            )
            subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
                check=True,
                capture_output=True,
                timeout=15,
            )
            wav_bytes = out_path.read_bytes()
            sr = 22050
            duration_ms = max(350, len(clean_text) * 55)
            try:
                with wave.open(str(out_path), "rb") as wf:
                    sr = wf.getframerate()
                    if sr > 0:
                        duration_ms = int((wf.getnframes() / sr) * 1000)
            except Exception:
                pass
            return TTSResult(
                audio_wav_bytes=wav_bytes,
                duration_ms=max(250, duration_ms),
                sample_rate=sr,
                language=language,
                backend_name="windows_sapi_tts",
                license_name="Windows Offline SAPI (No OpenAI)",
            )
        except Exception:
            return LocalSynthTTSEngine().synthesize(text, language=language)
        finally:
            if out_path.exists():
                out_path.unlink(missing_ok=True)


def get_tts_engine() -> BaseTTSEngine:
    settings = get_settings()
    if settings.voice_tts_backend == "piper" and settings.piper_model_path and Path(settings.piper_model_path).exists():
        return PiperTTSEngine(settings.piper_model_path)
    if settings.voice_tts_backend == "windows_sapi" or (settings.voice_tts_backend == "local_synth" and sys.platform == "win32"):
        return WindowsSAPITTSEngine()
    return LocalSynthTTSEngine()
