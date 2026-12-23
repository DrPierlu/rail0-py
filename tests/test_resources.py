"""Every method calls its own route, with its own body."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest
import respx

from rail0 import Rail0Client, resolve_chain

TX: Any = {"signed_transaction": "0x1"}
HASH: Any = {"transaction_hash": "0x2"}
BODY: Any = {"x": "y"}
DEST: Any = {"label": "a", "no_minimum": True}

Case = tuple[Callable[[Rail0Client], Any], str, str, Any]

#: call, method, route (the path of the gateway's OpenAPI, filled in), body
CASES: list[Case] = [
    (lambda c: c.health.get(), "GET", "/health", None),
    (lambda c: c.auth.get_nonce(), "POST", "/auth/nonces", {}),
    (lambda c: c.auth.logout(), "POST", "/auth/logout", {}),
    (lambda c: c.auth.revoke("t"), "POST", "/auth/revoke", {"token": "t"}),
    (lambda c: c.chains.list(symbol="ETH"), "GET", "/blockchains?symbol=ETH", None),
    (lambda c: c.tokens.list(chain_id=1, active=True), "GET", "/tokens?chain_id=1&active=true", None),
    (lambda c: c.disputes.list(status="open"), "GET", "/disputes?status=open", None),
    (lambda c: c.events.list(topic=["payments.created", "payments.voided"]), "GET", "/events?topic=payments.created,payments.voided", None),
    (lambda c: c.payment_methods.list(address="0xa"), "GET", "/payment_methods?address=0xa", None),
    (lambda c: c.accounts.get("a"), "GET", "/accounts/a", None),
    (lambda c: c.accounts.update("a", {"refund_ttl": None}), "PATCH", "/accounts/a", {"refund_ttl": None}),
    (lambda c: c.wallets.list("a", token_active=False), "GET", "/accounts/a/wallets?token_active=false", None),
    (lambda c: c.wallets.get("a", "w"), "GET", "/accounts/a/wallets/w", None),
    (lambda c: c.wallets.create("a", BODY), "POST", "/accounts/a/wallets", BODY),
    (lambda c: c.wallets.update("a", "w", {"active": True}), "PATCH", "/accounts/a/wallets/w", {"active": True}),
    (lambda c: c.wallets.delete("a", "w"), "DELETE", "/accounts/a/wallets/w", None),
    (lambda c: c.wallets.balances("a", "w", chain_id=1), "GET", "/accounts/a/wallets/w/balances?chain_id=1", None),
    (lambda c: c.wallets.add_token("a", "w", BODY), "POST", "/accounts/a/wallets/w/tokens", BODY),
    (lambda c: c.wallets.remove_token("a", "w", "t"), "DELETE", "/accounts/a/wallets/w/tokens/t", None),
    (lambda c: c.wallets.enable_token("a", "w", "t"), "PATCH", "/accounts/a/wallets/w/tokens/t/enable", None),
    (lambda c: c.wallets.disable_token("a", "w", "t"), "PATCH", "/accounts/a/wallets/w/tokens/t/disable", None),
    (lambda c: c.webhooks.list(active=True), "GET", "/webhooks?active=true", None),
    (lambda c: c.webhooks.create(BODY), "POST", "/webhooks", BODY),
    (lambda c: c.webhooks.get("w"), "GET", "/webhooks/w", None),
    (lambda c: c.webhooks.update("w", {"name": "n"}), "PATCH", "/webhooks/w", {"name": "n"}),
    (lambda c: c.webhooks.delete("w"), "DELETE", "/webhooks/w", None),
    (lambda c: c.webhooks.enable("w"), "PUT", "/webhooks/w/enable", None),
    (lambda c: c.webhooks.disable("w"), "PUT", "/webhooks/w/disable", None),
    (lambda c: c.webhooks.rotate_secret("w"), "PUT", "/webhooks/w/rotate_secret", None),
    (lambda c: c.webhooks.reset_circuit("w"), "PUT", "/webhooks/w/reset_circuit", None),
    (lambda c: c.webhooks.test("w"), "POST", "/webhooks/w/test", {}),
    (lambda c: c.webhooks.event_callbacks("w", status="failed"), "GET", "/webhooks/w/event_callbacks?status=failed", None),
    (lambda c: c.webhooks.redeliver("w", "e"), "POST", "/webhooks/w/event_callbacks/e/redeliver", {}),
    (lambda c: c.payments.create(BODY), "POST", "/payments", BODY),
    (lambda c: c.payments.list(status=["authorized", "expired"], after=""), "GET", "/payments?status=authorized,expired&after=", None),
    (lambda c: c.payments.get("p"), "GET", "/payments/p", None),
    (lambda c: c.payments.update("p", {"description": ""}), "PATCH", "/payments/p", {"description": ""}),
    (lambda c: c.payments.sign("p", {"signature": "0x"}), "PUT", "/payments/p/sign", {"signature": "0x"}),
    (lambda c: c.payments.transactions("p", operation="dispute"), "GET", "/payments/p/transactions?operation=dispute", None),
    (lambda c: c.payments.get_transaction("p", "t"), "GET", "/payments/p/transactions/t", None),
    (lambda c: c.payments.redrive("p", "t"), "POST", "/payments/p/transactions/t/redrive", {}),
    (lambda c: c.payments.disputes("p"), "GET", "/payments/p/disputes", None),
    (lambda c: c.payments.prepare("p", "capture", {"amount": "1"}), "POST", "/payments/p/capture/prepare", {"amount": "1"}),
    (lambda c: c.payments.submit("p", "void", TX), "POST", "/payments/p/void", TX),
    (lambda c: c.payments.submit_by_hash("p", "charge", HASH), "POST", "/payments/p/charge/submitted", HASH),
    (lambda c: c.payments.authorize_prepare("p"), "POST", "/payments/p/authorize/prepare", None),
    (lambda c: c.payments.authorize("p", TX), "POST", "/payments/p/authorize", TX),
    (lambda c: c.payments.charge_prepare("p"), "POST", "/payments/p/charge/prepare", None),
    (lambda c: c.payments.charge("p", TX), "POST", "/payments/p/charge", TX),
    (lambda c: c.payments.capture_prepare("p", "1.5"), "POST", "/payments/p/capture/prepare", {"amount": "1.5"}),
    (lambda c: c.payments.capture("p", TX), "POST", "/payments/p/capture", TX),
    (lambda c: c.payments.void_prepare("p"), "POST", "/payments/p/void/prepare", None),
    (lambda c: c.payments.void("p", TX), "POST", "/payments/p/void", TX),
    (lambda c: c.payments.release_prepare("p"), "POST", "/payments/p/release/prepare", None),
    (lambda c: c.payments.release_prepare("p", "0xa"), "POST", "/payments/p/release/prepare", {"from": "0xa"}),
    (lambda c: c.payments.release("p", TX), "POST", "/payments/p/release", TX),
    (lambda c: c.payments.refund_prepare("p", {"amount": "1", "reason": "other"}), "POST", "/payments/p/refund/prepare", {"amount": "1", "reason": "other"}),
    (lambda c: c.payments.refund("p", TX), "POST", "/payments/p/refund", TX),
    (lambda c: c.payments.dispute_prepare("p", "damaged_or_defective"), "POST", "/payments/p/dispute/prepare", {"reason": "damaged_or_defective"}),
    (lambda c: c.payments.dispute("p", TX), "POST", "/payments/p/dispute", TX),
    (lambda c: c.payments.dispute_submit_by_hash("p", HASH), "POST", "/payments/p/dispute/submitted", HASH),
    (lambda c: c.payments.close_dispute_prepare("p"), "POST", "/payments/p/dispute/close/prepare", None),
    (lambda c: c.payments.close_dispute("p", TX), "POST", "/payments/p/dispute/close", TX),
    (lambda c: c.payments.close_dispute_submit_by_hash("p", HASH), "POST", "/payments/p/dispute/close/submitted", HASH),
    (lambda c: c.payout_destinations.list(include_deleted=True), "GET", "/payout_destinations?include_deleted=true", None),
    (lambda c: c.payout_destinations.create(DEST), "POST", "/payout_destinations", DEST),
    (lambda c: c.payout_destinations.get("d"), "GET", "/payout_destinations/d", None),
    (lambda c: c.payout_destinations.update("d", {"active": False}), "PATCH", "/payout_destinations/d", {"active": False}),
    (lambda c: c.payout_destinations.delete("d"), "DELETE", "/payout_destinations/d", None),
    (lambda c: c.payout_destinations.reserves("d"), "GET", "/payout_destinations/d/reserves", None),
    (lambda c: c.payout_destinations.confirm("d"), "POST", "/payout_destinations/d/confirm", {}),
    (lambda c: c.payout_destinations.events("d", page=2), "GET", "/payout_destinations/d/events?page=2", None),
    (lambda c: c.payouts.list(status=["pending", "submitted"]), "GET", "/payouts?status=pending,submitted", None),
    (lambda c: c.payouts.get("o"), "GET", "/payouts/o", None),
    (lambda c: c.payouts.events("o"), "GET", "/payouts/o/events", None),
    (lambda c: c.payouts.prepare(BODY), "POST", "/payouts/prepare", BODY),
    (lambda c: c.payouts.submit("o", TX), "POST", "/payouts/o/submit", TX),
    (lambda c: c.payouts.resend("o"), "POST", "/payouts/o/resend", {}),
    (lambda c: c.payouts.cancel("o"), "POST", "/payouts/o/cancel", {}),
    (lambda c: c.payouts.submit_by_hash("o", HASH), "POST", "/payouts/o/submitted", HASH),
    (lambda c: c.analytics.summary({"from_": "2026-01-01", "mode": "charge"}), "GET", "/analytics/summary?mode=charge&from=2026-01-01", None),
    (lambda c: c.analytics.timeseries(interval="week"), "GET", "/analytics/timeseries?interval=week", None),
    (lambda c: c.analytics.breakdown(by="token"), "GET", "/analytics/breakdown?by=token", None),
]  # fmt: skip


@pytest.mark.parametrize("case", CASES, ids=lambda c: f"{c[1]} {c[2]}")
@respx.mock
def test_route(client: Rail0Client, case: Case) -> None:
    call, method, target, body = case
    route = respx.route().respond(json=[])
    call(client)
    request = route.calls.last.request
    assert (request.method, request.url.raw_path.decode()) == (method, target)
    assert (json.loads(request.content) if request.content else None) == body


@respx.mock
def test_idempotency_key(client: Rail0Client) -> None:
    route = respx.route().respond(json={})
    calls: list[Callable[[], Any]] = [
        lambda: client.payments.create(BODY, idempotency_key="k"),
        lambda: client.payments.prepare("p", "void", idempotency_key="k"),
        lambda: client.payments.capture_prepare("p", "1", idempotency_key="k"),
        lambda: client.payments.release_prepare("p", idempotency_key="k"),
        lambda: client.payments.close_dispute_prepare("p", idempotency_key="k"),
    ]
    for call in calls:
        call()
        assert route.calls.last.request.headers["idempotency-key"] == "k"
    client.payments.void_prepare("p")
    assert "idempotency-key" not in route.calls.last.request.headers


def test_an_empty_id_never_becomes_the_list_route(client: Rail0Client) -> None:
    with pytest.raises(ValueError):
        client.payments.get("")
    with pytest.raises(ValueError):
        client.payments.prepare("p", "..")  # type: ignore[arg-type]


def test_payment_methods_take_exactly_one_filter(client: Rail0Client) -> None:
    for args in ({}, {"account_id": "a", "address": "0x"}):
        with pytest.raises(ValueError, match="exactly one"):
            client.payment_methods.list(**args)


@pytest.mark.parametrize(
    ("params", "message"),
    [
        ({"no_minimum": True}, "label required"),
        ({"label": " ", "no_minimum": True}, "label required"),
        ({"label": "a"}, "state the venue's deposit minimum"),
        ({"label": "a", "min_amount": " "}, "may not be blank"),
        ({"label": "a", "min_amount": "1", "no_minimum": True}, "not both"),
    ],
)
def test_a_destination_states_its_label_and_minimum(
    client: Rail0Client, params: Any, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        client.payout_destinations.create(params)


def test_resolve_chain() -> None:
    chains: Any = [
        {"chain_id": 1, "slug": "arc", "network_type": "mainnet"},
        {"chain_id": 2, "slug": "arc", "network_type": "testnet"},
        {"chain_id": 3, "slug": "base", "network_type": "mainnet"},
    ]
    assert resolve_chain(chains, "BASE")["chain_id"] == 3
    assert resolve_chain(chains, 2)["chain_id"] == resolve_chain(chains, "2")["chain_id"] == 2
    for ref, message in (
        ("arc", "ambiguous"),
        ("nope", "Available slugs: arc, base"),
        ("", "empty"),
    ):
        with pytest.raises(ValueError, match=message):
            resolve_chain(chains, ref)
