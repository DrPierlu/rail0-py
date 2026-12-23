"""Merchant analytics. The gateway's OpenAPI leaves these answers untyped: the types are here."""

from __future__ import annotations

from typing import Literal, TypedDict, cast

from ..core.http import HttpClient
from ..core.path import query
from .types import PaymentMode, PaymentStatus

AnalyticsInterval = Literal["day", "week", "month"]
AnalyticsDimension = Literal["token", "chain", "mode", "status", "operation"]


class AnalyticsFilters(TypedDict, total=False):
    mode: PaymentMode
    status: PaymentStatus
    token: str
    """Token address. With ``chain_id``, it scopes the volume to one token."""
    chain_id: int
    to: str
    """Payments created at or before this ISO-8601 time. ``from_`` is the other end."""
    from_: str
    """Sent as ``from``, which is a Python keyword."""
    payee: str
    """One of the account's own wallets."""


class AnalyticsVolume(TypedDict):
    """Volume of one token on one chain, in base units."""

    chain_id: int | None
    chain_name: str | None
    token: str
    symbol: str | None
    decimals: int | None
    orders: int
    gross: str
    """Authorized or charged."""
    settled: str
    """Held by the payee, net of refunds."""
    escrowed: str
    """Neither captured nor returned yet."""
    captured: str
    refunded: str


class AnalyticsGas(TypedDict):
    """Gas the merchant's transactions cost on ONE chain, in its native token."""

    chain_id: int | None
    chain_name: str | None
    symbol: str | None
    decimals: int | None
    orders: int | None
    spent: str
    wasted: str
    """Burned by transactions that reverted."""
    confirmed: int
    failed: int
    confirmation_secs: float | None


class AnalyticsGasSlice(AnalyticsGas):
    key: str
    """The payment status or the operation of the slice."""


class AnalyticsFailure(TypedDict):
    code: str
    transactions: int


class AnalyticsSummary(TypedDict):
    orders: int
    disputed: int
    refund_rate: float
    dispute_rate: float
    failed_rate: float
    """Per TRANSACTION, not per payment."""
    by_status: dict[str, int]
    failures: list[AnalyticsFailure]
    volume: list[AnalyticsVolume]
    gas: list[AnalyticsGas]
    gas_by_status: list[AnalyticsGasSlice]
    gas_by_operation: list[AnalyticsGasSlice]


class AnalyticsBucket(TypedDict):
    bucket: str
    orders: int
    volume: str | None
    """Only when one token on one chain is filtered."""


class AnalyticsRow(TypedDict, total=False):
    key: str | int
    orders: int
    token: str | None
    chain_id: int | None
    decimals: int | None
    volume: str | None
    transactions: int | None
    """``operation`` rows only: how many times it ran."""


def _query(filters: AnalyticsFilters | None, **extra: str) -> str:
    params: dict[str, object] = {**(filters or {}), **extra}
    if "from_" in params:
        params["from"] = params.pop("from_")
    return query(params)


class AnalyticsResource:
    """The account's own sales, as payee. An account-less session is refused (403)."""

    def __init__(self, http: HttpClient) -> None:
        self._http = http

    def summary(self, filters: AnalyticsFilters | None = None) -> AnalyticsSummary:
        """Counts, rates, volume per token and gas per chain."""
        return cast(AnalyticsSummary, self._http.get("/analytics/summary" + _query(filters)))

    def timeseries(
        self, filters: AnalyticsFilters | None = None, *, interval: AnalyticsInterval = "day"
    ) -> list[AnalyticsBucket]:
        """Payments per time bucket, oldest first."""
        route = "/analytics/timeseries" + _query(filters, interval=interval)
        return cast(list[AnalyticsBucket], self._http.get(route))

    def breakdown(
        self, filters: AnalyticsFilters | None = None, *, by: AnalyticsDimension
    ) -> list[AnalyticsRow]:
        """Payments per value of a dimension."""
        route = "/analytics/breakdown" + _query(filters, by=by)
        return cast(list[AnalyticsRow], self._http.get(route))
