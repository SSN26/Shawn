export const MOBILE_API_BASE = process.env.EXPO_PUBLIC_SHAWN_API_URL || "http://localhost:8000";

export type ShawnLanguage = "en" | "sn" | "nd";

export const LANGUAGE_LABELS: Record<ShawnLanguage, string> = {
  en: "English",
  sn: "ChiShona",
  nd: "isiNdebele",
};

export interface PendingPaymentSummary {
  transaction_id: string;
  transaction_reference: string;
  recipient_institution: string;
  account_reference: string;
  amount: string;
  currency: string;
  platform_fee: string;
  total_payable: string;
  requires_pin: boolean;
}

export function validatePinFormat(pin: string): boolean {
  return /^\d{4,6}$/.test(pin.trim());
}

export async function mobileApiFetch<T>(
  path: string,
  options: RequestInit & { token?: string } = {}
): Promise<T> {
  const { token, headers, ...rest } = options;
  const reqHeaders: Record<string, string> = {
    ...(rest.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
    ...(headers as Record<string, string> | undefined),
  };
  if (token) reqHeaders["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${MOBILE_API_BASE}${path}`, { ...rest, headers: reqHeaders });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }
  return (await res.json()) as T;
}
