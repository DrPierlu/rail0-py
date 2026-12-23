"""Python SDK for the RAIL0 stablecoin payment gateway.

The request and response types are in ``rail0.resources.requests`` and ``rail0.resources.types``.
"""

from .amounts import (
    format_amount,
    to_base_units,
)
from .client import (
    Rail0Client,
)
from .core.backoff import (
    throttle_delay,
)
from .core.error import (
    PayoutSubmitError,
    Rail0ApiError,
    describe_error,
)
from .core.http import (
    LogEntry,
    Logger,
    debug_logger,
)
from .crypto import (
    PrivateKey,
    Signature,
    address_from_private_key,
    personal_sign,
)
from .dispute_reasons import (
    DISPUTE_CLOSE_REASONS,
    DISPUTE_OPEN_REASONS,
    DISPUTE_SYSTEM_CLOSE_REASONS,
    NO_DISPUTE_REASON,
    UNRECOGNIZED_DISPUTE_REASON,
    DisputeReason,
    lookup_dispute_reason,
)
from .resources.auth import (
    LOGIN_STATEMENT,
    REVOKE_ALL_STATEMENT,
    WALLET_LINK_STATEMENT,
    build_siwe_message,
)
from .resources.chains import (
    resolve_chain,
)
from .resources.payout_destinations import (
    PAYOUT_DETAILS_CONFIRMATION,
    PAYOUT_DETAILS_CONFIRMATION_VERSION,
)
from .signing import (
    sign_payment,
    sign_payout_transaction,
    sign_receive_with_authorization,
    sign_refund,
    sign_signing_payload,
    sign_transaction,
    sign_transfer_with_authorization,
)
from .stablecoins import (
    ChainStablecoins,
    StablecoinInfo,
    chain_info,
    eip2612_tokens,
    eip3009_tokens,
    stablecoins,
)
from .tx_verify import (
    RAIL0_FUNCTION_SIGNATURES,
    RAIL0_SELECTORS,
    RefusedToSignError,
    verify_payout_transaction,
    verify_signing_payload,
    verify_unsigned_transaction,
)
from .webhook_signature import (
    WEBHOOK_SIGNATURE_HEADER,
    WEBHOOK_SIGNATURE_PREVIOUS_HEADER,
    WEBHOOK_TIMESTAMP_HEADER,
    WEBHOOK_TOLERANCE_SECONDS,
    WEBHOOK_TOPIC_HEADER,
    expected_webhook_signature,
    verify_webhook_signature,
)

__all__ = [
    "ChainStablecoins",
    "DISPUTE_CLOSE_REASONS",
    "DISPUTE_OPEN_REASONS",
    "DISPUTE_SYSTEM_CLOSE_REASONS",
    "DisputeReason",
    "LOGIN_STATEMENT",
    "LogEntry",
    "Logger",
    "NO_DISPUTE_REASON",
    "PAYOUT_DETAILS_CONFIRMATION",
    "PAYOUT_DETAILS_CONFIRMATION_VERSION",
    "PayoutSubmitError",
    "PrivateKey",
    "RAIL0_FUNCTION_SIGNATURES",
    "RAIL0_SELECTORS",
    "REVOKE_ALL_STATEMENT",
    "Rail0ApiError",
    "Rail0Client",
    "RefusedToSignError",
    "Signature",
    "StablecoinInfo",
    "UNRECOGNIZED_DISPUTE_REASON",
    "WALLET_LINK_STATEMENT",
    "WEBHOOK_SIGNATURE_HEADER",
    "WEBHOOK_SIGNATURE_PREVIOUS_HEADER",
    "WEBHOOK_TIMESTAMP_HEADER",
    "WEBHOOK_TOLERANCE_SECONDS",
    "WEBHOOK_TOPIC_HEADER",
    "address_from_private_key",
    "build_siwe_message",
    "chain_info",
    "debug_logger",
    "describe_error",
    "eip2612_tokens",
    "eip3009_tokens",
    "expected_webhook_signature",
    "format_amount",
    "lookup_dispute_reason",
    "personal_sign",
    "resolve_chain",
    "sign_payment",
    "sign_payout_transaction",
    "sign_receive_with_authorization",
    "sign_refund",
    "sign_signing_payload",
    "sign_transaction",
    "sign_transfer_with_authorization",
    "stablecoins",
    "throttle_delay",
    "to_base_units",
    "verify_payout_transaction",
    "verify_signing_payload",
    "verify_unsigned_transaction",
    "verify_webhook_signature",
]
