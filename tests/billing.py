"""Offline contract tests. No provider, credentials, checkout or money movement."""

import asyncio, json, tempfile, os, secrets, hmac
from fastapi import HTTPException, Request


def run():
    with tempfile.TemporaryDirectory() as root:
        key = secrets.token_hex(32)
        os.environ.update(
            STORAGE=root,
            APP_MODE="local",
            DATABASE_URL="",
            BILLING="provider",
            RAZORPAY_WEBHOOK_SECRET=key,
            RAZORPAY_PREMIUM="plan_fixture",
        )
        from backend.core import db, migrate, now
        from backend.billing import webhook

        migrate()
        with db() as d:
            d.run("INSERT INTO users(id,name) VALUES(?,?)", "buyer", "Tester")
            d.run(
                "INSERT INTO subscriptions(uid,plan,remote,updated) VALUES(?,?,?,?)",
                "buyer",
                "Free",
                "sub_fixture",
                now(),
            )
        payload = {
            "event": "subscription.charged",
            "payload": {
                "subscription": {
                    "entity": {"id": "sub_fixture", "plan_id": "plan_fixture"}
                },
                "payment": {
                    "entity": {
                        "id": "payment_1",
                        "amount": 49900,
                        "currency": "INR",
                        "status": "captured",
                        "invoice_id": "invoice_1",
                    }
                },
            },
        }

        def deliver(bad=False):
            raw = json.dumps(payload).encode()
            signature = hmac.new(key.encode(), raw, "sha256").hexdigest().encode()

            async def receive():
                return {"type": "http.request", "body": raw, "more_body": False}

            return asyncio.run(
                webhook(
                    Request(
                        {
                            "type": "http",
                            "headers": [
                                (
                                    b"x-razorpay-signature",
                                    b"invalid" if bad else signature,
                                )
                            ],
                        },
                        receive,
                    )
                )
            )

        try:
            deliver(True)
            raise AssertionError("Invalid signature accepted")
        except HTTPException as exc:
            assert exc.status_code == 403
        deliver()
        deliver()
        with db() as d:
            assert d.val("SELECT COUNT(*) FROM payments") == 1
            assert d.val("SELECT plan FROM subscriptions") == "Premium"
        payload["event"] = "subscription.cancelled"
        deliver()
        payload["event"] = "subscription.charged"
        deliver()
        with db() as d:
            assert d.val("SELECT plan FROM subscriptions") == "Free"
        print(
            "PASS offline HMAC, replay protection, plan activation, cancellation and late event"
        )


if __name__ == "__main__":
    run()
