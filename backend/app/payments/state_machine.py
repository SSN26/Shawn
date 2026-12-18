"""Deterministic 11-state payment transaction state machine."""

from __future__ import annotations

from app.models.common import TransactionStatus


ALLOWED_TRANSITIONS: dict[TransactionStatus, set[TransactionStatus]] = {
    TransactionStatus.CREATED: {
        TransactionStatus.VALIDATING,
        TransactionStatus.CANCELLED,
    },
    TransactionStatus.VALIDATING: {
        TransactionStatus.AWAITING_AUTHORIZATION,
        TransactionStatus.FAILED,
        TransactionStatus.CANCELLED,
    },
    TransactionStatus.AWAITING_AUTHORIZATION: {
        TransactionStatus.AUTHORIZED,
        TransactionStatus.CANCELLED,
        TransactionStatus.FAILED,
    },
    TransactionStatus.AUTHORIZED: {
        TransactionStatus.PROCESSING,
        TransactionStatus.CANCELLED,
    },
    TransactionStatus.PROCESSING: {
        TransactionStatus.SUCCESSFUL,
        TransactionStatus.FAILED,
    },
    TransactionStatus.SUCCESSFUL: {
        TransactionStatus.REVERSED,
        TransactionStatus.REFUND_PENDING,
    },
    TransactionStatus.REFUND_PENDING: {
        TransactionStatus.REFUNDED,
        TransactionStatus.FAILED,
    },
    TransactionStatus.FAILED: set(),
    TransactionStatus.CANCELLED: set(),
    TransactionStatus.REVERSED: set(),
    TransactionStatus.REFUNDED: set(),
}


class IllegalStateTransitionError(ValueError):
    """Raised when attempting an invalid transaction state transition."""


def assert_transition(current: str, target: TransactionStatus) -> str:
    """Validate and return target state value or raise IllegalStateTransitionError."""
    cur_enum = TransactionStatus(current)
    allowed = ALLOWED_TRANSITIONS.get(cur_enum, set())
    if target not in allowed:
        raise IllegalStateTransitionError(
            f"Illegal transaction state transition: {cur_enum.value} -> {target.value}"
        )
    return target.value
