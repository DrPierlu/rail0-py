"""Off-chain signing: the EIP-3009 authorizations, and the transactions the gateway prepares.

Every signer that takes something the gateway built checks it first (``tx_verify``) and raises
``RefusedToSignError`` on a mismatch. There is no unchecked form.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from .crypto import (
    PrivateKey,
    Signature,
    address_from_private_key,
    hex_to_bytes,
    keccak256,
    sign_digest,
    strip_hex,
)
from .resources.requests import EIP712Domain
from .tx_verify import (
    quantity,
    verify_payout_transaction,
    verify_signing_payload,
    verify_unsigned_transaction,
)

_FIELDS = (
    "address from,address to,uint256 value,uint256 validAfter,uint256 validBefore,bytes32 nonce"
)
_DOMAIN_TYPEHASH = keccak256(
    b"EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)"
)
_TYPEHASHES = {
    name: keccak256(f"{name}({_FIELDS})".encode())
    for name in ("TransferWithAuthorization", "ReceiveWithAuthorization")
}

# ── EIP-3009 authorizations ──────────────────────────────────────────


def _uint(value: int) -> bytes:
    return value.to_bytes(32, "big")


def _word(text: str, size: int) -> bytes:
    raw = hex_to_bytes(text)
    if len(raw) != size:
        raise ValueError(f"expected {size} bytes, got {len(raw)}")
    return raw.rjust(32, b"\0")


def _sign_authorization(
    private_key: PrivateKey,
    primary_type: str,
    domain: Mapping[str, Any],
    message: Mapping[str, Any],
) -> Signature:
    separator = keccak256(
        _DOMAIN_TYPEHASH
        + keccak256(domain["name"].encode())
        + keccak256(domain["version"].encode())
        + _uint(quantity(domain["chainId"]))
        + _word(domain["verifyingContract"], 20)
    )
    struct = keccak256(
        _TYPEHASHES[primary_type]
        + _word(message["from"], 20)
        + _word(message["to"], 20)
        + _uint(quantity(message["value"]))
        + _uint(quantity(message["validAfter"]))
        + _uint(quantity(message["validBefore"]))
        + _word(message["nonce"], 32)
    )
    return sign_digest(private_key, keccak256(b"\x19\x01" + separator + struct))


def sign_signing_payload(
    private_key: PrivateKey,
    payload: Mapping[str, Any] | None,
    *,
    payment: Mapping[str, Any],
    amount: str | None = None,
) -> Signature:
    """Check the gateway's EIP-712 ``signing_payload`` and sign it, under its own primaryType.

    ``sign_payment`` and ``sign_refund`` are this call with a clearer name. ``payment`` and
    ``amount`` are what it is checked against: see ``verify_signing_payload``.
    """
    checked = verify_signing_payload(
        payload, payment=payment, amount=amount, signer=address_from_private_key(private_key)
    )
    return _sign_authorization(
        private_key, checked["primaryType"], checked["domain"], checked["message"]
    )


def sign_payment(
    private_key: PrivateKey, payment: Mapping[str, Any], *, amount: str | None = None
) -> Signature:
    """The payer's signature on a payment just created.

        created = buyer.payments.create({..., "amount": "50.00"})
        signature = sign_payment(BUYER_KEY, created, amount="50.00")
        buyer.payments.sign(created["rail0_id"], {"signature": signature.to_hex()})

    Pass the ``amount`` you asked for: without it the payload is only held to the amount in the
    same answer.
    """
    return sign_signing_payload(
        private_key, payment.get("signing_payload"), payment=payment, amount=amount
    )


def sign_refund(
    private_key: PrivateKey,
    transaction: Mapping[str, Any],
    *,
    payment: Mapping[str, Any],
    amount: str,
) -> Signature:
    """The payee's signature on phase 1 of a refund, for phase 2.

    payment = merchant.payments.get(id)
    phase1 = merchant.payments.refund_prepare(id, {"amount": "10.00"})
    signature = sign_refund(MERCHANT_KEY, phase1, payment=payment, amount="10.00")
    phase2 = merchant.payments.refund_prepare(
        id, {"amount": "10.00", "signature": signature.to_hex()}
    )
    """
    return sign_signing_payload(
        private_key, transaction.get("signing_payload"), payment=payment, amount=amount
    )


def sign_transfer_with_authorization(
    private_key: PrivateKey,
    domain: EIP712Domain,
    *,
    from_: str,
    to: str,
    value: int,
    valid_before: int,
    nonce: str,
    valid_after: int = 0,
) -> Signature:
    """Sign a raw EIP-3009 transferWithAuthorization you built yourself. Nothing is checked.

    Not for a RAIL0 payment: use ``sign_payment``.
    """
    message = _message(from_, to, value, valid_after, valid_before, nonce)
    return _sign_authorization(private_key, "TransferWithAuthorization", domain, message)


def sign_receive_with_authorization(
    private_key: PrivateKey,
    domain: EIP712Domain,
    *,
    from_: str,
    to: str,
    value: int,
    valid_before: int,
    nonce: str,
    valid_after: int = 0,
) -> Signature:
    """Same as ``sign_transfer_with_authorization``, for receiveWithAuthorization."""
    message = _message(from_, to, value, valid_after, valid_before, nonce)
    return _sign_authorization(private_key, "ReceiveWithAuthorization", domain, message)


def _message(
    from_: str, to: str, value: int, valid_after: int, valid_before: int, nonce: str
) -> dict[str, Any]:
    return {
        "from": from_,
        "to": to,
        "value": value,
        "validAfter": valid_after,
        "validBefore": valid_before,
        "nonce": nonce,
    }


# ── EIP-1559 transactions ────────────────────────────────────────────


def sign_transaction(
    unsigned_transaction: str | None,
    private_key: PrivateKey,
    *,
    payment: Mapping[str, Any],
    operation: str,
    amount: str | None = None,
) -> str:
    """Check the transaction a prepare returned and sign it. Returns the raw 0x hex to submit.

        payment = merchant.payments.get(id)
        prepared = merchant.payments.capture_prepare(id, "50.00")
        raw = sign_transaction(
            prepared["unsigned_transaction"], MERCHANT_KEY,
            payment=payment, operation="capture", amount="50.00",
        )
        merchant.payments.capture(id, {"signed_transaction": raw})

    ``amount`` is required for a capture and a refund. See ``verify_unsigned_transaction``.
    """
    tx = verify_unsigned_transaction(
        unsigned_transaction,
        payment=payment,
        operation=operation,
        amount=amount,
        signer=address_from_private_key(private_key),
    )
    return _sign_eip1559(tx, private_key)


def sign_payout_transaction(
    unsigned_transaction: str | None,
    private_key: PrivateKey,
    *,
    payout: Mapping[str, Any],
    destination: Mapping[str, Any] | None = None,
    amount: str | None = None,
    decimals: int | None = None,
    max_amount: str | None = None,
) -> str:
    """Check a prepared payout's transfer and sign it. Returns the raw 0x hex to submit.

    See ``verify_payout_transaction`` for the arguments. ``payouts.prepare_and_submit`` does
    the whole sequence.
    """
    tx = verify_payout_transaction(
        unsigned_transaction,
        payout=payout,
        destination=destination,
        amount=amount,
        decimals=decimals,
        max_amount=max_amount,
        signer=address_from_private_key(private_key),
    )
    return _sign_eip1559(tx, private_key)


_Rlp = bytes | Sequence["_Rlp"]


def _minimal(value: int) -> bytes:
    """Big-endian without leading zeros. 0 is empty."""
    return value.to_bytes((value.bit_length() + 7) // 8, "big")


def _rlp(item: _Rlp) -> bytes:
    if isinstance(item, bytes):
        if len(item) == 1 and item[0] < 0x80:
            return item
        return _rlp_length(len(item), 0x80) + item
    body = b"".join(_rlp(part) for part in item)
    return _rlp_length(len(body), 0xC0) + body


def _rlp_length(length: int, offset: int) -> bytes:
    if length < 56:
        return bytes([offset + length])
    size = _minimal(length)
    return bytes([offset + 55 + len(size)]) + size


def _sign_eip1559(tx: Mapping[str, Any], private_key: PrivateKey) -> str:
    """The type-2 signer. Its callers have verified ``tx``, recipient included."""
    fields: list[_Rlp] = [
        _minimal(quantity(tx.get("chain_id"))),
        _minimal(quantity(tx.get("nonce"))),
        _minimal(quantity(tx.get("max_priority_fee_per_gas"))),
        _minimal(quantity(tx.get("max_fee_per_gas"))),
        _minimal(quantity(tx.get("gas_limit"))),
        hex_to_bytes(tx["to"]),
        b"",  # value: verified to be zero
        hex_to_bytes(tx.get("data") or ""),
        [],  # access list
    ]
    signature = sign_digest(private_key, keccak256(b"\x02" + _rlp(fields)))
    signed = [
        *fields,
        _minimal(signature.v - 27),
        _minimal(int(strip_hex(signature.r), 16)),
        _minimal(int(strip_hex(signature.s), 16)),
    ]
    return f"0x02{_rlp(signed).hex()}"
