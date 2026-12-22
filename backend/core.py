import os, json, time, uuid, sqlite3, sys, datetime, hashlib, secrets, hmac
from contextlib import contextmanager
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
for folder in ["video-engine", "ai-engine"]:
    sys.path.insert(0, str(ROOT / folder))
env = os.getenv
DATA = Path(env("STORAGE", str(ROOT / "storage"))).resolve()
DATA.mkdir(exist_ok=True, parents=True)
PG = env("DATABASE_URL", "")
LOCAL = env("APP_MODE", "local") == "local"
BASE = env("PUBLIC_URL", "http://127.0.0.1:8000").rstrip("/")
SECRET = env("SECRET_KEY", "")
if not LOCAL and (len(SECRET) < 32 or not BASE.startswith("https://")):
    raise RuntimeError("Server mode requires a secret and HTTPS PUBLIC_URL")
if not SECRET:
    key = DATA / ".key"
    try:
        with key.open("x") as f:
            f.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    SECRET = key.read_text()
MAX = int(env("MAX_BYTES", 10 * 1024**3))
PLANS = {
    "Free": [int(env("FREE_MINUTES", 30)), 720, 0],
    "Premium": [int(env("PREMIUM_MINUTES", 300)), 1080, 499],
    "Pro": [int(env("PRO_MINUTES", 1800)), 2160, 999],
}
SAMPLES = [
    "The art of conversation",
    "Alpine escape",
    "The morning run",
    "Behind the decks",
]
EXT = {"mp4", "m4v", "webm", "mov", "mkv", "avi"}


def uid():
    return uuid.uuid4().hex


def now():
    return int(time.time())


def pack(o):
    return json.dumps(o, ensure_ascii=False, allow_nan=False)


def signed(msg, key=SECRET):
    return hmac.new(key.encode(), msg.encode(), hashlib.sha256).hexdigest()


def month():
    return int(
        datetime.datetime.now(datetime.timezone.utc)
        .replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        .timestamp()
    )


class DB:
    def __init__(self):
        if PG:
            import psycopg
            from psycopg.rows import dict_row

            self.con = psycopg.connect(PG, row_factory=dict_row)
        else:
            self.con = sqlite3.connect(DATA / "studio.db", timeout=20)
            self.con.row_factory = sqlite3.Row
            self.con.execute("PRAGMA foreign_keys=ON")

    def run(self, q, *args):
        return self.con.execute(q.replace("?", "%s") if PG else q, args)

    def all(self, q, *args):
        return [dict(r) for r in self.run(q, *args)]

    def get(self, q, *args):
        r = self.run(q, *args).fetchone()
        return dict(r) if r else None

    def val(self, q, *args):
        return next(iter((self.get(q, *args) or {}).values()), None)

    def lock(self):
        if not PG:
            self.con.execute("BEGIN IMMEDIATE")

    def audit(self, user, event):
        self.run("INSERT INTO audit VALUES(?,?,?,?)", uid(), user, event, now())

    def notify(self, user, msg):
        self.run(
            "INSERT INTO notices(id,uid,message,created) VALUES(?,?,?,?)",
            uid(),
            user,
            msg,
            now(),
        )

    def enqueue(self, u, pid, kind, config, cid=None):
        j = uid()
        self.run(
            "INSERT INTO jobs(id,uid,pid,cid,kind,config,state,stage,progress,created,updated,priority) VALUES(?,?,?,?,?,?,'queued','Waiting for worker',0,?,?,?)",
            j,
            u["id"],
            pid,
            cid,
            kind,
            pack(config),
            now(),
            now(),
            int(u["plan"] == "Pro"),
        )
        return j


@contextmanager
def db():
    d = DB()
    try:
        yield d
        d.con.commit()
    except BaseException:
        d.con.rollback()
        raise
    finally:
        d.con.close()


def migrate():
    with db() as d:
        if PG:
            d.run("SELECT pg_advisory_xact_lock(507401)")
        else:
            d.run("PRAGMA journal_mode=WAL")
        for f in sorted((ROOT / "database").glob("*.sql")):
            for q in f.read_text().split(";"):
                if q.strip():
                    d.run(q)


def usage(d, user):
    return d.val(
        "SELECT COALESCE(SUM(seconds),0) FROM usage_log WHERE uid=? AND created>=?",
        user,
        month(),
    )


def folder(pid):
    return DATA / "projects" / pid


def asset(user, name):
    return DATA / "assets" / user / name


def get_asset(user, i, types):
    if not i:
        return None
    with db() as d:
        r = d.get("SELECT * FROM assets WHERE uid=? AND id=?", user, i)
    if not r or r["kind"] not in types:
        raise ValueError("Asset unavailable. Choose another file.")
    return asset(user, r["filename"])


if __name__ == "__main__":
    migrate()
