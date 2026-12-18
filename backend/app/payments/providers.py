"""Sandbox Payment Service Provider (PSP) adapters (EcoCash, Paynow, ZimSwitch/Bank)."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


@dataclass
class ProviderChargeResult:
    status: str  # SUCCEEDED, PENDING_WEBHOOK, FAILED
    provider_reference: str
    response_code: str
    message: str


class BasePaymentProvider(Protocol):
    code: str

    def charge(
        self,
        *,
        transaction_reference: str,
        amount: Decimal,
        currency: str,
        account_reference: str,
        simulate_outcome: str | None = None,
    ) -> ProviderChargeResult:
        ...

    def refund(
        self,
        *,
        provider_reference: str,
        amount: Decimal,
        currency: str,
    ) -> ProviderChargeResult:
        ...


class SandboxPSPAdapter:
    """Explicitly sandbox-only PSP simulator for EcoCash, Paynow, and ZimSwitch rails."""

    def __init__(self, code: str, display_name: str) -> None:
        self.code = code
        self.display_name = display_name

    def charge(
        self,
        *,
        transaction_reference: str,
        amount: Decimal,
        currency: str,
        account_reference: str,
        simulate_outcome: str | None = None,
    ) -> ProviderChargeResult:
        prov_ref = f"{self.code.upper()[:4]}-{secrets.token_hex(6).upper()}"

        if simulate_outcome == "insufficient_funds":
            return ProviderChargeResult(
                status="FAILED",
                provider_reference=prov_ref,
                response_code="ERR_INSUFFICIENT_FUNDS",
                message=f"[{self.display_name} Sandbox] Insufficient balance on funding instrument.",
            )
        if simulate_outcome == "timeout":
            return ProviderChargeResult(
                status="FAILED",
                provider_reference=prov_ref,
                response_code="ERR_PROVIDER_TIMEOUT",
                message=f"[{self.display_name} Sandbox] Upstream PSP gateway timed out.",
            )
        if simulate_outcome == "network_error":
            return ProviderChargeResult(
                status="FAILED",
                provider_reference=prov_ref,
                response_code="ERR_NETWORK_INTERRUPTION",
                message=f"[{self.display_name} Sandbox] Network interruption before provider confirmation.",
            )
        if simulate_outcome == "delayed_webhook":
            return ProviderChargeResult(
                status="PENDING_WEBHOOK",
                provider_reference=prov_ref,
                response_code="PENDING_CONFIRMATION",
                message=f"[{self.display_name} Sandbox] Payment accepted; awaiting verified async webhook confirmation.",
            )
        return ProviderChargeResult(
            status="SUCCEEDED",
            provider_reference=prov_ref,
            response_code="00_SANDBOX_APPROVED",
            message=f"[{self.display_name} Sandbox] Confirmed settlement of {amount} {currency} for {account_reference}.",
        )

    def refund(
        self,
        *,
        provider_reference: str,
        amount: Decimal,
        currency: str,
    ) -> ProviderChargeResult:
        refund_ref = f"RFN-{secrets.token_hex(5).upper()}"
        return ProviderChargeResult(
            status="SUCCEEDED",
            provider_reference=refund_ref,
            response_code="00_SANDBOX_REFUNDED",
            message=f"[{self.display_name} Sandbox] Refunded {amount} {currency} against {provider_reference}.",
        )


SANDBOX_PROVIDERS: dict[str, SandboxPSPAdapter] = {
    "ecocash_sandbox": SandboxPSPAdapter("ecocash_sandbox", "EcoCash"),
    "paynow_sandbox": SandboxPSPAdapter("paynow_sandbox", "Paynow Zimbabwe"),
    "zimswitch_sandbox": SandboxPSPAdapter("zimswitch_sandbox", "ZimSwitch / Bank Rail"),
}


def get_provider_adapter(provider_code: str) -> SandboxPSPAdapter:
    return SANDBOX_PROVIDERS.get(provider_code, SANDBOX_PROVIDERS["paynow_sandbox"])
