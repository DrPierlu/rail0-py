"""Cash out: register a destination, prove it, then pay it.

A payout is a token transfer from the merchant's wallet to a deposit address at a venue. The
gateway builds it, the SDK checks it is exactly the one asked for, the merchant's key signs it.
"""

import time

from rail0 import (
    PAYOUT_DETAILS_CONFIRMATION,
    PayoutSubmitError,
    Rail0Client,
    address_from_private_key,
)
from rail0.resources.types import Payout

# Public Hardhat test key. Never put a real key in the code.
MERCHANT_KEY = "0x59c6995e998f97a5a0044966f0945389dc9e86dae88c7a8412f4603b6b78690d"
CHAIN_ID = 5042002  # Arc Testnet
USDC = "0x3600000000000000000000000000000000000000"
USDC_DECIMALS = 6  # from your own records, never from the gateway
MINIMUM = "11000000"  # the venue's deposit minimum, in base units
DEPOSIT_ADDRESS = "0x1111111111111111111111111111111111111111"  # issued by the venue


def settle(client: Rail0Client, payout_id: str) -> Payout:
    while True:
        payout = client.payouts.get(payout_id)
        if payout["status"] in ("confirmed", "failed"):
            return payout
        time.sleep(3)


with Rail0Client("https://api.rail0.xyz") as merchant:
    session = merchant.auth.login(MERCHANT_KEY, "api.rail0.xyz")
    account_id = session["account_id"]
    assert account_id, "this wallet belongs to no account"
    wallet = merchant.wallets.get(account_id, address_from_private_key(MERCHANT_KEY))

    # 1. Register it, once the merchant has confirmed the details.
    print(PAYOUT_DETAILS_CONFIRMATION)
    print(f"{DEPOSIT_ADDRESS}, chain {CHAIN_ID}, USDC, minimum 11 USDC")
    if input("Confirm? (yes/no) ") != "yes":
        raise SystemExit("not confirmed")
    destination = merchant.payout_destinations.create(
        {
            "wallet_id": wallet["id"],
            "chain_id": CHAIN_ID,
            "token": USDC,
            "address": DEPOSIT_ADDRESS,
            "label": "Exchange deposit",
            "min_amount": MINIMUM,
            "confirm_details": True,
        }
    )

    # 2. Prove it. The gateway decides the amount of a proof, so cap it.
    proof = merchant.payouts.prepare_and_submit(
        {"destination_id": destination["id"], "purpose": "proof"},
        MERCHANT_KEY,
        destination=destination,
        max_amount=MINIMUM,
    )
    if settle(merchant, proof["id"])["status"] != "confirmed":
        raise SystemExit("the proof failed")
    input("Press Enter once the VENUE shows the proof as credited. ")
    merchant.payout_destinations.confirm(destination["id"])

    # 3. Pay it.
    print("Available:", merchant.payout_destinations.reserves(destination["id"]).get("available"))
    try:
        payout = merchant.payouts.prepare_and_submit(
            {"destination_id": destination["id"], "amount": "250.00"},
            MERCHANT_KEY,
            destination=destination,
            decimals=USDC_DECIMALS,
        )
    except PayoutSubmitError as err:
        # It may be on its way: look at it, never prepare another one blindly.
        payout = merchant.payouts.get(err.payout_id)
    settled = settle(merchant, payout["id"])
    print(settled["status"], settled.get("transaction_hash"), settled.get("error_code"))
