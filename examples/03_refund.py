"""Refund, all or in part, in two phases: sign an authorization, then the transaction.

python examples/03_refund.py <payment id> <amount>
"""

import sys

from rail0 import Rail0Client, sign_refund, sign_transaction

# Public Hardhat test key. Never put a real key in the code.
MERCHANT_KEY = "0x59c6995e998f97a5a0044966f0945389dc9e86dae88c7a8412f4603b6b78690d"

payment_id, amount = sys.argv[1:]

with Rail0Client("https://api.rail0.xyz") as merchant:
    merchant.auth.login(MERCHANT_KEY, "api.rail0.xyz")
    payment = merchant.payments.get(payment_id)

    # 1. The authorization that lets RAIL0 take the refund from the merchant's wallet.
    phase1 = merchant.payments.refund_prepare(payment_id, {"amount": amount})
    signature = sign_refund(MERCHANT_KEY, phase1, payment=payment, amount=amount)

    # 2. The transaction. The reason and the note are stored by this call.
    phase2 = merchant.payments.refund_prepare(
        payment_id,
        {"amount": amount, "signature": signature.to_hex(), "reason": "returned"},
    )
    raw = sign_transaction(
        phase2["unsigned_transaction"],
        MERCHANT_KEY,
        payment=payment,
        operation="refund",
        amount=amount,
    )
    print(merchant.payments.refund(payment_id, {"signed_transaction": raw})["status"])
