"""Development ledger and optional provider-hosted monthly subscription flow."""

from .core import db, uid, now, signed, env, LOCAL, PLANS
from .accounts import require, auth
from fastapi import APIRouter, Request
import httpx, hmac, json

routes = APIRouter(prefix="/api/billing")
SANDBOX = LOCAL and env("BILLING", "development") == "development"


def razor(path, data):
    key = env("RAZORPAY_KEY")
    secret = env("RAZORPAY_SECRET")
    require(
        key and secret and env("RAZORPAY_WEBHOOK_SECRET"),
        "Razorpay is not configured",
        503,
    )
    r = httpx.post(
        "https://api.razorpay.com/v1/subscriptions" + path,
        auth=(key, secret),
        json=data,
        timeout=20,
    )
    require(r.is_success, "Provider request failed", 502)
    return r.json()


@routes.post("/plan/{plan}")
def plan(plan: str, u=auth):
    require(plan in PLANS, "Unknown plan")
    with db() as d:
        sub = d.val("SELECT remote FROM subscriptions WHERE uid=?", u["id"])
        if SANDBOX:
            d.run(
                "INSERT INTO payments VALUES(?,?,?,?,?,?,?)",
                uid(),
                u["id"],
                PLANS[plan][2] * 100,
                plan,
                "Development",
                None,
                now(),
            )
            d.run(
                "UPDATE subscriptions SET plan=?,updated=? WHERE uid=?",
                plan,
                now(),
                u["id"],
            )
        elif plan == "Free":
            require(sub, "No active subscription")
            razor("/" + sub + "/cancel", {"cancel_at_cycle_end": False})
            d.run(
                "UPDATE subscriptions SET plan='Free',remote=NULL,updated=? WHERE uid=?",
                now(),
                u["id"],
            )
        else:
            require(not sub, "Cancel the current subscription first")
            pid = env("RAZORPAY_" + plan.upper())
            require(pid, "Provider plan not configured", 503)
            result = razor(
                "",
                dict(
                    plan_id=pid,
                    total_count=120,
                    customer_notify=1,
                    notes={"account": u["id"]},
                ),
            )
            d.run(
                "UPDATE subscriptions SET remote=?,updated=? WHERE uid=?",
                result["id"],
                now(),
                u["id"],
            )
            return {"url": result["short_url"]}
        d.audit(u["id"], "Plan changed to " + plan)
    return {}


@routes.post("/webhook")
async def webhook(req: Request):
    raw = await req.body()
    secret = env("RAZORPAY_WEBHOOK_SECRET")
    require(
        secret
        and not SANDBOX
        and hmac.compare_digest(
            signed(raw.decode(), secret), req.headers.get("x-razorpay-signature", "")
        ),
        "Invalid signature",
        403,
    )
    event = json.loads(raw)
    payload = event["payload"]
    sub = payload.get("subscription", {}).get("entity", {})
    with db() as d:
        u = d.val("SELECT uid FROM subscriptions WHERE remote=?", sub.get("id"))
        if not u:
            return {}
        if event["event"] == "subscription.charged":
            p = payload["payment"]["entity"]
            plan = next(
                (
                    k
                    for k in ["Premium", "Pro"]
                    if env("RAZORPAY_" + k.upper())
                    and env("RAZORPAY_" + k.upper()) == sub.get("plan_id")
                ),
                None,
            )
            require(
                plan
                and p["currency"] == "INR"
                and p["amount"] == PLANS[plan][2] * 100
                and p["status"] == "captured",
                "Unexpected payment",
            )
            if d.run(
                "INSERT INTO payments VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING",
                p["id"],
                u,
                p["amount"],
                plan,
                "Razorpay",
                p.get("invoice_id"),
                now(),
            ).rowcount:
                d.run(
                    "UPDATE subscriptions SET plan=?,updated=? WHERE uid=?",
                    plan,
                    now(),
                    u,
                )
                d.notify(u, "Subscription payment received")
        if event["event"] in [
            "subscription.cancelled",
            "subscription.expired",
            "subscription.completed",
            "subscription.halted",
        ]:
            d.run("UPDATE subscriptions SET plan='Free',remote=NULL WHERE uid=?", u)
    return {}
