"""The buyer opens a dispute, then closes it. A dispute is a signal: it moves no money.

python examples/04_dispute.py <payment id> open|close
"""

import sys

from rail0 import DISPUTE_OPEN_REASONS, Rail0Client, sign_transaction

# Public Hardhat test key. Never put a real key in the code.
BUYER_KEY = "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"

payment_id, action = sys.argv[1:]

with Rail0Client("https://api.rail0.xyz") as buyer:
    buyer.auth.login(BUYER_KEY, "api.rail0.xyz")
    payment = buyer.payments.get(payment_id)

    if action == "open":
        print("Reasons:", ", ".join(r.code for r in DISPUTE_OPEN_REASONS))
        prepared = buyer.payments.dispute_prepare(payment_id, "not_received")
        raw = sign_transaction(
            prepared["unsigned_transaction"], BUYER_KEY, payment=payment, operation="dispute"
        )
        buyer.payments.dispute(payment_id, {"signed_transaction": raw})
    else:
        prepared = buyer.payments.close_dispute_prepare(payment_id, "item_received")
        raw = sign_transaction(
            prepared["unsigned_transaction"], BUYER_KEY, payment=payment, operation="close_dispute"
        )
        buyer.payments.close_dispute(payment_id, {"signed_transaction": raw})

    for dispute in buyer.payments.disputes(payment_id)["data"]:
        print(dispute.get("status"), dispute.get("reason_code"))
