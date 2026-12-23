"""Checks run on what the gateway asks a key to sign, BEFORE the key touches it.

A hostile or misconfigured endpoint could answer a prepare with anything: an ``approve`` on the
token, a capture instead of a void, a larger amount. These checks compare it with what the caller
already holds (the payment, the operation, the amount it typed), so they add no request.

They fail closed: something that cannot be compared is refused, not skipped. Same checks, order
and wording as the rail0 CLI and the TypeScript SDK.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any, NoReturn

from .amounts import to_base_units
from .crypto import is_address, keccak256, strip_hex


class RefusedToSignError(ValueError):
    """What the gateway prepared is not what was asked for. Nothing was signed."""


# RAIL0.sol's Payment struct: six static words, encoded inline right after the payment id.
_PAYMENT = "(address,address,address,uint120,uint48,uint48)"

RAIL0_FUNCTION_SIGNATURES: dict[str, str] = {
    "authorize": f"authorize(bytes32,{_PAYMENT},uint8,bytes32,bytes32)",
    "charge": f"charge(bytes32,{_PAYMENT},uint8,bytes32,bytes32)",
    "capture": f"capture(bytes32,{_PAYMENT},uint256)",
    "void": f"void(bytes32,{_PAYMENT})",
    "release": f"release(bytes32,{_PAYMENT})",
    "refund": f"refund(bytes32,{_PAYMENT},uint256,uint8,bytes32,bytes32)",
    "dispute": f"dispute(bytes32,{_PAYMENT},bytes32)",
    "close_dispute": f"closeDispute(bytes32,{_PAYMENT},bytes32)",
}
"""The eight RAIL0 entry points, by the gateway's name for the operation."""


def _selector(signature: str) -> str:
    return keccak256(signature.encode())[:4].hex()


RAIL0_SELECTORS: dict[str, str] = {
    op: _selector(sig) for op, sig in RAIL0_FUNCTION_SIGNATURES.items()
}
"""Operation to 4-byte selector, as 8 lowercase hex digits."""

ERC20_TRANSFER_SIGNATURE = "transfer(address,uint256)"
ERC20_TRANSFER_SELECTOR = _selector(ERC20_TRANSFER_SIGNATURE)

_SELECTOR = 8  # hex digits
_WORD = 64  # hex digits
# Word 0 is the payment id and words 1-6 the Payment struct.
_AMOUNT_WORD = {"capture": 7, "refund": 7}

_EIP3009_TYPES = ("TransferWithAuthorization", "ReceiveWithAuthorization")
_EIP3009_FIELDS = [
    {"name": "from", "type": "address"},
    {"name": "to", "type": "address"},
    {"name": "value", "type": "uint256"},
    {"name": "validAfter", "type": "uint256"},
    {"name": "validBefore", "type": "uint256"},
    {"name": "nonce", "type": "bytes32"},
]
_DOMAIN_FIELDS = [
    {"name": "name", "type": "string"},
    {"name": "version", "type": "string"},
    {"name": "chainId", "type": "uint256"},
    {"name": "verifyingContract", "type": "address"},
]


def _refuse(message: str) -> NoReturn:
    raise RefusedToSignError(f"refusing to sign: {message}")


def _digits(value: object) -> int | None:
    """A non-negative integer from its decimal string (or int), else None."""
    text = "" if value is None or isinstance(value, bool) else str(value).strip()
    return int(text) if re.fullmatch(r"[0-9]+", text) else None


def _same(a: object, b: object) -> bool:
    return str(a or "").strip().lower() == str(b or "").strip().lower()


def quantity(value: object) -> int:
    """An integer as JSON carries it: a number, a decimal string or a 0x string. None is 0.

    The signer reads its fields with this too, so what is checked is what is signed. Raises
    ValueError on anything else.
    """
    if value is None:
        return 0
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    if isinstance(value, str):
        text = value.strip()
        if re.fullmatch(r"[0-9]+", text):
            return int(text)
        if re.fullmatch(r"0[xX][0-9a-fA-F]+", text):
            return int(text, 16)
    raise ValueError(f"not a non-negative integer: {value!r}")


def _is_zero_value(value: object) -> bool:
    """The encodings a zero native value arrives in. A whitelist: the unknown is refused."""
    if value is None:
        return True
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value == 0
    return isinstance(value, str) and value.strip().lower() in ("", "0", "0x0")


def canonical_operation(operation: str) -> str:
    """``closeDispute``, ``close dispute`` and ``close-dispute`` are all ``close_dispute``."""
    snake = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", operation.strip())
    return re.sub(r"[\s-]+", "_", snake).lower()


def _parse(unsigned: str | Mapping[str, Any]) -> dict[str, Any]:
    if isinstance(unsigned, str):
        try:
            unsigned = json.loads(unsigned)
        except ValueError as err:
            _refuse(f"the gateway's unsigned transaction is not valid JSON: {err}")
    if not isinstance(unsigned, Mapping):
        _refuse("the unsigned transaction is not an object")
    return dict(unsigned)


def _describe(selector: str) -> str:
    for op, known in RAIL0_SELECTORS.items():
        if known == selector:
            return f"{RAIL0_FUNCTION_SIGNATURES[op].split('(')[0]}()"
    return f"selector 0x{selector}"


def _chain_is(got: object, want: int) -> bool:
    try:
        return quantity(got) == want
    except ValueError:
        return False


def _check_sender(tx: Mapping[str, Any], signer: str | None) -> None:
    if signer and tx.get("from") and not _same(tx["from"], signer):
        _refuse(f"transaction is prepared from {tx['from']} but the signing key is {signer}")


def _check_recipient(tx: Mapping[str, Any]) -> str:
    """``to`` must be an address: without one the key would sign a contract creation."""
    to = tx.get("to")
    if not to:
        _refuse("transaction has no recipient (`to` is missing or empty), which deploys a contract")
    if not is_address(to):
        _refuse(f"transaction recipient {to} is not an address")
    return str(to).strip()


def verify_unsigned_transaction(
    unsigned_transaction: str | Mapping[str, Any] | None,
    *,
    payment: Mapping[str, Any],
    operation: str,
    amount: str | None = None,
    signer: str | None = None,
) -> dict[str, Any]:
    """Check a prepared RAIL0 transaction. Returns it parsed, or raises RefusedToSignError.

    In order: no native value; the payment's chain; ``from`` is the signer; ``to`` is the
    payment's RAIL0 contract; the function is the one of ``operation`` and, for a capture or a
    refund, moves exactly ``amount``; the call acts on this payment.

    Args:
        unsigned_transaction: what a prepare returned.
        payment: the payment's record, from ``create`` or ``get``.
        operation: the prepare that was called, e.g. ``"capture"``.
        amount: the human decimal passed to the prepare. Required for capture and refund.
        signer: the signing key's address.
    """
    if unsigned_transaction is None:
        _refuse("there is no unsigned transaction (phase 1 of a refund, or already signed)")
    tx = _parse(unsigned_transaction)

    if not _is_zero_value(tx.get("value")):
        _refuse(
            f"transaction attaches native currency (value={tx['value']}); "
            "every RAIL0 operation is value-0"
        )
    chain_id = payment.get("chain_id")
    if chain_id and not _chain_is(tx.get("chain_id"), chain_id):
        _refuse(
            f"transaction targets chain {tx.get('chain_id')} "
            f"but this payment is on chain {chain_id}"
        )
    _check_sender(tx, signer)

    to = _check_recipient(tx)
    contract = payment.get("rail0_contract")
    if not contract:
        _refuse(
            "cannot check the transaction's recipient without the payment's rail0_contract "
            "(fetch the payment with get() first)"
        )
    if not _same(to, contract):
        _refuse(f"transaction is addressed to {to} but this payment's RAIL0 contract is {contract}")

    data = strip_hex(tx["data"]) if isinstance(tx.get("data"), str) else ""
    # The operation before the payment id, so that a swapped operation is named as such.
    _check_call(data, canonical_operation(operation), amount, payment.get("decimals"))
    _check_payment_id(data, payment.get("rail0_id"))
    return tx


def _check_call(data: str, operation: str, amount: str | None, decimals: int | None) -> None:
    """The function is the operation's, and its amount the caller's own.

    The payment id alone does not say which operation runs: every RAIL0 function takes it
    first, so a void prepare could be answered with a capture.
    """
    want = RAIL0_SELECTORS.get(operation)
    if want is None:
        _refuse(f'no known RAIL0 function for operation "{operation}"')
    expected = None
    if operation in _AMOUNT_WORD:
        if not amount:
            _refuse(f"cannot check the {operation} amount without the amount you asked for")
        unknown = (
            f"the payment's token decimals are unknown, so the {operation} amount cannot be "
            "checked (fetch the payment with get() first)"
        )
        expected = _scale(amount, decimals, unknown)
    if len(data) < _SELECTOR:
        _refuse(f"calldata is {len(data)} hex chars, too short to carry a function selector")
    got = data[:_SELECTOR]
    if got != want:
        _refuse(
            f"the call is {_describe(got)} but you asked to {operation} "
            f"({RAIL0_FUNCTION_SIGNATURES[operation]})"
        )
    if expected is None:
        return
    word = data[_SELECTOR + _AMOUNT_WORD[operation] * _WORD :][:_WORD]
    if len(word) < _WORD:
        _refuse(f"calldata is {len(data)} hex chars, too short to carry the {operation} amount")
    moved = _word_to_int(word)
    if moved != expected:
        _refuse(f"the call would {operation} {moved} base units but you asked for {expected}")


def _word_to_int(word: str) -> int:
    if not re.fullmatch(r"[0-9a-f]+", word):
        _refuse("the calldata is not hex")
    return int(word, 16)


def _scale(amount: str, decimals: int | None, unknown: str) -> int:
    if decimals is None:
        _refuse(unknown)
    try:
        return int(to_base_units(amount, decimals))
    except ValueError as err:
        _refuse(f'amount "{amount}": {err}')


def _check_payment_id(data: str, rail0_id: str | None) -> None:
    """Skipped only when the record has no usable id to compare with."""
    want = strip_hex(rail0_id or "")
    if len(want) != _WORD:
        return
    got = data[_SELECTOR : _SELECTOR + _WORD]
    if len(got) < _WORD:
        _refuse(f"calldata is {len(data)} hex chars, too short to carry a paymentId")
    if got != want:
        _refuse(f"the call acts on payment 0x{got} but you asked for 0x{want}")


def verify_signing_payload(
    payload: Mapping[str, Any] | None,
    *,
    payment: Mapping[str, Any],
    amount: str | None = None,
    signer: str | None = None,
) -> dict[str, Any]:
    """Check an EIP-3009 authorization. Returns it, or raises RefusedToSignError.

    The more dangerous of the two artifacts: the TOKEN honors an authorization on its own, for
    its whole ``value``. In order: the typed data is exactly the EIP-3009 one; ``from`` is the
    signer; the chain, the token and the recipient (the RAIL0 contract) are the payment's; the
    value is exactly the expected one. The validity window is not checked.

    Args:
        payload: ``signing_payload``, from ``create`` or phase 1 of ``refund_prepare``.
        payment: the payment's record, from ``create`` or ``get``.
        amount: the human decimal that was asked for. When omitted, the payment's own stored
            amount is expected: pass it for a refund, which may be a part of it.
        signer: the signing key's address.
    """
    if not isinstance(payload, Mapping):
        _refuse(
            "there is no signing payload to check "
            "(already signed, or the gateway could not build one)"
        )
    domain, message = payload.get("domain"), payload.get("message")
    if not isinstance(domain, Mapping) or not isinstance(message, Mapping):
        _refuse("the signing payload has no domain or message")
    _check_typed_data(payload)

    if signer and not _same(message.get("from"), signer):
        _refuse(f"the authorization is from {message.get('from')} but the signing key is {signer}")

    chain_id = payment.get("chain_id")
    if not chain_id:
        _refuse("cannot check the authorization's chain without the payment's chain_id")
    if not _chain_is(domain.get("chainId"), chain_id):
        _refuse(
            f"the authorization is scoped to chain {domain.get('chainId')} "
            f"but this payment is on chain {chain_id}"
        )
    token = payment.get("token")
    if not token:
        _refuse("cannot check the authorization's token without the payment's token")
    if not _same(domain.get("verifyingContract"), token):
        _refuse(
            f"the authorization is against token {domain.get('verifyingContract')} "
            f"but this payment's token is {token}"
        )
    contract = payment.get("rail0_contract")
    if not contract:
        _refuse(
            "cannot check the authorization's recipient without the payment's rail0_contract "
            "(fetch the payment with get() first)"
        )
    if not _same(message.get("to"), contract):
        _refuse(
            f"the authorization pays {message.get('to')} "
            f"but this payment's RAIL0 contract is {contract}"
        )

    if amount is not None:
        want: int | None = _scale(
            amount,
            payment.get("decimals"),
            "the payment's token decimals are unknown, so the authorization's amount cannot be "
            "checked (fetch the payment with get() first)",
        )
    else:
        want = _digits(payment.get("amount"))
        if want is None:
            _refuse(
                "cannot check the authorization's amount: pass the amount you asked for, "
                "or a payment carrying its base-unit amount"
            )
    if _digits(message.get("value")) != want:
        _refuse(
            f"the authorization is for {message.get('value')} base units but you asked for {want}"
        )
    return dict(payload)


def _check_typed_data(payload: Mapping[str, Any]) -> None:
    """A wallet hashes whatever ``types`` says, so it must be the EIP-3009 struct and no more."""
    primary, types = payload.get("primaryType"), payload.get("types")
    if primary not in _EIP3009_TYPES:
        _refuse(
            f"the authorization's primaryType {json.dumps(primary)} is not an EIP-3009 "
            "authorization type (TransferWithAuthorization or ReceiveWithAuthorization)"
        )
    if not isinstance(types, Mapping):
        _refuse("the signing payload has no types")
    for name in types:
        if name not in (primary, "EIP712Domain"):
            _refuse(
                f"the signing payload's types define {json.dumps(name)}, "
                "which an EIP-3009 authorization does not use"
            )
    if types.get(primary) != _EIP3009_FIELDS:
        _refuse(f"types.{primary} is not exactly the EIP-3009 struct")
    if "EIP712Domain" in types and types["EIP712Domain"] != _DOMAIN_FIELDS:
        _refuse("types.EIP712Domain is not exactly the token's domain")


def verify_payout_transaction(
    unsigned_transaction: str | Mapping[str, Any] | None,
    *,
    payout: Mapping[str, Any],
    destination: Mapping[str, Any] | None = None,
    amount: str | None = None,
    decimals: int | None = None,
    max_amount: str | None = None,
    signer: str | None = None,
) -> dict[str, Any]:
    """Check a prepared payout. Returns it parsed, or raises RefusedToSignError.

    A payout is a plain ERC-20 ``transfer``: whoever controls its calldata controls where the
    money goes. The transaction must be exactly ``transfer(payout.address, payout.amount)`` on
    the payout's token and chain, and the payout must match what the caller passes:

    Args:
        unsigned_transaction: the payout's ``unsigned_transaction``.
        payout: the prepared payout.
        destination: the destination that was picked, from ``payout_destinations.get``.
        amount: the human decimal passed to the prepare. ``"all"`` is decided by the gateway
            and not checked: use ``max_amount``.
        decimals: the token's, from your own records. Required with a decimal ``amount``: a
            scale the gateway reports would let it inflate the amount.
        max_amount: the most that may move, in base units.
        signer: the signing key's address.
    """
    if unsigned_transaction is None:
        _refuse("the payout has no unsigned transaction (already signed, or not pending)")
    tx = _parse(unsigned_transaction)

    chain_id, token, recipient = payout.get("chain_id"), payout.get("token"), payout.get("address")
    moved = _digits(payout.get("amount"))
    if not chain_id:
        _refuse("cannot check the transfer's chain without the payout's chain_id")
    if not is_address(token):
        _refuse(f"the payout's token {json.dumps(token)} is not an address")
    if not is_address(recipient):
        _refuse(f"the payout's destination address {json.dumps(recipient)} is not an address")
    if moved is None:
        _refuse(f"the payout's amount {json.dumps(payout.get('amount'))} is not base units")

    if destination is not None:
        _check_destination(payout, destination)
    if amount is not None and amount.strip().lower() != "all":
        want = _scale(
            amount,
            decimals,
            "the token's decimals are unknown, so the payout amount cannot be checked",
        )
        if want != moved:
            _refuse(f"the payout moves {moved} base units but you asked for {want}")
    if max_amount is not None:
        ceiling = _digits(max_amount)
        if ceiling is None:
            _refuse(f'max_amount "{max_amount}" is not base units')
        if moved > ceiling:
            _refuse(f"the payout moves {moved} base units, more than the {ceiling} allowed")

    if not _is_zero_value(tx.get("value")):
        _refuse(
            f"transaction attaches native currency (value={tx['value']}); "
            "a token transfer is value-0"
        )
    if not _chain_is(tx.get("chain_id"), chain_id):
        _refuse(
            f"transaction targets chain {tx.get('chain_id')} but this payout is on chain {chain_id}"
        )
    _check_sender(tx, signer)
    to = _check_recipient(tx)
    if not _same(to, token):
        _refuse(f"transaction is addressed to {to} but this payout's token is {token}")

    data = strip_hex(tx["data"]) if isinstance(tx.get("data"), str) else ""
    _check_transfer(data, str(recipient), moved)
    return tx


def _check_destination(payout: Mapping[str, Any], destination: Mapping[str, Any]) -> None:
    ours, theirs = destination.get("id"), payout.get("destination_id")
    if ours and theirs and ours != theirs:
        _refuse(f"the payout is for destination {theirs}, not {ours}")
    if not destination.get("chain_id") or destination["chain_id"] != payout["chain_id"]:
        _refuse(
            f"the payout is on chain {payout['chain_id']} "
            f"but the destination is on chain {destination.get('chain_id')}"
        )
    if not _same(destination.get("token"), payout["token"]):
        _refuse(
            f"the payout moves token {payout['token']} "
            f"but the destination takes {destination.get('token')}"
        )
    if not _same(destination.get("address"), payout["address"]):
        _refuse(
            f"the payout pays {payout['address']} "
            f"but the destination's address is {destination.get('address')}"
        )


def _check_transfer(data: str, recipient: str, amount: int) -> None:
    """The calldata is ``transfer(recipient, amount)`` and nothing after it."""
    if not re.fullmatch(r"[0-9a-f]*", data):
        _refuse("the calldata is not hex")
    if len(data) < _SELECTOR:
        _refuse("the transaction carries no function call")
    if data[:_SELECTOR] != ERC20_TRANSFER_SELECTOR:
        _refuse(f"the call is {_describe(data[:_SELECTOR])}, not {ERC20_TRANSFER_SIGNATURE}")
    want = _SELECTOR + 2 * _WORD
    if len(data) < want:
        _refuse(f"calldata is {len(data)} hex chars, too short for a transfer")
    if len(data) > want:
        _refuse(f"calldata carries {len(data) - want} hex chars after the transfer's arguments")
    to_word = data[_SELECTOR : _SELECTOR + _WORD]
    if to_word[:24] != "0" * 24:
        _refuse(f"the transfer's recipient word 0x{to_word} is not a left-padded address")
    if to_word[24:] != strip_hex(recipient):
        _refuse(f"the transfer pays 0x{to_word[24:]} but the payout's destination is {recipient}")
    value = int(data[_SELECTOR + _WORD :], 16)
    if value != amount:
        _refuse(f"the transfer moves {value} base units but the payout is for {amount}")
