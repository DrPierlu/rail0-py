"""Hex, Keccak-256 and secp256k1 primitives shared by the signers and the checks."""

from __future__ import annotations

import re
from dataclasses import dataclass

import coincurve
from Crypto.Hash import keccak

PrivateKey = str | bytes
"""32 bytes, raw or as hex with or without ``0x``."""


@dataclass(frozen=True)
class Signature:
    """A recoverable secp256k1 signature."""

    v: int
    """27 or 28."""
    r: str
    """0x and 64 hex digits."""
    s: str
    """0x and 64 hex digits."""

    def to_hex(self) -> str:
        """The 65-byte ``0x`` r ‖ s ‖ v string ``payments.sign`` and the refund prepare take."""
        return f"{self.r}{self.s[2:]}{self.v:02x}"


def keccak256(data: bytes) -> bytes:
    return keccak.new(digest_bits=256, data=data).digest()


def strip_hex(text: str) -> str:
    """Trim, lowercase and drop a ``0x`` / ``0X`` prefix.

    The one normalization of the package: the bytes that get signed are the bytes that were
    checked.
    """
    return text.strip().lower().removeprefix("0x")


def hex_to_bytes(text: str) -> bytes:
    """Decode hex strictly: an odd length or a non-hex character raises ValueError."""
    raw = strip_hex(text)
    if len(raw) % 2 or not re.fullmatch(r"[0-9a-f]*", raw):
        raise ValueError("invalid hex string")
    return bytes.fromhex(raw)


def is_address(value: object) -> bool:
    """0x and 40 hex digits, any case: the checksum is not enforced."""
    return isinstance(value, str) and bool(re.fullmatch(r"0[xX][0-9a-fA-F]{40}", value.strip()))


def _key(private_key: PrivateKey) -> coincurve.PrivateKey:
    raw = hex_to_bytes(private_key) if isinstance(private_key, str) else bytes(private_key)
    if len(raw) != 32:
        raise ValueError("a private key is 32 bytes")
    return coincurve.PrivateKey(raw)


def sign_digest(private_key: PrivateKey, digest: bytes) -> Signature:
    """Sign a 32-byte digest: deterministic (RFC 6979), low s."""
    raw = _key(private_key).sign_recoverable(digest, hasher=None)  # r ‖ s ‖ recovery id
    return Signature(v=raw[64] + 27, r=f"0x{raw[:32].hex()}", s=f"0x{raw[32:64].hex()}")


def address_from_private_key(private_key: PrivateKey) -> str:
    """The EIP-55 checksummed address a private key signs as."""
    public = _key(private_key).public_key.format(compressed=False)  # 0x04 ‖ X ‖ Y
    lower = keccak256(public[1:])[12:].hex()
    checksum = keccak256(lower.encode()).hex()
    return "0x" + "".join(
        c.upper() if int(h, 16) >= 8 else c for c, h in zip(lower, checksum, strict=False)
    )


def personal_sign(private_key: PrivateKey, message: str) -> str:
    """EIP-191 personal_sign. Returns the 65-byte signature as 0x hex."""
    raw = message.encode()
    prefix = f"\x19Ethereum Signed Message:\n{len(raw)}".encode()
    return sign_digest(private_key, keccak256(prefix + raw)).to_hex()
