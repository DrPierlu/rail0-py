"""Hand-written types: request bodies, signing payloads and pagination.

What the gateway's OpenAPI does not name. The response types are generated, in ``types.py``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Generic, Literal, Required, TypedDict, TypeVar

if TYPE_CHECKING:
    from .types import EmailNotificationTopic, PaymentMode, RefundReason, WebhookTopic

T = TypeVar("T")

Address = str
"""Ethereum address: 0x and 40 hex digits, any case."""

Bytes32 = str
"""0x and 64 hex digits."""

Uint256String = str
"""An integer as a decimal string, so that no precision is lost."""

TransactionOperation = Literal["authorize", "charge", "capture", "void", "release", "refund"]
"""The operations of the generic prepare/submit routes. A stored transaction can also be a
``dispute`` or a ``close_dispute``: see ``StoredTransactionOperation``."""

# ── Signing ──────────────────────────────────────────────────────────


class EIP712Domain(TypedDict):
    """EIP-712 domain of the token contract (not of RAIL0)."""

    name: str
    version: str
    chainId: int
    verifyingContract: Address


# Functional form: "from" is a Python keyword, and it is the key on the wire.
EIP3009Message = TypedDict(
    "EIP3009Message",
    {
        "from": Address,
        "to": Address,
        "value": Uint256String,
        "validAfter": Uint256String,
        "validBefore": Uint256String,
        "nonce": Bytes32,
    },
)


class SigningPayload(TypedDict):
    """The EIP-712 typed data to sign: with ``sign_signing_payload``, or by passing it verbatim
    to a wallet's ``eth_signTypedData_v4``."""

    domain: EIP712Domain
    types: dict[str, Any]
    primaryType: str
    message: EIP3009Message


# ── Request bodies ───────────────────────────────────────────────────


class CreatePaymentRequest(TypedDict, total=False):
    chain_id: Required[int]
    mode: Required[PaymentMode]
    amount: Required[str]
    """Human decimal, e.g. ``"10.50"``: the gateway converts it to base units."""
    token: Required[Address]
    payer: Required[Address]
    payee: Required[Address]
    description: str
    metadata: dict[str, Any]
    reference: str
    """The payment's id in the merchant's own system, at most 128 characters. Not unique."""
    reference_origin: str
    """The system the reference comes from: a lowercase slug. Needs a reference."""


class UpdatePaymentRequest(TypedDict, total=False):
    """At least one field. ``None`` or ``""`` clears it. Off-chain only: no money moves."""

    description: str | None
    """At most 255 characters. Either party."""
    merchant_note: str | None
    """At most 2000 characters. The payee's own: the payer never sees it."""
    reference: str | None
    """Payee only. Clearing it clears its origin."""
    reference_origin: str | None


class PayerSignatureRequest(TypedDict):
    signature: str


class SubmitTransactionRequest(TypedDict):
    signed_transaction: str


class SubmitByHashRequest(TypedDict):
    transaction_hash: str


# "from" again: see EIP3009Message.
PrepareRequest = TypedDict(
    "PrepareRequest",
    {
        "amount": str,
        "signature": str,
        "from": Address,
        "reason": "RefundReason",
        "note": str,
    },
    total=False,
)
"""Body of a prepare. ``amount`` (human decimal): capture and refund. ``signature``: refund,
phase 2. ``from``: release. ``reason`` and ``note`` (at most 255 characters): refund, stored by
phase 2, so send them there."""


class UpdateAccountRequest(TypedDict, total=False):
    """At least one field."""

    name: str
    email: str
    priority_tip: bool
    """False: the account's own transactions tip the chain's minimum."""
    authorization_ttl: int | None
    """Capture window of NEW payments, in seconds. None: the gateway default."""
    refund_ttl: int | None
    """Refund and dispute window of NEW payments, in seconds. None: the gateway default."""
    email_notifications: list[EmailNotificationTopic] | None
    """The topics emailed. ``[]``: no mail. None: the default set."""


class CreateWalletRequest(TypedDict, total=False):
    address: Required[Address]
    message: Required[str]
    """The signed EIP-4361 message: see ``auth.prove_address``."""
    signature: Required[str]
    label: str


class UpdateWalletRequest(TypedDict, total=False):
    label: str
    active: bool


class AddWalletTokenRequest(TypedDict, total=False):
    chain_id: Required[int]
    token: Required[Address]
    default: bool
    """At most one default per wallet: setting it clears the others."""


class CreateWebhookRequest(TypedDict):
    name: str
    callback_url: str
    topics: list[WebhookTopic]
    """Two webhooks with the same ``callback_url`` may not share a topic (409)."""


class UpdateWebhookRequest(TypedDict, total=False):
    name: str
    callback_url: str
    topics: list[WebhookTopic]
    """REPLACES the set."""


class CreatePayoutDestinationRequest(TypedDict, total=False):
    """A deposit address at a venue, for ONE chain and ONE token.

    State the venue's minimum: exactly one of ``min_amount`` and ``no_minimum``.
    """

    wallet_id: Required[str]
    """The wallet (uuid or address) that pays it. Must be the session's own."""
    chain_id: Required[int]
    token: Required[Address]
    address: Required[Address]
    label: Required[str]
    """Unique in the account, case-insensitive."""
    confirm_details: Required[Literal[True]]
    """The merchant's statement of ``PAYOUT_DETAILS_CONFIRMATION``. Never set it for them."""
    min_amount: Uint256String
    """The venue's minimum deposit, in base units."""
    no_minimum: Literal[True]
    """The merchant states that the venue has no minimum."""


class UpdatePayoutDestinationRequest(TypedDict, total=False):
    label: str
    active: bool
    min_amount: Uint256String
    no_minimum: Literal[True]
    confirm_details: bool
    """Required, and True, with a change of ``min_amount`` or ``no_minimum``."""


class PreparePayoutRequest(TypedDict, total=False):
    destination_id: Required[str]
    purpose: Literal["proof", "payout"]
    """``proof``: the small transfer that verifies a destination. Default: ``payout``."""
    amount: str
    """Human decimal, or ``"all"``: the balance minus the reserves. Not with a proof."""
    keep_refund_reserve: bool
    """Default True. False moves the money kept for refunds too: a refund may then fail."""
    keep_gas_reserve: bool
    """Default True."""


# ── Pagination ───────────────────────────────────────────────────────


class PageLinks(TypedDict, total=False):
    """Relative to the requested URL. All absent on an empty collection."""

    first: str
    prev: str
    next: str
    last: str


class PageMeta(TypedDict, total=False):
    page: Required[int]
    per_page: Required[int]
    total: Required[int]
    """Items in the collection. On a cursor page, only the items of the page."""
    total_pages: Required[int]
    links: Required[PageLinks]
    next_cursor: str
    """Cursor paging: pass it back as ``after``. Absent on the last page."""


class PaginatedResponse(TypedDict, Generic[T]):
    data: list[T]
    meta: PageMeta
