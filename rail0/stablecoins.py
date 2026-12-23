"""Stablecoin addresses and capabilities for supported EVM networks.

A convenience table, not the gateway's catalogue: ``client.tokens.list()`` says what a payment
can use. Testnet lists are the tokens the RAIL0 deployment there accepts.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StablecoinInfo:
    """Static metadata for a single stablecoin on a specific chain."""

    address: str
    """Checksummed contract address."""

    decimals: int

    eip3009: bool
    """Supports transferWithAuthorization (EIP-3009). Required by RAIL0."""

    eip2612: bool
    """Supports permit (EIP-2612). Not used by RAIL0."""

    bridged: bool = False
    """A bridge-wrapped variant, which may support neither extension."""


@dataclass(frozen=True)
class ChainStablecoins:
    chain_id: int
    tokens: dict[str, StablecoinInfo]


stablecoins: dict[str, ChainStablecoins] = {
    "ethereum": ChainStablecoins(
        chain_id=1,
        tokens={
            "USDC": StablecoinInfo(
                address="0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
                decimals=6,
                eip3009=True,
                eip2612=False,
            ),
            "EURC": StablecoinInfo(
                address="0x1aBaEA1f7C830bD89Acc67eC4af516284b1bC33c",
                decimals=6,
                eip3009=True,
                eip2612=False,
            ),
            "PYUSD": StablecoinInfo(
                address="0x6c3ea9036406852006290770BEdFcAbA0e23A0e8",
                decimals=6,
                eip3009=True,
                eip2612=False,
            ),
            "USDT": StablecoinInfo(
                address="0xdAC17F958D2ee523a2206206994597C13D831ec7",
                decimals=6,
                eip3009=False,
                eip2612=False,
            ),
            "DAI": StablecoinInfo(
                address="0x6B175474E89094C44Da98b954EedeAC495271d0F",
                decimals=18,
                eip3009=False,
                eip2612=True,
            ),
        },
    ),
    "base": ChainStablecoins(
        chain_id=8453,
        tokens={
            "USDC": StablecoinInfo(
                address="0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
                decimals=6,
                eip3009=True,
                eip2612=False,
            ),
            "EURC": StablecoinInfo(
                address="0x60a3E35Cc302bFA44Cb288Bc5a4F316Fdb1adb42",
                decimals=6,
                eip3009=True,
                eip2612=False,
            ),
            "USDbC": StablecoinInfo(
                address="0xd9aAEc86B65D86f6A7B5B1b0c42FFA531710b6CA",
                decimals=6,
                eip3009=False,
                eip2612=False,
                bridged=True,
            ),
        },
    ),
    "polygon": ChainStablecoins(
        chain_id=137,
        tokens={
            "USDC": StablecoinInfo(
                address="0x3c499c542cEF5E3811e1192ce70d8cC03d5c3359",
                decimals=6,
                eip3009=True,
                eip2612=False,
            ),
            "USDC.e": StablecoinInfo(
                address="0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174",
                decimals=6,
                eip3009=True,
                eip2612=False,
                bridged=True,
            ),
            "USDT": StablecoinInfo(
                address="0xc2132D05D31c914a87C6611C10748AEb04B58e8F",
                decimals=6,
                eip3009=False,
                eip2612=False,
            ),
            "DAI": StablecoinInfo(
                address="0x8f3Cf7ad23Cd3CaDbD9735AFf958023239c6A063",
                decimals=18,
                eip3009=False,
                eip2612=False,
            ),
        },
    ),
    "arbitrumOne": ChainStablecoins(
        chain_id=42161,
        tokens={
            "USDC": StablecoinInfo(
                address="0xaf88d065e77c8cC2239327C5EDb3A432268e5831",
                decimals=6,
                eip3009=True,
                eip2612=False,
            ),
            "USDC.e": StablecoinInfo(
                address="0xFF970A61A04b1cA14834A43f5dE4533eBDDB5CC8",
                decimals=6,
                eip3009=False,
                eip2612=False,
                bridged=True,
            ),
            "USDT": StablecoinInfo(
                address="0xFd086bC7CD5C481DCC9C85ebE478A1C0b69FCbb9",
                decimals=6,
                eip3009=False,
                eip2612=False,
            ),
            "DAI": StablecoinInfo(
                address="0xDA10009cBd5D07dd0CeCc66161FC93D7c9000da1",
                decimals=18,
                eip3009=False,
                eip2612=True,
            ),
        },
    ),
    "optimism": ChainStablecoins(
        chain_id=10,
        tokens={
            "USDC": StablecoinInfo(
                address="0x0b2C639c533813f4Aa9D7837CAf62653d097Ff85",
                decimals=6,
                eip3009=True,
                eip2612=False,
            ),
            "USDC.e": StablecoinInfo(
                address="0x7F5c764cBc14f9669B88837ca1490cCa17c31607",
                decimals=6,
                eip3009=False,
                eip2612=False,
                bridged=True,
            ),
            "USDT": StablecoinInfo(
                address="0x94b008aA00579c1307B0EF2c499aD98a8ce58e58",
                decimals=6,
                eip3009=False,
                eip2612=False,
            ),
            "DAI": StablecoinInfo(
                address="0xDA10009cBd5D07dd0CeCc66161FC93D7c9000da1",
                decimals=18,
                eip3009=False,
                eip2612=True,
            ),
        },
    ),
    "avalanche": ChainStablecoins(
        chain_id=43114,
        tokens={
            "USDC": StablecoinInfo(
                address="0xB97EF9Ef8734C71904D8002F8b6Bc66Dd9c48a6E",
                decimals=6,
                eip3009=True,
                eip2612=False,
            ),
            "USDC.e": StablecoinInfo(
                address="0xA7D7079b0FEaD91F3e65f86E8915Cb59c1a4C664",
                decimals=6,
                eip3009=False,
                eip2612=False,
                bridged=True,
            ),
            "USDT": StablecoinInfo(
                address="0x9702230A8Ea53601f5cD2dc00fDBc13d4dF4A8c7",
                decimals=6,
                eip3009=False,
                eip2612=False,
            ),
        },
    ),
    "celo": ChainStablecoins(
        chain_id=42220,
        tokens={
            "USDC": StablecoinInfo(
                address="0xcebA9300f2b948710d2De3250b7Ad3e4aFb0e50a",
                decimals=6,
                eip3009=True,
                eip2612=False,
            ),
            "cUSD": StablecoinInfo(
                address="0x765DE816845861e75A25fCA122bb6898B8B1282a",
                decimals=18,
                eip3009=True,
                eip2612=False,
            ),
            "cEUR": StablecoinInfo(
                address="0xD8763CBa276a3738E6DE85b4b3bF5FDed6D6cA73",
                decimals=18,
                eip3009=True,
                eip2612=False,
            ),
        },
    ),
    "arc-testnet": ChainStablecoins(
        chain_id=5042002,
        tokens={
            "USDC": StablecoinInfo(
                address="0x3600000000000000000000000000000000000000",
                decimals=6,
                eip3009=True,
                eip2612=True,
            ),
            "EURC": StablecoinInfo(
                address="0x89B50855Aa3bE2F677cD6303Cec089B5F319D72a",
                decimals=6,
                eip3009=True,
                eip2612=True,
            ),
        },
    ),
    "celo-sepolia": ChainStablecoins(
        chain_id=11142220,
        tokens={
            "USDC": StablecoinInfo(
                address="0x01C5C0122039549AD1493B8220cABEdD739BC44E",
                decimals=6,
                eip3009=True,
                eip2612=True,
            ),
            "USD₮": StablecoinInfo(
                address="0xd077A400968890Eacc75cdc901F0356c943e4fDb",
                decimals=6,
                eip3009=True,
                eip2612=True,
            ),
        },
    ),
    "ethereum-sepolia": ChainStablecoins(
        chain_id=11155111,
        tokens={
            "USDC": StablecoinInfo(
                address="0x1c7D4B196Cb0C7B01d743Fbc6116a902379C7238",
                decimals=6,
                eip3009=True,
                eip2612=True,
            ),
            "PYUSD": StablecoinInfo(
                address="0xCaC524BcA292aaade2DF8A05cC58F0a65B1B3bB9",
                decimals=6,
                eip3009=True,
                eip2612=True,
            ),
        },
    ),
}


def chain_info(chain: str) -> ChainStablecoins | None:
    """The entry for a chain name (a key of ``stablecoins``), or None when unknown."""
    return stablecoins.get(chain)


def eip3009_tokens(chain: str) -> dict[str, StablecoinInfo]:
    """The chain's tokens that support EIP-3009, by symbol. KeyError on an unknown chain."""
    return {s: t for s, t in stablecoins[chain].tokens.items() if t.eip3009}


def eip2612_tokens(chain: str) -> dict[str, StablecoinInfo]:
    """The chain's tokens that support EIP-2612, by symbol. KeyError on an unknown chain."""
    return {s: t for s, t in stablecoins[chain].tokens.items() if t.eip2612}
