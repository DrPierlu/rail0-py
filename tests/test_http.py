from __future__ import annotations

import socket
import threading
import time
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest
import respx

from rail0 import LogEntry, Rail0ApiError, Rail0Client, throttle_delay
from rail0.core.path import path, query

from .conftest import BASE

LIMITED = {"code": "rate_limited", "title": "Too many", "detail": "Slow down"}


# ── Paths and queries ────────────────────────────────────────────────


def test_path_keeps_a_value_in_its_segment() -> None:
    assert path("/a/{}/b/{}", "x/../y?z#", 7) == "/a/x%2F..%2Fy%3Fz%23/b/7"


@pytest.mark.parametrize("bad", ["", ".", ".."])
def test_path_refuses_an_id_that_changes_the_route(bad: str) -> None:
    with pytest.raises(ValueError, match="invalid path segment"):
        path("/payments/{}", bad)


def test_query() -> None:
    assert query(None) == query({"a": None, "b": []}) == ""
    assert query({"s": ["a", "b&c"], "ok": True, "no": False, "n": 0, "after": ""}) == (
        "?s=a,b%26c&ok=true&no=false&n=0&after="
    )


# ── Errors ───────────────────────────────────────────────────────────


@respx.mock
def test_api_error(client: Rail0Client) -> None:
    respx.get(f"{BASE}/health").respond(429, json=LIMITED, headers={"Retry-After": "7"})
    with pytest.raises(Rail0ApiError) as info:
        client.health.get()
    err = info.value
    assert (err.status, err.code, err.title, err.detail, err.retry_after) == (
        429,
        "rate_limited",
        "Too many",
        "Slow down",
        7,
    )
    assert str(err) == "Slow down"
    assert err.hint


@respx.mock
def test_an_answer_that_is_not_the_gateways(client: Rail0Client) -> None:
    respx.get(f"{BASE}/health").respond(502, html="<h1>Bad gateway</h1>")
    with pytest.raises(Rail0ApiError) as info:
        client.health.get()
    assert (info.value.code, str(info.value), info.value.hint) == (
        "unknown_error",
        "HTTP 502",
        None,
    )


# ── Retries ──────────────────────────────────────────────────────────


@respx.mock
def test_a_read_is_retried_on_a_network_error(sleeps: list[float]) -> None:
    route = respx.get(f"{BASE}/health").mock(
        side_effect=[
            httpx.ConnectError("x"),
            httpx.ReadTimeout("x"),
            httpx.Response(200, json={"a": 1}),
        ]
    )
    answer: Any = Rail0Client(BASE, max_retries=2).health.get()
    assert answer == {"a": 1}
    assert route.call_count == 3
    assert sleeps == [0.2, 0.4]


@respx.mock
def test_a_write_is_never_retried_on_a_network_error(sleeps: list[float]) -> None:
    route = respx.post(f"{BASE}/payouts/p/submit").mock(side_effect=httpx.ReadTimeout("x"))
    with pytest.raises(httpx.ReadTimeout):
        Rail0Client(BASE, max_retries=3, retry_on_429=True).payouts.submit(
            "p", {"signed_transaction": "0x"}
        )
    assert route.call_count == 1
    assert sleeps == []


@respx.mock
def test_an_http_error_is_not_retried(sleeps: list[float]) -> None:
    route = respx.get(f"{BASE}/health").respond(503)
    with pytest.raises(Rail0ApiError):
        Rail0Client(BASE, max_retries=3, retry_on_429=True).health.get()
    assert route.call_count == 1


@respx.mock
def test_a_429_is_retried_only_when_asked(sleeps: list[float]) -> None:
    limited = httpx.Response(429, json=LIMITED, headers={"Retry-After": "5"})
    route = respx.post(f"{BASE}/auth/nonces").mock(
        side_effect=[limited, limited, httpx.Response(200, json={"nonce": "n"})]
    )
    with pytest.raises(Rail0ApiError):
        Rail0Client(BASE, max_retries=3).auth.get_nonce()
    assert route.call_count == 1
    # On its own, without max_retries, the flag allows one retry. A POST too: nothing ran.
    assert Rail0Client(BASE, retry_on_429=True).auth.get_nonce() == {"nonce": "n"}
    assert len(sleeps) == 1
    assert 5 <= sleeps[0] < 5.2


def test_throttle_delay() -> None:
    def delay(retry_after: float | None, attempt: int = 1, jitter: float = 0.5) -> float:
        return throttle_delay(
            retry_after=retry_after, attempt=attempt, base=1, cap=60, jitter=jitter
        )

    assert delay(10) == 10.5
    assert delay(600) == 60.5
    assert delay(0) == delay(-1) == delay(None) == delay(float("nan")) == 0.75
    assert delay(None, attempt=3, jitter=0) == 2
    assert delay(None, attempt=20) == 60


# ── Lists ────────────────────────────────────────────────────────────


@respx.mock
def test_pagination(client: Rail0Client) -> None:
    respx.get(f"{BASE}/payments").respond(
        json=[{"id": "a"}],
        headers={
            "x-page": "2",
            "x-per-page": "1",
            "x-total-count": "3",
            "x-total-pages": "3",
            "Link": '</payments?page=1>; rel="prev", </payments?page=3>; rel="next"',
        },
    )
    assert client.payments.list(page=2) == {
        "data": [{"id": "a"}],
        "meta": {
            "page": 2,
            "per_page": 1,
            "total": 3,
            "total_pages": 3,
            "links": {"prev": "/payments?page=1", "next": "/payments?page=3"},
        },
    }


@respx.mock
def test_cursor(client: Rail0Client) -> None:
    route = respx.get(f"{BASE}/events")
    route.respond(json=[], headers={"x-next-cursor": "c1"})
    assert client.events.list()["meta"]["next_cursor"] == "c1"
    route.respond(json=[], headers={"Link": '</events?after=c%2F2>; rel="next"'})
    assert client.events.list()["meta"]["next_cursor"] == "c/2"
    route.respond(json=[])
    assert "next_cursor" not in client.events.list()["meta"]


# ── Headers and log ──────────────────────────────────────────────────


@respx.mock
def test_token_replaces_the_callers_own_header() -> None:
    route = respx.get(f"{BASE}/health").respond(json={})
    c = Rail0Client(f"{BASE}/", headers={"authorization": "Bearer old", "X-A": "1"})
    c.set_auth_token("new")
    c.health.get()
    assert route.calls.last.request.headers.get_list("authorization") == ["Bearer new"]
    assert route.calls.last.request.headers["x-a"] == "1"
    c.set_auth_token(None)
    c.health.get()
    assert "authorization" not in route.calls.last.request.headers


@respx.mock
def test_log(sleeps: list[float]) -> None:
    respx.get(f"{BASE}/health").mock(
        side_effect=[httpx.ConnectError("down"), httpx.Response(200, json={"ok": True})]
    )
    seen: list[LogEntry] = []
    Rail0Client(BASE, max_retries=1, logger=seen.append).health.get()
    assert [(e.attempt, e.status, e.will_retry, e.response_body) for e in seen] == [
        (1, None, True, None),
        (2, 200, False, {"ok": True}),
    ]
    assert isinstance(seen[0].error, httpx.ConnectError)


# ── A body that never arrives ────────────────────────────────────────
# On a real socket: a mock hands over a whole response, and what matters here happens between
# its headers and its body.

HEAD = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\n"


class Server:
    def __init__(self) -> None:
        self.sock = socket.create_server(("127.0.0.1", 0))
        self.url = f"http://127.0.0.1:{self.sock.getsockname()[1]}"
        self.hits = 0
        self.answer: Callable[[socket.socket], None] = lambda s: None
        self.open: list[socket.socket] = []
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        while True:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            self.open.append(conn)
            conn.recv(65536)
            self.hits += 1
            try:
                self.answer(conn)
            except OSError:
                pass

    def close(self) -> None:
        for s in [self.sock, *self.open]:
            s.close()


@pytest.fixture
def server() -> Iterator[Server]:
    s = Server()
    yield s
    s.close()


def stall(s: socket.socket) -> None:
    s.sendall(HEAD + b"Content-Length: 50\r\n\r\n")


def cut(s: socket.socket) -> None:
    stall(s)
    s.close()


# The system reports a closed connection as an early end or as a reset.
CUT = (httpx.RemoteProtocolError, httpx.ReadError)


def empty(s: socket.socket) -> None:
    s.sendall(HEAD + b"Content-Length: 0\r\n\r\n")
    s.close()


def trickle(s: socket.socket) -> None:
    s.sendall(HEAD + b"Content-Length: 5000\r\n\r\n")
    for _ in range(100):
        s.sendall(b" ")
        time.sleep(0.03)


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        (stall, httpx.ReadTimeout),
        (trickle, httpx.ReadTimeout),
        (cut, CUT),
        (empty, httpx.RemoteProtocolError),
    ],
)
def test_a_lost_body_is_an_error(
    server: Server, answer: Callable[[socket.socket], None], error: Any
) -> None:
    server.answer = answer
    start = time.monotonic()
    with pytest.raises(error):
        Rail0Client(server.url, timeout=0.2, max_retries=2, retry_delay=0).payouts.submit(
            "p", {"signed_transaction": "0x"}
        )
    assert server.hits == 1
    assert time.monotonic() - start < 1.5


def test_a_read_that_lost_its_body_is_retried(server: Server) -> None:
    server.answer = cut
    with pytest.raises(CUT):
        Rail0Client(server.url, max_retries=2, retry_delay=0).health.get()
    assert server.hits == 3


def test_an_error_keeps_its_status_when_its_body_stalls(server: Server) -> None:
    server.answer = lambda s: s.sendall(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 50\r\n\r\n")
    with pytest.raises(Rail0ApiError) as info:
        Rail0Client(server.url, timeout=0.2).health.get()
    assert info.value.status == 502


@respx.mock
def test_a_204_has_no_body(client: Rail0Client) -> None:
    respx.delete(f"{BASE}/webhooks/w").respond(204)
    client.webhooks.delete("w")
