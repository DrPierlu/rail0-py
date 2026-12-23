from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
import respx

from rail0 import PayoutSubmitError, Rail0ApiError, Rail0Client, RefusedToSignError

from .conftest import BASE


@respx.mock
def test_prepare_and_submit(client: Rail0Client, vectors: Any) -> None:
    payout = vectors["payout"]["payout"]
    respx.post(f"{BASE}/payouts/prepare").respond(json=payout)
    submit = respx.post(f"{BASE}/payouts/po1/submit").respond(202, json={"status": "submitted"})
    out = client.payouts.prepare_and_submit(
        {"destination_id": "d1", "amount": "11"}, vectors["private_key"], decimals=6
    )
    assert out["status"] == "submitted"
    assert json.loads(submit.calls.last.request.content) == {
        "signed_transaction": vectors["payout"]["raw"]
    }


@respx.mock
def test_nothing_is_signed_for_another_payout(client: Rail0Client, vectors: Any) -> None:
    respx.post(f"{BASE}/payouts/prepare").respond(json=vectors["payout"]["payout"])
    submit = respx.post(f"{BASE}/payouts/po1/submit").respond(json={})
    key = vectors["private_key"]
    with pytest.raises(RefusedToSignError, match="to destination d1, not d2"):
        client.payouts.prepare_and_submit({"destination_id": "d2", "amount": "all"}, key)
    with pytest.raises(RefusedToSignError, match="prepared a payout, not a proof"):
        client.payouts.prepare_and_submit({"destination_id": "d1", "purpose": "proof"}, key)
    with pytest.raises(RefusedToSignError, match="decimals are unknown"):
        client.payouts.prepare_and_submit({"destination_id": "d1", "amount": "11"}, key)
    assert not submit.called


@pytest.mark.parametrize(
    "failure", [httpx.ReadTimeout("lost"), httpx.Response(502, json={"code": "x"})]
)
@respx.mock
def test_a_failed_submit_names_the_payout(client: Rail0Client, vectors: Any, failure: Any) -> None:
    respx.post(f"{BASE}/payouts/prepare").respond(json=vectors["payout"]["payout"])
    respx.post(f"{BASE}/payouts/po1/submit").mock(side_effect=[failure])
    with pytest.raises(PayoutSubmitError) as info:
        client.payouts.prepare_and_submit(
            {"destination_id": "d1", "amount": "all"}, vectors["private_key"]
        )
    assert info.value.payout_id == "po1"
    assert isinstance(info.value.__cause__, (httpx.ReadTimeout, Rail0ApiError))
