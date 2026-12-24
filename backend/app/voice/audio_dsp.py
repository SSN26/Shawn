"""Digital Signal Processing (DSP) for Shawn voice pipeline: WAV parsing, VAD, and noise suppression."""

from __future__ import annotations

import io
import wave
from dataclasses import dataclass

import numpy as np


@dataclass
class VADResult:
    is_speech: bool
    speech_ratio: float
    rms_energy: float
    peak_amplitude: float
    snr_db_estimate: float
    duration_ms: int
    frame_count: int


def decode_audio_to_pcm16(audio_bytes: bytes, default_sample_rate: int = 16000) -> tuple[np.ndarray, int]:
    """Decode WAV or raw PCM16 little-endian bytes into normalized int16 numpy array and sample rate."""
    if len(audio_bytes) >= 12 and audio_bytes[:4] == b"RIFF" and audio_bytes[8:12] == b"WAVE":
        with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
            sample_rate = wf.getframerate()
            channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            frames = wf.readframes(wf.getnframes())
            if sampwidth != 2:
                raise ValueError(f"Unsupported sample width: {sampwidth * 8}-bit; expected 16-bit PCM.")
            pcm = np.frombuffer(frames, dtype=np.int16)
            if channels > 1:
                pcm = pcm.reshape(-1, channels).mean(axis=1).astype(np.int16)
            return pcm, sample_rate

    # Raw PCM16 mono fallback
    even_len = len(audio_bytes) - (len(audio_bytes) % 2)
    pcm = np.frombuffer(audio_bytes[:even_len], dtype=np.int16)
    return pcm, default_sample_rate


def encode_pcm16_to_wav(pcm: np.ndarray, sample_rate: int = 16000) -> bytes:
    """Encode int16 mono numpy array into standard RIFF WAV bytes."""
    buf = io.BytesIO()
    clipped = np.clip(pcm, -32768, 32767).astype(np.int16)
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(clipped.tobytes())
    return buf.getvalue()


def suppress_background_noise(pcm: np.ndarray, sample_rate: int = 16000) -> np.ndarray:
    """Apply DC removal, vectorized high-pass filter, gentle AGC normalization, and soft noise gating."""
    if pcm.size == 0:
        return pcm
    signal = pcm.astype(np.float32)
    signal = signal - np.mean(signal)

    # Vectorized first-order high-pass filter via scipy (attenuates <80 Hz hum quickly)
    try:
        from scipy.signal import lfilter

        alpha = 0.96
        filtered = lfilter([alpha, -alpha], [1.0, -alpha], signal).astype(np.float32)
    except Exception:
        filtered = signal

    # Automatic Gain Control (AGC) boost for quiet laptop/headset mics without amplifying pure silence
    peak = float(np.max(np.abs(filtered))) if filtered.size > 0 else 0.0
    if 140.0 < peak < 9000.0:
        boost = min(12.0, 12000.0 / peak)
        filtered = filtered * boost

    # Soft frame-wise spectral gating against lowest-15% noise floor (never crushing faint speech)
    frame_size = max(160, int(sample_rate * 0.02))
    n_frames = max(1, len(filtered) // frame_size)
    if n_frames >= 4:
        trimmed = filtered[: n_frames * frame_size].reshape(n_frames, frame_size)
        frame_rms = np.sqrt(np.mean(trimmed**2, axis=1))
        noise_floor = float(np.percentile(frame_rms, 15))
        gate_threshold = max(noise_floor * 1.35, 30.0)
        gain = np.where(frame_rms >= gate_threshold, 1.0, 0.35).astype(np.float32)
        gated = (trimmed * gain[:, None]).reshape(-1)
        remainder = filtered[n_frames * frame_size :]
        out = np.concatenate([gated, remainder * 0.5])
    else:
        out = filtered
    return np.clip(out, -32768, 32767).astype(np.int16)


def analyze_vad(pcm: np.ndarray, sample_rate: int = 16000, energy_threshold: float = 120.0) -> VADResult:
    """Run frame-level Voice Activity Detection (energy + zero-crossing rate)."""
    if pcm.size == 0:
        return VADResult(
            is_speech=False,
            speech_ratio=0.0,
            rms_energy=0.0,
            peak_amplitude=0.0,
            snr_db_estimate=0.0,
            duration_ms=0,
            frame_count=0,
        )

    signal = pcm.astype(np.float32)
    frame_size = max(160, int(sample_rate * 0.02))  # 20ms frames
    n_frames = max(1, len(signal) // frame_size)
    trimmed = signal[: n_frames * frame_size].reshape(n_frames, frame_size)

    frame_rms = np.sqrt(np.mean(trimmed**2, axis=1))
    signs = np.sign(trimmed)
    zcr = np.mean(np.abs(np.diff(signs, axis=1)) > 0, axis=1) if frame_size > 1 else np.zeros(n_frames)

    speech_frames = (frame_rms > energy_threshold) & (zcr < 0.45)
    speech_ratio = float(np.mean(speech_frames))
    overall_rms = float(np.sqrt(np.mean(signal**2)))
    peak = float(np.max(np.abs(signal)))

    noise_floor = float(np.percentile(frame_rms, 15)) + 1.0
    speech_peak_rms = float(np.percentile(frame_rms, 90)) + 1.0
    snr_db = float(20.0 * np.log10(speech_peak_rms / noise_floor))

    duration_ms = int((len(signal) / max(1, sample_rate)) * 1000)
    return VADResult(
        is_speech=speech_ratio >= 0.08 or overall_rms > energy_threshold * 1.3,
        speech_ratio=round(speech_ratio, 4),
        rms_energy=round(overall_rms, 2),
        peak_amplitude=round(peak, 2),
        snr_db_estimate=round(max(0.0, snr_db), 2),
        duration_ms=duration_ms,
        frame_count=n_frames,
    )


def detect_barge_in(pcm: np.ndarray, sample_rate: int = 16000) -> bool:
    """Detect user speech interruption while Shawn TTS is playing."""
    vad = analyze_vad(pcm, sample_rate=sample_rate, energy_threshold=320.0)
    return vad.is_speech and vad.speech_ratio >= 0.15
