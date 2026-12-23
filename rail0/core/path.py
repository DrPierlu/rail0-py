"""Request paths whose interpolated values are each ONE encoded segment."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from urllib.parse import quote


def segment(value: str | int) -> str:
    """Encode one path value so that it stays inside its segment.

    An id pasted in raw and containing ``/``, ``..``, ``?`` or ``#`` would address another
    route than the method named, with the caller's token. An empty value, ``.`` and ``..``
    are refused instead of encoded: dots survive encoding, and an empty id would silently
    turn ``payments.get("")`` into the list route. The other rail0 SDKs refuse the same three.
    """
    text = str(value)
    if text in ("", ".", ".."):
        raise ValueError(f'invalid path segment {text!r}: an id cannot be empty, "." or ".."')
    return quote(text, safe="")


def path(template: str, *values: str | int) -> str:
    """Fill the ``{}`` of a route template with encoded segments."""
    return template.format(*(segment(v) for v in values))


def query(params: Mapping[str, Any] | None) -> str:
    """Serialize filters into a query string (``""`` when there is nothing to send).

    ``None`` and empty lists are dropped. A list is ONE comma-separated parameter
    (``status=authorized,expired``), as the gateway documents for its multi-value filters:
    each element is encoded on its own so that the commas stay literal. A bool is sent as
    ``true`` / ``false``.
    """
    pairs = []
    for key, value in (params or {}).items():
        if value is None:
            continue
        if isinstance(value, (list, tuple)):
            if value:
                pairs.append(f"{key}={','.join(_scalar(v) for v in value)}")
        else:
            pairs.append(f"{key}={_scalar(value)}")
    return f"?{'&'.join(pairs)}" if pairs else ""


def _scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return quote(str(value), safe="")
