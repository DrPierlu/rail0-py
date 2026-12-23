"""Escrow flow: create, sign, authorize, capture.

Each party acts from its own session: the buyer creates and signs the payment, the merchant
authorizes it (funds to escrow) and captures it (escrow to merchant). Instead of a capture, the
merchant can void it; once the authorization has expired, either party can release it.
"""

import time

from rail0 import Rail0Client, address_from_private_key, sign_payment, sign_transaction

BASE_URL = "https://api.rail0.xyz"
DOMAIN = "api.rail0.xyz"
AMOUNT = "50.00"

# Public Hardhat test keys. Never put a real key in the code.
BUYER_KEY = "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"
MERCHANT_KEY = "0x59c6995e998f97a5a0044966f0945389dc9e86dae88c7a8412f4603b6b78690d"


def settle(client: Rail0Client, payment_id: str) -> None:
    """Wait until no transaction of the payment is on its way."""
    while client.payments.get(payment_id).get("in_flight"):
        time.sleep(3)


with Rail0Client(BASE_URL) as buyer, Rail0Client(BASE_URL) as merchant:
    buyer.auth.login(BUYER_KEY, DOMAIN)
    merchant.auth.login(MERCHANT_KEY, DOMAIN)

    # 1. The buyer creates the payment and signs its authorization.
    created = buyer.payments.create(
        {
            "chain_id": 5042002,  # Arc Testnet
            "mode": "authorize",
            "amount": AMOUNT,
            "token": "0x3600000000000000000000000000000000000000",  # USDC
            "payer": address_from_private_key(BUYER_KEY),
            "payee": address_from_private_key(MERCHANT_KEY),
        }
    )
    payment_id = created["rail0_id"]
    signature = sign_payment(BUYER_KEY, created, amount=AMOUNT)
    buyer.payments.sign(payment_id, {"signature": signature.to_hex()})

    # 2. The merchant authorizes. The payment is what the transaction is checked against.
    payment = merchant.payments.get(payment_id)
    prepared = merchant.payments.authorize_prepare(payment_id)
    raw = sign_transaction(
        prepared["unsigned_transaction"], MERCHANT_KEY, payment=payment, operation="authorize"
    )
    merchant.payments.authorize(payment_id, {"signed_transaction": raw})
    settle(merchant, payment_id)

    # 3. The merchant captures, once the goods are on their way.
    prepared = merchant.payments.capture_prepare(payment_id, AMOUNT)
    raw = sign_transaction(
        prepared["unsigned_transaction"],
        MERCHANT_KEY,
        payment=payment,
        operation="capture",
        amount=AMOUNT,
    )
    merchant.payments.capture(payment_id, {"signed_transaction": raw})
    settle(merchant, payment_id)

    print(merchant.payments.get(payment_id)["status"])
