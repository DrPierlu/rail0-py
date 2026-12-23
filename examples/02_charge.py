"""One-step payment: the buyer signs, the merchant charges. No escrow."""

from rail0 import Rail0Client, address_from_private_key, sign_payment, sign_transaction

BASE_URL = "https://api.rail0.xyz"
DOMAIN = "api.rail0.xyz"

# Public Hardhat test keys. Never put a real key in the code.
BUYER_KEY = "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"
MERCHANT_KEY = "0x59c6995e998f97a5a0044966f0945389dc9e86dae88c7a8412f4603b6b78690d"

with Rail0Client(BASE_URL) as buyer, Rail0Client(BASE_URL) as merchant:
    buyer.auth.login(BUYER_KEY, DOMAIN)
    merchant.auth.login(MERCHANT_KEY, DOMAIN)

    created = buyer.payments.create(
        {
            "chain_id": 5042002,  # Arc Testnet
            "mode": "charge",
            "amount": "25.00",
            "token": "0x3600000000000000000000000000000000000000",  # USDC
            "payer": address_from_private_key(BUYER_KEY),
            "payee": address_from_private_key(MERCHANT_KEY),
        },
        idempotency_key="cart-1042",  # repeating the call returns the same payment
    )
    payment_id = created["rail0_id"]
    signature = sign_payment(BUYER_KEY, created, amount="25.00")
    buyer.payments.sign(payment_id, {"signature": signature.to_hex()})

    payment = merchant.payments.get(payment_id)
    prepared = merchant.payments.charge_prepare(payment_id)
    raw = sign_transaction(
        prepared["unsigned_transaction"], MERCHANT_KEY, payment=payment, operation="charge"
    )
    print(merchant.payments.charge(payment_id, {"signed_transaction": raw})["status"])
