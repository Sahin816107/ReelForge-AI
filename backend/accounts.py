from .core import db, uid, pack, env, now, signed, LOCAL, BASE, DATA, PLANS, folder
import json, hashlib, secrets, hmac, re, smtplib, ssl, shutil, urllib.parse, httpx
from email.message import EmailMessage
from fastapi import Request, Response, HTTPException, Depends, APIRouter
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

routes = APIRouter(prefix="/api")


def require(b, msg="Unavailable", status=400):
    if not b:
        raise HTTPException(status, msg)


def authenticated(req: Request):
    with db() as d:
        user = d.get(
            """SELECT u.id,u.name,u.email,u.role,u.verified,u.prefs,u.suspended,s.plan FROM users u
            JOIN sessions t ON t.uid=u.id JOIN subscriptions s ON s.uid=u.id
            WHERE t.id=? AND t.kind='login' AND expires>?""",
            signed(req.cookies.get("rf", "")),
            now(),
        )
    require(user, "Sign in to continue", 401)
    require(not user.pop("suspended"), "Account suspended", 403)
    user["prefs"] = json.loads(user["prefs"])
    return user


auth = Depends(authenticated)


def password(p, salt=None):
    require(9 <= len(p) <= 256, "Use 9 to 256 characters")
    salt = salt or secrets.token_hex(16)
    return (
        salt
        + ":"
        + hashlib.scrypt(
            p.encode(), salt=salt.encode(), n=2**15, r=8, p=2, maxmem=64 * 1024**2
        ).hex()
    )


def session(d, u, kind="login", ttl=2592000):
    raw = secrets.token_urlsafe(36)
    d.run("INSERT INTO sessions VALUES(?,?,?,?)", signed(raw), u, kind, now() + ttl)
    return raw


def login(d, u, res):
    res.set_cookie(
        "rf",
        session(d, u),
        max_age=2592000,
        httponly=True,
        secure=BASE.startswith("https"),
        samesite="lax",
    )
    d.audit(u, "Signed in")
    return dict(id=u)


def useradd(d, email, name, pw=None, verified=0, plan="Free"):
    u = uid()
    admin = bool(verified and email and email == env("ADMIN_EMAIL"))
    d.run(
        "INSERT INTO users(id,email,name,password,role,verified,created) VALUES(?,?,?,?,?,?,?)",
        u,
        email,
        name,
        pw,
        "admin" if admin else "user",
        verified,
        now(),
    )
    d.run("INSERT INTO subscriptions(uid,plan,updated) VALUES(?,?,?)", u, plan, now())
    d.audit(u, "Account created")
    return u


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    name: str = Field("Creator", max_length=60)
    password: str = Field("", max_length=256)


def mail(d, user, email, kind):
    url = BASE + "/#/" + kind + "/" + session(d, user, kind, 1800)
    if LOCAL and not env("SMTP_HOST"):
        print("Local mail ·", email, url, flush=True)
        return
    require(env("SMTP_HOST"), "Email server unavailable", 503)
    m = EmailMessage()
    m["From"] = env("MAIL_FROM")
    m["To"] = email
    m["Subject"] = "ReelForge · " + kind.title()
    m.set_content(
        "Open this link within 30 minutes. Ignore this email if you did not request it.\n"
        + url
    )
    with smtplib.SMTP(env("SMTP_HOST"), int(env("SMTP_PORT", "587")), timeout=12) as s:
        s.starttls(context=ssl.create_default_context())
        if env("SMTP_USER"):
            s.login(env("SMTP_USER"), env("SMTP_PASSWORD"))
        s.send_message(m)


@routes.post("/local")
def local(res: Response):
    require(LOCAL, "Local workspace unavailable", 403)
    with db() as d:
        return login(d, useradd(d, None, "Local creator", verified=1, plan="Pro"), res)


@routes.post("/auth/{action}")
def account(action: str, x: Credentials, res: Response):
    email = x.email.strip().lower()
    require(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email), "Enter a valid email")
    with db() as d:
        u = d.get("SELECT * FROM users WHERE email=?", email)
        if action == "register":
            require(not u, "This address is already registered", 409)
            k = useradd(d, email, x.name.strip() or "Creator", password(x.password))
            mail(d, k, email, "verify")
            if LOCAL:
                return login(d, k, res)
            return dict(message="Check your email to verify your account.")
        if action == "forgot":
            if u:
                mail(d, u["id"], email, "reset")
            return dict(
                message="If registered, a reset link has been sent."
                + (" Check the local server terminal." if LOCAL else "")
            )
        if action == "resend":
            if u and not u["verified"]:
                mail(d, u["id"], email, "verify")
            return dict(message="Verification requested.")
        require(
            action == "login"
            and u
            and u["password"]
            and hmac.compare_digest(
                u["password"], password(x.password, u["password"].split(":")[0])
            ),
            "Invalid sign-in details",
            401,
        )
        require(LOCAL or u["verified"], "Verify your email before signing in", 403)
        require(not u["suspended"], "Account suspended", 403)
        return login(d, u["id"], res)


@routes.post("/confirm/{kind}")
def confirm(kind: str, x: dict, res: Response):
    require(kind in ["reset", "verify"])
    with db() as d:
        u = d.get(
            "SELECT u.id,u.email FROM sessions s JOIN users u ON s.uid=u.id WHERE s.id=? AND s.kind=? AND s.expires>?",
            signed(x["token"]),
            kind,
            now(),
        )
        require(u, "This link is invalid or expired")
        d.run("DELETE FROM sessions WHERE uid=? AND kind=?", u["id"], kind)
        if kind == "reset":
            d.run(
                "UPDATE users SET password=? WHERE id=?",
                password(x.get("password", "")),
                u["id"],
            )
            d.run("DELETE FROM sessions WHERE uid=?", u["id"])
        d.run(
            "UPDATE users SET verified=1,role=? WHERE id=?",
            "admin" if env("ADMIN_EMAIL") == u["email"] else "user",
            u["id"],
        )
        return login(d, u["id"], res)


@routes.get("/google")
def google():
    require(env("GOOGLE_ID") and env("GOOGLE_SECRET"), "Configure Google sign-in first")
    state = secrets.token_urlsafe(32)
    query = urllib.parse.urlencode(
        dict(
            client_id=env("GOOGLE_ID"),
            redirect_uri=BASE + "/api/google/callback",
            response_type="code",
            scope="openid email profile",
            state=state,
        )
    )
    response = RedirectResponse("https://accounts.google.com/o/oauth2/v2/auth?" + query)
    response.set_cookie(
        "oauth",
        signed(state),
        httponly=True,
        secure=not LOCAL,
        samesite="lax",
        max_age=600,
    )
    return response


@routes.get("/google/callback")
def callback(req: Request, state: str, code: str):
    require(
        hmac.compare_digest(req.cookies.get("oauth", ""), signed(state)),
        "Invalid sign-in state",
    )
    result = httpx.post(
        "https://oauth2.googleapis.com/token",
        data=dict(
            code=code,
            client_id=env("GOOGLE_ID"),
            client_secret=env("GOOGLE_SECRET"),
            redirect_uri=BASE + "/api/google/callback",
            grant_type="authorization_code",
        ),
    ).json()
    require(result.get("access_token"), "Sign-in failed")
    profile = httpx.get(
        "https://openidconnect.googleapis.com/v1/userinfo",
        headers={"Authorization": "Bearer " + result["access_token"]},
    ).json()
    require(profile.get("email_verified"), "Verify your Google email")
    email = profile["email"].lower()
    res = RedirectResponse(BASE + "/#/home")
    res.delete_cookie("oauth")
    with db() as d:
        u = d.get("SELECT * FROM users WHERE email=?", email)
        require(not u or (u["verified"] and not u["suspended"]), "Account unavailable")
        login(
            d,
            u["id"]
            if u
            else useradd(d, email, profile.get("name", "Creator"), verified=1),
            res,
        )
    return res


@routes.post("/logout")
def logout(req: Request, res: Response):
    with db() as d:
        d.run("DELETE FROM sessions WHERE id=?", signed(req.cookies.get("rf", "")))
    res.delete_cookie("rf")
    return {}


@routes.patch("/me")
def preferences(x: dict, u=auth):
    name = str(x.get("name", u["name"])).strip()[:60]
    require(name and len(pack(x)) < 5000, "Check the profile fields")
    with db() as d:
        d.run(
            "UPDATE users SET name=?,prefs=? WHERE id=?",
            name,
            pack(x.get("prefs", u["prefs"])),
            u["id"],
        )
    return {}


@routes.delete("/me")
def remove_me(res: Response, u=auth):
    with db() as d:
        require(
            not d.val("SELECT remote FROM subscriptions WHERE uid=?", u["id"]),
            "Cancel your subscription before deleting your account",
        )
        ids = d.all("SELECT id FROM projects WHERE uid=?", u["id"])
        d.run("DELETE FROM users WHERE id=?", u["id"])
    for p in ids:
        shutil.rmtree(folder(p["id"]), ignore_errors=True)
    shutil.rmtree(DATA / "assets" / u["id"], ignore_errors=True)
    res.delete_cookie("rf")
    return {}


@routes.post("/support")
def support(x: dict, u=auth):
    msg = str(x.get("message", "")).strip()[:2500]
    require(msg, "Enter a question")
    with db() as d:
        d.run("INSERT INTO tickets VALUES(?,?,?,?,?)", uid(), u["id"], msg, None, now())
    return {}


@routes.post("/notices")
def read(u=auth):
    with db() as d:
        d.run("UPDATE notices SET seen=1 WHERE uid=?", u["id"])
    return {}


@routes.get("/admin")
def dashboard(u=auth, offset: int = 0):
    require(u["role"] == "admin", "Administrator only", 403)
    with db() as d:
        return dict(
            users=d.all(
                "SELECT u.id,u.email,u.name,u.suspended,s.plan,COALESCE((SELECT sum(seconds) FROM usage_log WHERE uid=u.id),0) AS seconds FROM users u JOIN subscriptions s ON s.uid=u.id ORDER BY u.created DESC LIMIT 100 OFFSET ?",
                max(0, offset),
            ),
            jobs=d.all(
                "SELECT id,state,stage,error,progress,uid FROM jobs ORDER BY created DESC LIMIT 100"
            ),
            payments=d.all("SELECT * FROM payments ORDER BY created DESC LIMIT 100"),
            revenue=d.val("SELECT sum(amount) FROM payments WHERE provider='Razorpay'")
            or 0,
            tickets=d.all("SELECT * FROM tickets ORDER BY created DESC LIMIT 100"),
            audit=d.all("SELECT * FROM audit ORDER BY created DESC LIMIT 100"),
            disk=shutil.disk_usage(DATA)._asdict(),
            paused=d.val("SELECT value FROM settings WHERE id='paused'") == "yes",
            ffmpeg=bool(shutil.which("ffmpeg")),
        )


@routes.post("/admin/{action}")
def manage(action: str, x: dict, u=auth):
    require(u["role"] == "admin", "Administrator only", 403)
    i = x.get("id", "")
    with db() as d:
        if action == "suspend":
            require(i != u["id"], "Cannot suspend your own account")
            d.run("UPDATE users SET suspended=1-suspended WHERE id=?", i)
            d.run("DELETE FROM sessions WHERE uid=?", i)
            d.run(
                "UPDATE jobs SET state='cancelled',stage='Cancelled by administrator' WHERE uid=? AND state IN ('queued','running')",
                i,
            )
        elif action == "stop":
            d.run(
                "UPDATE jobs SET state='cancelled',stage='Cancelled by administrator',updated=? WHERE id=? AND state IN ('queued','running')",
                now(),
                i,
            )
        elif action == "cleanup":
            # Only discard old incomplete uploads. Finished user projects stay private.
            for row in d.all(
                "SELECT id FROM projects p WHERE updated<? AND NOT EXISTS(SELECT 1 FROM jobs WHERE pid=p.id)",
                now() - 172800,
            ):
                path = folder(row["id"])
                if path.is_dir() and any(
                    f.stat().st_mtime >= now() - 172800 for f in path.iterdir()
                ):
                    continue
                d.run("DELETE FROM projects WHERE id=?", row["id"])
                shutil.rmtree(path, ignore_errors=True)
        elif action == "plan":
            require(
                x["plan"] in PLANS
                and not d.val("SELECT remote FROM subscriptions WHERE uid=?", i)
            )
            d.run("UPDATE subscriptions SET plan=? WHERE uid=?", x["plan"], i)
        elif action == "reply":
            d.run("UPDATE tickets SET reply=? WHERE id=?", str(x["reply"])[:2500], i)
            d.notify(
                d.val("SELECT uid FROM tickets WHERE id=?", i),
                "A support reply is available in Help.",
            )
        elif action == "pause":
            d.run(
                "INSERT INTO settings VALUES('paused',?) ON CONFLICT(id) DO UPDATE SET value=excluded.value",
                "yes" if x["paused"] else "no",
            )
        else:
            raise HTTPException(404)
        d.audit(u["id"], action + " " + i)
    return {}
