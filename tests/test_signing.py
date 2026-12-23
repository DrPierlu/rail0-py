from __future__ import annotations

import copy
import json
from typing import Any

import pytest

from rail0 import (
    RAIL0_SELECTORS,
    RefusedToSignError,
    address_from_private_key,
    sign_payment,
    sign_payout_transaction,
    sign_receive_with_authorization,
    sign_refund,
    sign_signing_payload,
    sign_transaction,
    sign_transfer_with_authorization,
    verify_payout_transaction,
    verify_signing_payload,
    verify_unsigned_transaction,
)
from rail0.tx_verify import canonical_operation

OTHER = "0x9999999999999999999999999999999999999999"


def amount_for(op: str) -> str | None:
    return "0.5" if op in ("capture", "refund") else None


# ── Same bytes as the TypeScript SDK ─────────────────────────────────


def test_address(vectors: Any) -> None:
    key = vectors["private_key"]
    assert address_from_private_key(key) == vectors["address"]
    assert address_from_private_key(key[2:]) == vectors["address"]
    assert address_from_private_key(bytes.fromhex(key[2:])) == vectors["address"]


@pytest.mark.parametrize("bad", ["0x1", "zz" * 32, "0x" + "0" * 64, ""])
def test_bad_key(bad: str) -> None:
    with pytest.raises(ValueError):
        address_from_private_key(bad)


@pytest.mark.parametrize("kind", ["receive", "transfer"])
def test_authorization_signature(vectors: Any, kind: str) -> None:
    key, payment, v = vectors["private_key"], vectors["payment"], vectors[kind]
    assert (
        sign_signing_payload(key, v["payload"], payment=payment).to_hex()
        == v["signature"]
        == sign_payment(key, {**payment, "signing_payload": v["payload"]}, amount="1").to_hex()
        == sign_refund(
            key, {"signing_payload": v["payload"]}, payment=payment, amount="1.00"
        ).to_hex()
    )
    message = v["payload"]["message"]
    raw = sign_receive_with_authorization if kind == "receive" else sign_transfer_with_authorization
    signature = raw(
        key,
        v["payload"]["domain"],
        from_=message["from"],
        to=message["to"],
        value=int(message["value"]),
        valid_before=int(message["validBefore"]),
        nonce=message["nonce"],
    )
    assert signature.to_hex() == v["signature"]


@pytest.mark.parametrize("op", list(RAIL0_SELECTORS))
def test_transaction_signature(vectors: Any, op: str) -> None:
    v = vectors["transactions"][op]
    raw = sign_transaction(
        v["unsigned"],
        vectors["private_key"],
        payment=vectors["payment"],
        operation=op,
        amount=amount_for(op),
    )
    assert raw == v["raw"]


def test_payout_signature(vectors: Any) -> None:
    payout = vectors["payout"]["payout"]
    raw = sign_payout_transaction(
        payout["unsigned_transaction"],
        vectors["private_key"],
        payout=payout,
        destination={**payout, "id": payout["destination_id"]},
        amount="11.00",
        decimals=6,
        max_amount="11000000",
    )
    assert raw == vectors["payout"]["raw"]


def test_selectors() -> None:
    # Read off RAIL0.sol's compiled ABI.
    assert RAIL0_SELECTORS == {
        "authorize": "c36c951c",
        "charge": "1eddc5e5",
        "capture": "11bf1806",
        "void": "69438554",
        "release": "955b0ee2",
        "refund": "e8ed339d",
        "dispute": "eebaa720",
        "close_dispute": "6e6923ab",
    }


def test_operation_spellings() -> None:
    for name in ("closeDispute", "close dispute", "close-dispute", "close_dispute"):
        assert canonical_operation(name) == "close_dispute"


# ── What is refused ──────────────────────────────────────────────────


def tx_with(vectors: Any, op: str, **changes: Any) -> str:
    tx = json.loads(vectors["transactions"][op]["unsigned"])
    tx.update(changes)
    return json.dumps(tx)


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"value": 1}, "attaches native currency"),
        ({"value": "0x1"}, "attaches native currency"),
        ({"value": False}, "attaches native currency"),
        ({"chain_id": 1}, "targets chain 1"),
        ({"chain_id": None}, "targets chain None"),
        ({"from": OTHER}, "but the signing key is"),
        ({"to": None}, "deploys a contract"),
        ({"to": ""}, "deploys a contract"),
        ({"to": "0x12"}, "is not an address"),
        ({"to": OTHER}, "this payment's RAIL0 contract is"),
        ({"data": None}, "too short to carry a function selector"),
        ({"data": "0x095ea7b3" + "0" * 128}, "the call is selector 0x095ea7b3"),
    ],
)
def test_refused_transaction(vectors: Any, changes: Any, message: str) -> None:
    with pytest.raises(RefusedToSignError, match="refusing to sign: .*" + message):
        sign_transaction(
            tx_with(vectors, "void", **changes),
            vectors["private_key"],
            payment=vectors["payment"],
            operation="void",
        )


def check(vectors: Any, prepared: str, **kw: Any) -> None:
    kw = {"payment": vectors["payment"], **kw}
    verify_unsigned_transaction(vectors["transactions"][prepared]["unsigned"], **kw)


def test_refused_operation_and_amount(vectors: Any) -> None:
    with pytest.raises(RefusedToSignError, match=r"the call is capture\(\) but you asked to void"):
        check(vectors, "capture", operation="void")
    with pytest.raises(RefusedToSignError, match="without the amount you asked for"):
        check(vectors, "capture", operation="capture")
    with pytest.raises(
        RefusedToSignError, match="capture 500000 base units but you asked for 400000"
    ):
        check(vectors, "capture", operation="capture", amount="0.4")
    with pytest.raises(RefusedToSignError, match="8 decimal places"):
        check(vectors, "capture", operation="capture", amount="0.50000000")
    with pytest.raises(RefusedToSignError, match="no known RAIL0 function"):
        check(vectors, "void", operation="approve")


def test_refused_when_the_payment_cannot_be_compared(vectors: Any) -> None:
    payment = vectors["payment"]
    with pytest.raises(RefusedToSignError, match="without the payment's rail0_contract"):
        check(vectors, "void", operation="void", payment={**payment, "rail0_contract": None})
    with pytest.raises(RefusedToSignError, match="decimals are unknown"):
        check(
            vectors,
            "refund",
            operation="refund",
            amount="0.5",
            payment={**payment, "decimals": None},
        )
    with pytest.raises(RefusedToSignError, match="acts on payment"):
        check(vectors, "void", operation="void", payment={**payment, "rail0_id": "0x" + "ee" * 32})


def test_not_json(vectors: Any) -> None:
    for bad, message in (
        ("{", "not valid JSON"),
        ("[]", "not an object"),
        (None, "no unsigned transaction"),
    ):
        with pytest.raises(RefusedToSignError, match=message):
            verify_unsigned_transaction(bad, payment=vectors["payment"], operation="void")


@pytest.mark.parametrize(
    ("where", "value", "message"),
    [
        (("primaryType",), "Permit", "is not an EIP-3009"),
        (("types", "Extra"), [], "which an EIP-3009 authorization does not use"),
        (("types", "ReceiveWithAuthorization", 0, "name"), "to", "not exactly the EIP-3009 struct"),
        (("types", "EIP712Domain", 0, "type"), "bytes", "not exactly the token's domain"),
        (("message", "from"), OTHER, "but the signing key is"),
        (("message", "to"), OTHER, "this payment's RAIL0 contract"),
        (("message", "value"), "1000001", "for 1000001 base units but you asked for 1000000"),
        (("message", "value"), None, "base units but you asked for"),
        (("domain", "chainId"), 1, "scoped to chain 1"),
        (("domain", "verifyingContract"), OTHER, "against token"),
        (("domain",), None, "no domain or message"),
    ],
)
def test_refused_payload(vectors: Any, where: tuple[Any, ...], value: Any, message: str) -> None:
    payload = copy.deepcopy(vectors["receive"]["payload"])
    target = payload
    for step in where[:-1]:
        target = target[step]
    target[where[-1]] = value
    with pytest.raises(RefusedToSignError, match=message):
        sign_signing_payload(vectors["private_key"], payload, payment=vectors["payment"])


def test_refused_payload_expectation(vectors: Any) -> None:
    payload, payment = vectors["receive"]["payload"], vectors["payment"]
    with pytest.raises(RefusedToSignError, match="no signing payload"):
        verify_signing_payload(None, payment=payment)
    with pytest.raises(RefusedToSignError, match="you asked for 500000"):
        verify_signing_payload(payload, payment=payment, amount="0.5")
    for field in ("chain_id", "token", "rail0_contract", "amount"):
        with pytest.raises(RefusedToSignError, match="cannot check"):
            verify_signing_payload(payload, payment={**payment, field: None})


@pytest.mark.parametrize(
    ("tx", "expected", "message"),
    [
        ({"value": 1}, {}, "attaches native currency"),
        ({"chain_id": 1}, {}, "targets chain 1"),
        ({"to": OTHER}, {}, "this payout's token is"),
        ({"data": "0x095ea7b3" + "0" * 128}, {}, r"not transfer\(address,uint256\)"),
        ({"data": "0xa9059cbb" + "0" * 64}, {}, "too short for a transfer"),
        ({"data": "0xa9059cbb" + "0" * 130}, {}, "after the transfer's arguments"),
        ({"data": "0xa9059cbb" + "f" * 128}, {}, "left-padded"),
        ({"data": "0xa9059cbb" + "0" * 128}, {}, "but the payout's destination is"),
        ({}, {"amount": "10"}, "requires|unknown|you asked for"),
        ({}, {"amount": "10", "decimals": 6}, "you asked for 10000000"),
        ({}, {"max_amount": "10999999"}, "more than the 10999999 allowed"),
        ({}, {"max_amount": "11.0"}, "is not base units"),
        ({}, {"destination": {"address": OTHER}}, "address is " + OTHER),
        ({}, {"destination": {"id": "d2"}}, "not d2"),
        ({}, {"destination": {"chain_id": None}}, "destination is on chain None"),
        ({}, {"destination": {"token": OTHER}}, "the destination takes"),
    ],
)
def test_refused_payout(vectors: Any, tx: Any, expected: Any, message: str) -> None:
    payout = vectors["payout"]["payout"]
    unsigned = json.dumps({**json.loads(payout["unsigned_transaction"]), **tx})
    if "destination" in expected:
        base = {k: payout[k] for k in ("chain_id", "token", "address")}
        expected = {"destination": {**base, **expected["destination"]}}
    with pytest.raises(RefusedToSignError, match=message):
        sign_payout_transaction(unsigned, vectors["private_key"], payout=payout, **expected)


def test_a_signed_payout_has_nothing_to_sign(vectors: Any) -> None:
    with pytest.raises(RefusedToSignError, match="no unsigned transaction"):
        verify_payout_transaction(None, payout=vectors["payout"]["payout"])
