from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from rail0 import Rail0Client

BASE = "https://gateway.test"


@pytest.fixture
def client() -> Iterator[Rail0Client]:
    with Rail0Client(BASE) as c:
        yield c


@pytest.fixture(scope="session")
def vectors() -> Any:
    """Signatures and messages produced by the TypeScript SDK (v1.15.0) from the same inputs."""
    return json.loads((Path(__file__).parent / "fixtures" / "ts_sdk_vectors.json").read_text())


@pytest.fixture
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """The waits between retries, recorded instead of slept."""
    out: list[float] = []
    monkeypatch.setattr("rail0.core.http.time.sleep", out.append)
    return out
