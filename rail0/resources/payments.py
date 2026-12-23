from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Literal, cast

from ..core.http import HttpClient
from ..core.path import path, query
from .requests import (
    CreatePaymentRequest,
    PaginatedResponse,
    PayerSignatureRequest,
    PrepareRequest,
    SubmitByHashRequest,
    SubmitTransactionRequest,
    TransactionOperation,
    UpdatePaymentRequest,
)
from .types import (
    Dispute,
    DisputeStatus,
    Payment,
    PaymentDetail,
    PaymentMode,
    PaymentStatus,
    StoredTransactionOperation,
    Transaction,
    TransactionStatus,
)


def _idempotency(key: str | None) -> dict[str, str] | None:
    return {"Idempotency-Key": key} if key else None


class PaymentsResource:
    """The payment lifecycle.

    Every on-chain operation takes two calls: a prepare returns the ``unsigned_transaction``,
    you sign it (``sign_transaction``) and submit it. The submit answers at once (202): poll
    ``get`` until ``in_flight`` is false. The payee runs them, except a release (payer or
    payee) and a dispute (payer).

    ``idempotency_key`` on a prepare makes a repeat safe: without it, a prepare repeated after
    the first transaction was sent opens a SECOND one. ``id`` is the payment's uuid or its
    ``rail0_id``.
    """

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def create(
        self, params: CreatePaymentRequest, *, idempotency_key: str | None = None
    ) -> PaymentDetail:
        """Create a payment. The answer carries the ``signing_payload`` for the payer.

        The same ``idempotency_key`` returns the payment the first call created.
        """
        return cast(
            PaymentDetail, self._http.post("/payments", params, _idempotency(idempotency_key))
        )

    def list(
        self,
        *,
        status: PaymentStatus | Sequence[PaymentStatus] | None = None,
        mode: PaymentMode | None = None,
        payer: str | None = None,
        payee: str | None = None,
        token: str | None = None,
        chain_id: int | None = None,
        disputed: bool | None = None,
        min_amount: str | None = None,
        max_amount: str | None = None,
        created_from: str | None = None,
        created_to: str | None = None,
        rail0_id: str | None = None,
        reference: str | None = None,
        reference_origin: str | None = None,
        operation: StoredTransactionOperation | None = None,
        scope: Literal["mine", "all"] | None = None,
        account_id: str | None = None,
        has_error: bool | None = None,
        expiring_within: int | None = None,
        after: str | None = None,
        sort: str | None = None,
        page: int | None = None,
        per_page: int | None = None,
    ) -> PaginatedResponse[Payment]:
        """The session wallet's payments, as payer or payee.

        Several ``status`` match any of them. Amounts are in base units, times ISO-8601.

        Page by number (``page``) or, on a large collection, by cursor: start with
        ``after=""``, then pass ``meta["next_cursor"]``. Not both (422 ``invalid_cursor``).

        ``scope="all"``, and with it ``account_id``, ``has_error`` and ``expiring_within``
        (seconds), is for operators.
        """
        params = {
            "status": status,
            "mode": mode,
            "payer": payer,
            "payee": payee,
            "token": token,
            "chain_id": chain_id,
            "disputed": disputed,
            "min_amount": min_amount,
            "max_amount": max_amount,
            "created_from": created_from,
            "created_to": created_to,
            "rail0_id": rail0_id,
            "reference": reference,
            "reference_origin": reference_origin,
            "operation": operation,
            "scope": scope,
            "account_id": account_id,
            "has_error": has_error,
            "expiring_within": expiring_within,
            "after": after,
            "sort": sort,
            "page": page,
            "per_page": per_page,
        }
        return cast(
            PaginatedResponse[Payment], self._http.get_paginated("/payments" + query(params))
        )

    def get(self, id: str) -> PaymentDetail:
        """The payment with its transactions."""
        return cast(PaymentDetail, self._http.get(path("/payments/{}", id)))

    def update(self, id: str, params: UpdatePaymentRequest) -> PaymentDetail:
        """Change the description, the note or the reference. In any status: nothing on chain."""
        return cast(PaymentDetail, self._http.patch(path("/payments/{}", id), params))

    def sign(self, id: str, params: PayerSignatureRequest) -> PaymentDetail:
        """Store the payer's signature: see ``sign_payment``."""
        return cast(PaymentDetail, self._http.put(path("/payments/{}/sign", id), params))

    def transactions(
        self,
        id: str,
        *,
        operation: StoredTransactionOperation | None = None,
        status: TransactionStatus | Sequence[TransactionStatus] | None = None,
        sort: str | None = None,
        page: int | None = None,
        per_page: int | None = None,
    ) -> PaginatedResponse[Transaction]:
        """The payment's on-chain transactions."""
        params = {
            "operation": operation,
            "status": status,
            "sort": sort,
            "page": page,
            "per_page": per_page,
        }
        return cast(
            PaginatedResponse[Transaction],
            self._http.get_paginated(path("/payments/{}/transactions", id) + query(params)),
        )

    def get_transaction(self, id: str, transaction_id: str) -> Transaction:
        return cast(
            Transaction, self._http.get(path("/payments/{}/transactions/{}", id, transaction_id))
        )

    def redrive(self, id: str, transaction_id: str) -> Transaction:
        """Send again a signed transaction that never reached the chain.

        Only when it is ``redrivable``. The same bytes are sent, so it cannot run twice.
        """
        route = path("/payments/{}/transactions/{}/redrive", id, transaction_id)
        return cast(Transaction, self._http.post(route, {}))

    def disputes(
        self,
        id: str,
        *,
        status: DisputeStatus | None = None,
        sort: str | None = None,
        page: int | None = None,
        per_page: int | None = None,
    ) -> PaginatedResponse[Dispute]:
        """The payment's dispute history."""
        params = {"status": status, "sort": sort, "page": page, "per_page": per_page}
        return cast(
            PaginatedResponse[Dispute],
            self._http.get_paginated(path("/payments/{}/disputes", id) + query(params)),
        )

    # ── Generic prepare / submit ─────────────────────────────────────

    def prepare(
        self,
        id: str,
        operation: TransactionOperation,
        params: PrepareRequest | None = None,
        *,
        idempotency_key: str | None = None,
    ) -> Transaction:
        """Build an operation's unsigned transaction. The methods below are this, by name."""
        return self._prepare(id, path("{}", operation), params, idempotency_key)

    def submit(
        self, id: str, operation: TransactionOperation, params: SubmitTransactionRequest
    ) -> Transaction:
        """Hand over an operation's signed transaction, to be broadcast."""
        return self._submit(id, path("{}", operation), params)

    def submit_by_hash(
        self, id: str, operation: TransactionOperation, params: SubmitByHashRequest
    ) -> Transaction:
        """Report a transaction the wallet broadcast itself."""
        return self._submit(id, path("{}/submitted", operation), params)

    def _prepare(self, id: str, route: str, params: Any, key: str | None) -> Transaction:
        url = path("/payments/{}/", id) + f"{route}/prepare"
        return cast(Transaction, self._http.post(url, params, _idempotency(key)))

    def _submit(
        self, id: str, route: str, params: SubmitTransactionRequest | SubmitByHashRequest
    ) -> Transaction:
        return cast(Transaction, self._http.post(path("/payments/{}/", id) + route, params))

    # ── Payee ────────────────────────────────────────────────────────

    def authorize_prepare(self, id: str, *, idempotency_key: str | None = None) -> Transaction:
        """Hold the payer's funds in escrow."""
        return self._prepare(id, "authorize", None, idempotency_key)

    def authorize(self, id: str, params: SubmitTransactionRequest) -> Transaction:
        return self._submit(id, "authorize", params)

    def charge_prepare(self, id: str, *, idempotency_key: str | None = None) -> Transaction:
        """Take the payment in one step, without an escrow."""
        return self._prepare(id, "charge", None, idempotency_key)

    def charge(self, id: str, params: SubmitTransactionRequest) -> Transaction:
        return self._submit(id, "charge", params)

    def capture_prepare(
        self, id: str, amount: str, *, idempotency_key: str | None = None
    ) -> Transaction:
        """Take escrowed funds, all or in part. ``amount`` is a human decimal, ``"10.50"``."""
        return self._prepare(id, "capture", {"amount": amount}, idempotency_key)

    def capture(self, id: str, params: SubmitTransactionRequest) -> Transaction:
        return self._submit(id, "capture", params)

    def void_prepare(self, id: str, *, idempotency_key: str | None = None) -> Transaction:
        """Return the escrow to the payer. Only while nothing was captured."""
        return self._prepare(id, "void", None, idempotency_key)

    def void(self, id: str, params: SubmitTransactionRequest) -> Transaction:
        return self._submit(id, "void", params)

    def refund_prepare(
        self, id: str, params: PrepareRequest, *, idempotency_key: str | None = None
    ) -> Transaction:
        """Refund, in two phases.

        1. ``{"amount": "10.00"}`` returns a ``signing_payload``: sign it with ``sign_refund``.
        2. The same with ``"signature"`` returns the transaction to sign and submit. Send
           ``reason`` and ``note`` here.
        """
        return self._prepare(id, "refund", params, idempotency_key)

    def refund(self, id: str, params: SubmitTransactionRequest) -> Transaction:
        return self._submit(id, "refund", params)

    # ── Payer or payee ───────────────────────────────────────────────

    def release_prepare(
        self, id: str, from_: str | None = None, *, idempotency_key: str | None = None
    ) -> Transaction:
        """Return an EXPIRED escrow to the payer.

        ``from_`` is who will send it, the payer or the payee. By default, the caller.
        """
        return self._prepare(id, "release", {"from": from_} if from_ else None, idempotency_key)

    def release(self, id: str, params: SubmitTransactionRequest) -> Transaction:
        return self._submit(id, "release", params)

    # ── Payer ────────────────────────────────────────────────────────

    def dispute_prepare(
        self, id: str, reason: str | None = None, *, idempotency_key: str | None = None
    ) -> Transaction:
        """Open a dispute. It is a signal: it moves no money.

        ``reason`` is a code of ``DISPUTE_OPEN_REASONS`` or its bytes32.
        """
        return self._prepare(id, "dispute", {"reason": reason} if reason else None, idempotency_key)

    def dispute(self, id: str, params: SubmitTransactionRequest) -> Transaction:
        return self._submit(id, "dispute", params)

    def dispute_submit_by_hash(self, id: str, params: SubmitByHashRequest) -> Transaction:
        """Report a dispute the wallet broadcast itself."""
        return self._submit(id, "dispute/submitted", params)

    def close_dispute_prepare(
        self, id: str, reason: str | None = None, *, idempotency_key: str | None = None
    ) -> Transaction:
        """Close a dispute. ``reason`` is a code of ``DISPUTE_CLOSE_REASONS`` or its bytes32."""
        body = {"reason": reason} if reason else None
        return self._prepare(id, "dispute/close", body, idempotency_key)

    def close_dispute(self, id: str, params: SubmitTransactionRequest) -> Transaction:
        return self._submit(id, "dispute/close", params)

    def close_dispute_submit_by_hash(self, id: str, params: SubmitByHashRequest) -> Transaction:
        """Report a dispute closing the wallet broadcast itself."""
        return self._submit(id, "dispute/close/submitted", params)
