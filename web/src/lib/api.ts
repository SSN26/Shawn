export const API_BASE =
  process.env.NEXT_PUBLIC_SHAWN_API_URL ||
  (typeof window !== "undefined"
    ? `${window.location.protocol}//${window.location.hostname}:8085`
    : "http://127.0.0.1:8085");

function formatApiErrorDetail(detail: unknown, fallback: string): string {
  if (!detail) return fallback;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const parts = detail
      .map((item) => {
        if (typeof item === "string") return item;
        if (item && typeof item === "object") {
          const obj = item as { loc?: unknown[]; msg?: unknown };
          const field = Array.isArray(obj.loc) ? String(obj.loc[obj.loc.length - 1] ?? "") : "";
          const msg = typeof obj.msg === "string" ? obj.msg.replace(/^Value error,\s*/i, "") : "";
          if (field && msg) return `${field}: ${msg}`;
          if (msg) return msg;
        }
        return "";
      })
      .filter(Boolean);
    if (parts.length > 0) return parts.join(" • ");
  }
  if (typeof detail === "object") {
    const obj = detail as { message?: unknown; error?: unknown };
    if (typeof obj.message === "string") return obj.message;
    if (typeof obj.error === "string") return obj.error;
    return JSON.stringify(detail);
  }
  return String(detail);
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { token?: string } = {}
): Promise<T> {
  const { token, headers, ...rest } = options;
  const mergedHeaders: Record<string, string> = {
    ...(rest.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
    ...(headers as Record<string, string> | undefined),
  };
  if (token) {
    mergedHeaders["Authorization"] = `Bearer ${token}`;
  }
  const res = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers: mergedHeaders,
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(formatApiErrorDetail(errBody?.detail, `Request failed (${res.status})`));
  }
  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("text/csv")) {
    return (await res.text()) as unknown as T;
  }
  return (await res.json()) as T;
}

/** Resample Float32 audio to targetSampleRate (16kHz) and encode as 16-bit mono RIFF WAV Blob. */
export function encodeFloat32ToWavBlob(
  samples: Float32Array,
  inputSampleRate = 16000,
  targetSampleRate = 16000
): Blob {
  let outputSamples = samples;
  if (inputSampleRate > 0 && inputSampleRate !== targetSampleRate && samples.length > 0) {
    const ratio = inputSampleRate / targetSampleRate;
    const newLength = Math.max(1, Math.round(samples.length / ratio));
    const resampled = new Float32Array(newLength);
    for (let i = 0; i < newLength; i++) {
      const pos = i * ratio;
      const idx = Math.floor(pos);
      const frac = pos - idx;
      const s0 = samples[idx] ?? 0;
      const s1 = samples[Math.min(idx + 1, samples.length - 1)] ?? s0;
      resampled[i] = s0 + (s1 - s0) * frac;
    }
    outputSamples = resampled;
  }

  const buffer = new ArrayBuffer(44 + outputSamples.length * 2);
  const view = new DataView(buffer);

  const writeStr = (offset: number, str: string) => {
    for (let i = 0; i < str.length; i++) view.setUint8(offset + i, str.charCodeAt(i));
  };

  writeStr(0, "RIFF");
  view.setUint32(4, 36 + outputSamples.length * 2, true);
  writeStr(8, "WAVE");
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, targetSampleRate, true);
  view.setUint32(28, targetSampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, "data");
  view.setUint32(40, outputSamples.length * 2, true);

  let offset = 44;
  for (let i = 0; i < outputSamples.length; i++) {
    const s = Math.max(-1, Math.min(1, outputSamples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
    offset += 2;
  }
  return new Blob([view], { type: "audio/wav" });
}
