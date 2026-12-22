from .core import (
    db,
    uid,
    now,
    env,
    ROOT,
    DATA,
    BASE,
    LOCAL,
    MAX,
    PG,
    PLANS,
    EXT,
    SAMPLES,
    folder,
    asset,
    pack,
    signed,
    migrate,
    usage,
    month,
)
from .models import Options, Upload, Edit, Kit, Batch, Render
from .accounts import routes as accounts, authenticated, auth, require
from .billing import routes as billing, SANDBOX
from fastapi import FastAPI, Request, Response, HTTPException, UploadFile, Query, Body
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse
from starlette.background import BackgroundTask
from contextlib import asynccontextmanager
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse
import json, asyncio, shutil, tempfile, zipfile, hmac, os, httpx
import render as ff
from .schema import attach_docs
from functools import lru_cache


@asynccontextmanager
async def lifespan(app):
    migrate()
    yield


app = FastAPI(title="ReelForge Studio", version="1.0.0", lifespan=lifespan)
app.include_router(accounts)
app.include_router(billing)
counter = defaultdict(int)
if env("REDIS_URL"):
    from redis.asyncio import Redis

    cache = Redis.from_url(env("REDIS_URL"))
else:
    cache = None


@app.middleware("http")
async def guard(req: Request, call_next):
    path = req.url.path
    if path.startswith("/api/"):
        max_size = 520 * 1024**2 if path.startswith("/api/assets/") else 32 * 1024**2
        if (
            req.headers.get("content-length", "").isdigit()
            and int(req.headers["content-length"]) > max_size
        ):
            return JSONResponse({"detail": "Request too large"}, 413)
    if path.startswith("/api/") and path != "/api/billing/webhook":
        if req.method not in ("GET", "HEAD"):
            origin = req.headers.get("origin")
            if req.headers.get("x-reelforge") != "1" or (
                origin
                and origin != BASE
                and not (
                    LOCAL and urlparse(origin).hostname in ("localhost", "127.0.0.1")
                )
            ):
                return JSONResponse({"detail": "Origin rejected"}, 403)
        if not path.startswith("/api/file/"):
            strict = path.startswith(("/api/auth", "/api/local", "/api/confirm"))
            key = f"rf:{req.client.host}:{int(strict)}:{now() // 60}"
            if cache:
                count = await cache.incr(key)
                await cache.expire(key, 70)
            else:
                if len(counter) > 4000:
                    counter.clear()
                counter[key] += 1
                count = counter[key]
            if count > (18 if strict else 2400):
                return JSONResponse(
                    {"detail": "Too many requests. Retry in a minute."}, 429
                )
    res = await call_next(req)
    res.headers["X-Content-Type-Options"] = "nosniff"
    res.headers["Referrer-Policy"] = "no-referrer"
    res.headers["X-Frame-Options"] = "DENY"
    if path.startswith("/api/"):
        res.headers["Cache-Control"] = "private, no-store"
    if path == "/":
        res.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'"
        )
    return res


def project(d, u, pid):
    p = d.get(
        "SELECT p.*,v.filename,v.size,v.metadata FROM projects p JOIN videos v ON v.pid=p.id WHERE p.id=? AND uid=?",
        pid,
        u["id"],
    )
    require(p, "Project unavailable", 404)
    return p


def clip(d, u, cid):
    c = d.get(
        "SELECT c.*,t.edit,t.revision,s.cues FROM clips c JOIN projects p ON p.id=c.pid JOIN timelines t ON c.id=t.cid JOIN subtitles s ON c.id=s.cid WHERE c.id=? AND p.uid=?",
        cid,
        u["id"],
    )
    require(c, "Reel unavailable", 404)
    c["info"] = json.loads(c["info"])
    c["edit"] = dict(
        json.loads(c["edit"]), cues=json.loads(c.pop("cues")), revision=c["revision"]
    )
    return c


def media(u, pid, f):
    expiry = now() + 43200
    sig = signed(f"{u['id']}:{pid}:{f}:{expiry}")
    return f"/api/file/{pid}/{f}?expiry={expiry}&sig={sig}"


@app.get("/api/file/{pid}/{f}")
def file(pid: str, f: str, expiry: int, sig: str, download: bool = False, u=auth):
    require(
        expiry >= now()
        and hmac.compare_digest(sig, signed(f"{u['id']}:{pid}:{f}:{expiry}")),
        "Refresh the page to renew access",
        403,
    )
    with db() as d:
        if pid == "assets":
            require(
                d.val("SELECT id FROM assets WHERE filename=? AND uid=?", f, u["id"]),
                "Missing asset",
                404,
            )
            p = asset(u["id"], f)
        else:
            project(d, u, pid)
            p = folder(pid) / f
    require(p.is_file(), "File unavailable", 404)
    return FileResponse(p, filename=("ReelForge-" + f) if download else None)


@lru_cache(1)
def sample_durations():
    return [
        round(ff.probe(ROOT / f"backend/samples/{n}.mp4")["duration"])
        for n in range(len(SAMPLES))
    ]


@app.get("/api/config")
def client_config(req: Request):
    try:
        authenticated(req)
    except HTTPException as exc:
        if exc.status_code != 401:
            raise
        return dict(config(), signedIn=False)
    return dict(config(), signedIn=True)


def config():
    return dict(
        local=LOCAL,
        writer=bool(env("WRITER_URL") and env("WRITER_MODEL")),
        development=SANDBOX,
        plans=PLANS,
        samples=SAMPLES,
        durations=sample_durations(),
        maximum=MAX,
        google=bool(env("GOOGLE_ID") and env("GOOGLE_SECRET")),
        translate=bool(env("TRANSLATE_URL")),
        hosts=env(
            "IMPORT_HOSTS", "storage.googleapis.com,public.blob.vercel-storage.com"
        ),
        retention=int(env("RETENTION_DAYS", "0")),
        billing=bool(
            env("RAZORPAY_KEY")
            and env("RAZORPAY_WEBHOOK_SECRET")
            and env("RAZORPAY_SECRET")
        ),
    )


def jobs(d, u):
    data = d.all(
        "SELECT j.id,j.pid,j.cid,j.kind,j.state,j.stage,j.progress,j.error,j.updated,j.created,e.filename,e.metadata,e.size,p.name FROM jobs j LEFT JOIN exports e ON e.id=j.id JOIN projects p ON j.pid=p.id WHERE j.uid=? ORDER BY CASE WHEN state IN ('running','queued') THEN 0 ELSE 1 END,j.created DESC,j.updated DESC LIMIT 200",
        u["id"],
    )
    for r in data:
        if r["filename"]:
            r.update(
                url=media(u, r["pid"], r["filename"]),
                metadata=json.loads(r["metadata"]),
            )
    return data


@app.get("/api/events")
async def stream(req: Request, u=auth):
    async def send():
        last = ""
        for n in range(900):
            if await req.is_disconnected():
                break
            with db() as d:
                if n % 15 == 0:
                    try:
                        authenticated(req)
                    except HTTPException:
                        return
                data = d.all(
                    "SELECT id,kind,pid,cid,stage,progress,state,error,created,updated FROM jobs WHERE uid=? ORDER BY updated DESC LIMIT 100",
                    u["id"],
                )
            frame = pack(data)
            if frame != last:
                yield "data: " + frame + "\n\n"
                last = frame
            elif n % 15 == 0:
                yield ": heartbeat\n\n"
            await asyncio.sleep(1)

    return StreamingResponse(
        send(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


@app.get("/api/state")
def state(u=auth, offset: int = Query(0, ge=0), limit: int = Query(60, ge=1, le=150)):
    user = u["id"]
    with db() as d:
        ps = d.all(
            "SELECT p.id,p.name,p.updated,p.created,v.size,v.metadata,(SELECT count(*) FROM clips c WHERE c.pid=p.id) AS count FROM projects p JOIN videos v ON v.pid=p.id WHERE p.uid=? ORDER BY updated DESC LIMIT ? OFFSET ?",
            user,
            limit,
            offset,
        )
        for p in ps:
            p["metadata"] = json.loads(p["metadata"])
            p["poster"] = (
                media(u, p["id"], "cover.jpg")
                if (folder(p["id"]) / "cover.jpg").exists()
                else ""
            )
        assets = d.all("SELECT * FROM assets WHERE uid=? ORDER BY created DESC", user)
        for a in assets:
            a["url"] = media(u, "assets", a["filename"])
        stats = d.get(
            "SELECT COUNT(*) AS videos,COALESCE(sum(size),0) AS bytes FROM videos JOIN projects ON projects.id=videos.pid WHERE uid=?",
            user,
        )
        stats["reels"] = d.val(
            "SELECT COUNT(*) FROM clips JOIN projects ON projects.id=clips.pid WHERE uid=?",
            user,
        )
        ex = d.get(
            "SELECT count(*) AS count,COALESCE(sum(size),0) AS total FROM exports e JOIN jobs j ON e.id=j.id WHERE uid=?",
            user,
        )
        stats["bytes"] = (
            int(stats["bytes"]) + int(ex["total"]) + sum(a["size"] for a in assets)
        )
        stats.update(
            exports=ex["count"],
            usage=usage(d, user),
            days=d.all(
                "SELECT created,seconds FROM usage_log WHERE uid=? AND created>=?",
                user,
                month(),
            ),
        )
        u["remote"] = bool(d.val("SELECT remote FROM subscriptions WHERE uid=?", user))
        return dict(
            user=u,
            projects=ps,
            jobs=jobs(d, u),
            stats=stats,
            assets=assets,
            kits=[
                dict(id=r["id"], **json.loads(r["data"]))
                for r in d.all("SELECT * FROM kits WHERE uid=?", user)
            ],
            notices=d.all(
                "SELECT * FROM notices WHERE uid=? ORDER BY created DESC LIMIT 25", user
            ),
            tickets=d.all(
                "SELECT * FROM tickets WHERE uid=? ORDER BY created DESC", user
            ),
            payments=d.all(
                "SELECT * FROM payments WHERE uid=? ORDER BY created DESC", user
            ),
        )


def new(d, u, name, filename, opt, size=0, fingerprint=""):
    require(
        opt.duration == 0 or opt.duration >= 1, "Minimum clip duration is one second"
    )
    pid = uid()
    folder(pid).mkdir(parents=True)
    d.run(
        "INSERT INTO projects VALUES(?,?,?,?,?,?)",
        pid,
        u["id"],
        name[:160],
        pack(opt.model_dump()),
        now(),
        now(),
    )
    d.run(
        "INSERT INTO videos(pid,filename,size,fingerprint) VALUES(?,?,?,?)",
        pid,
        filename,
        size,
        fingerprint,
    )
    return pid


@app.post("/api/samples/{n}")
def example(n: int, x: Options, u=auth):
    require(0 <= n < 4)
    src = ROOT / f"backend/samples/{n}.mp4"
    with db() as d:
        pid = new(d, u, SAMPLES[n], "source.mp4", x, src.stat().st_size)
        shutil.copy(src, folder(pid) / "source.mp4")
        return dict(pid=pid, job=d.enqueue(u, pid, "analysis", {}))


@app.post("/api/import")
def link(x: Options, url: str = Body(...), u=auth):
    require(len(url) < 4500)
    host = urlparse(url)
    require(
        host.scheme == "https" and host.hostname in config()["hosts"].split(","),
        "Use a permitted HTTPS storage link",
    )
    ext = Path(host.path).suffix.lower()[1:]
    require(ext in EXT, "Use a direct video file link")
    with db() as d:
        pid = new(d, u, Path(host.path).stem, "source." + ext, x)
        return dict(pid=pid, job=d.enqueue(u, pid, "analysis", dict(url=url)))


@app.post("/api/uploads")
def upload(x: Upload, u=auth):
    ext = Path(x.filename).suffix.lower()[1:]
    require(ext in EXT, "Unsupported video format")
    require(x.size <= MAX, "File too large", 413)
    with db() as d:
        p = (
            d.get(
                "SELECT p.id,v.filename FROM projects p JOIN videos v ON p.id=v.pid WHERE uid=? AND v.fingerprint=? AND v.size=? AND NOT EXISTS(SELECT 1 FROM jobs WHERE pid=p.id)",
                u["id"],
                x.fingerprint,
                x.size,
            )
            if x.fingerprint
            else None
        )
        if p:
            path = folder(p["id"]) / p["filename"]
            d.run(
                "UPDATE projects SET options=? WHERE id=?",
                pack(Options(**x.model_dump()).model_dump()),
                p["id"],
            )
            return dict(pid=p["id"], offset=path.stat().st_size if path.exists() else 0)
        pid = new(
            d,
            u,
            Path(x.filename).stem,
            "source." + ext,
            Options(**x.model_dump()),
            x.size,
            x.fingerprint,
        )
        return dict(pid=pid, offset=0)


@app.put("/api/uploads/{pid}")
async def chunk(pid: str, offset: int, request: Request, u=auth):
    limit = 8 * 1024**2
    require(
        request.headers.get("content-length", "").isdigit()
        and 0 < int(request.headers.get("content-length", 0)) <= limit,
        "Chunks must be 1 byte to 8 MiB",
        413,
    )
    buf = await request.body()
    with db() as d:
        d.lock()
        if PG:
            d.run(
                "SELECT id FROM projects WHERE id=? AND uid=? FOR UPDATE", pid, u["id"]
            )
        p = project(d, u, pid)
        path = folder(pid) / p["filename"]
        require(
            not d.val("SELECT id FROM jobs WHERE pid=?", pid), "Upload is closed", 409
        )
        require(
            offset == (path.stat().st_size if path.exists() else 0)
            and offset + len(buf) <= p["size"],
            "Incorrect upload offset",
            409,
        )
        with path.open("ab") as f:
            f.write(buf)
        return dict(offset=offset + len(buf))


@app.post("/api/uploads/{pid}/complete")
def complete(pid: str, u=auth):
    with db() as d:
        d.lock()
        if PG:
            d.run(
                "SELECT id FROM projects WHERE id=? AND uid=? FOR UPDATE", pid, u["id"]
            )
        p = project(d, u, pid)
        path = folder(pid) / p["filename"]
        require(
            path.exists() and path.stat().st_size == p["size"], "Upload not complete"
        )
        require(
            not d.val("SELECT id FROM jobs WHERE pid=?", pid), "Already submitted", 409
        )
        return dict(pid=pid, job=d.enqueue(u, pid, "analysis", {}))


@app.get("/api/projects/{pid}")
def get_project(pid: str, u=auth):
    with db() as d:
        p = project(d, u, pid)
        p["metadata"] = json.loads(p["metadata"])
        p["options"] = json.loads(p["options"])
        p["source"] = media(u, pid, p["filename"])
        p["proxy"] = (
            media(u, pid, "proxy.mp4") if (folder(pid) / "proxy.mp4").exists() else None
        )
        p["clips"] = []
        for c in d.all(
            "SELECT c.id,c.info,t.edit,t.revision FROM clips c JOIN timelines t ON t.cid=c.id WHERE c.pid=? ORDER BY c.created DESC",
            pid,
        ):
            e = json.loads(c.pop("edit"))
            c.update(
                info=json.loads(c["info"]),
                title=e["title"],
                ratio=e["ratio"],
                duration=sum(v["b"] - v["a"] for v in e["parts"]) / e["speed"],
                preview=media(u, pid, c["id"] + ".mp4"),
            )
            p["clips"].append(c)
        p["speech"] = d.get("SELECT lang,engine FROM transcripts WHERE pid=?", pid)
        return p


@app.patch("/api/projects/{pid}")
def rename(pid: str, x: dict, u=auth):
    name = str(x.get("name", "")).strip()[:160]
    require(name)
    with db() as d:
        project(d, u, pid)
        d.run("UPDATE projects SET name=?,updated=? WHERE id=?", name, now(), pid)
    return {}


@app.post("/api/projects/{pid}/generate")
def again(pid: str, x: Options, u=auth):
    with db() as d:
        project(d, u, pid)
        require(
            not d.val(
                "SELECT id FROM jobs WHERE pid=? AND state IN ('running','queued')", pid
            ),
            "Wait for this project to finish",
        )
        d.run("UPDATE projects SET options=? WHERE id=?", pack(x.model_dump()), pid)
        return dict(pid=pid, job=d.enqueue(u, pid, "analysis", {}))


@app.delete("/api/projects/{pid}")
def delete(pid: str, u=auth):
    with db() as d:
        project(d, u, pid)
        d.run("DELETE FROM projects WHERE id=?", pid)
    shutil.rmtree(folder(pid), ignore_errors=True)
    return {}


@app.get("/api/clips/{cid}")
def get_clip(cid: str, u=auth):
    with db() as d:
        c = clip(d, u, cid)
        p = project(d, u, c["pid"])
        c.update(
            name=p["name"],
            metadata=json.loads(p["metadata"]),
            stats=json.loads(
                d.val("SELECT analysis FROM transcripts WHERE pid=?", c["pid"])
            ),
            proxy=media(u, c["pid"], "proxy.mp4"),
            preview=media(u, c["pid"], cid + ".mp4"),
            source=media(u, c["pid"], p["filename"]),
        )
        c["transcript"] = [
            dict(
                a=r["start"],
                b=r["finish"],
                text=r["body"],
                words=json.loads(r["words"]),
                source="",
            )
            for r in d.all("SELECT * FROM segments WHERE pid=? ORDER BY seq", c["pid"])
        ]
        return c


@app.put("/api/clips/{cid}")
def save(cid: str, x: Edit, u=auth):
    data = x.model_dump()
    cues = data.pop("cues")
    with db() as d:
        c = clip(d, u, cid)
        require(
            d.run(
                "UPDATE timelines SET edit=?,revision=revision+1 WHERE cid=? AND revision=?",
                pack(data),
                cid,
                x.revision,
            ).rowcount,
            "A newer edit exists. Refresh to load it.",
            409,
        )
        d.run("UPDATE subtitles SET cues=? WHERE cid=?", pack(cues), cid)
        d.run("UPDATE projects SET updated=? WHERE id=?", now(), c["pid"])
    return dict(revision=x.revision + 1)


@app.post("/api/clips/{cid}/preview")
def preview(cid: str, u=auth):
    with db() as d:
        c = clip(d, u, cid)
        return dict(
            job=d.enqueue(
                u,
                c["pid"],
                "preview",
                dict(
                    edit=c["edit"],
                    render=Render(resolution=480, quality="Draft", fps=24).model_dump(),
                ),
                cid,
            )
        )


@app.get("/api/clips/{cid}/captions/{fmt}")
def captions(cid: str, fmt: str, u=auth):
    require(fmt in ("srt", "vtt"))
    with db() as d:
        e = Edit(**clip(d, u, cid)["edit"])
    return Response(
        ff.subtitles(e, fmt),
        media_type="text/plain",
        headers={"Content-Disposition": f'attachment; filename="captions.{fmt}"'},
    )


@app.post("/api/clips/{cid}/translate")
def translate(cid: str, x: dict, u=auth):
    require(env("TRANSLATE_URL"), "Configure LibreTranslate first")
    with db() as d:
        c = clip(d, u, cid)
    cues = c["edit"]["cues"]
    for i in range(0, len(cues), 20):
        group = cues[i : i + 20]
        result = httpx.post(
            env("TRANSLATE_URL"),
            timeout=90,
            json=dict(
                q=[r["text"] for r in group],
                source="auto",
                target=x["target"],
                api_key=env("TRANSLATE_KEY", ""),
            ),
        ).json()
        for r, txt in zip(group, result["translatedText"], strict=True):
            r.update(text=txt, words=[])
    return cues


@app.post("/api/clips/{cid}/copy")
def social(cid: str, platform: str, variant: int = 0, u=auth):
    from analysis_engine import content

    require(platform in ["Instagram", "YouTube", "Facebook"])
    with db() as d:
        c = clip(d, u, cid)
    e = c["edit"]
    return content(e["title"], e["cues"], e["category"], variant, platform)


@app.delete("/api/clips/{cid}")
def remove_clip(cid: str, u=auth):
    with db() as d:
        c = clip(d, u, cid)
        root = folder(c["pid"])
        files = d.all(
            "SELECT filename FROM exports JOIN jobs ON jobs.id=exports.id WHERE cid=?",
            cid,
        )
        d.run("DELETE FROM clips WHERE id=?", cid)
    for f in files:
        (root / f["filename"]).unlink(missing_ok=True)
    (root / (cid + ".mp4")).unlink(missing_ok=True)
    return {}


@app.post("/api/render")
def render(x: Batch, u=auth):
    require(x.resolution <= PLANS[u["plan"]][1], "Resolution exceeds plan", 403)
    require(len(x.ids) == 1 or u["plan"] == "Pro", "Batch export requires Pro", 403)
    result = []
    with db() as d:
        for cid in x.ids:
            c = clip(d, u, cid)
            result.append(
                d.enqueue(
                    u,
                    c["pid"],
                    "render",
                    dict(edit=c["edit"], render=Render(**x.model_dump()).model_dump()),
                    cid,
                )
            )
    return result


@app.post("/api/jobs/{j}/{action}")
def change_job(j: str, action: str, u=auth):
    with db() as d:
        r = d.get("SELECT * FROM jobs WHERE id=? AND uid=?", j, u["id"])
        require(r, "Unavailable", 404)
        if action == "cancel":
            require(r["state"] in ("queued", "running"))
            d.run(
                "UPDATE jobs SET state='cancelled',stage='Cancelled',updated=? WHERE id=?",
                now(),
                j,
            )
        elif action == "retry":
            require(r["state"] in ("failed", "cancelled"))
            d.run(
                "UPDATE jobs SET state='queued',progress=0,stage='Retrying',attempt=0,error=NULL,updated=? WHERE id=?",
                now(),
                j,
            )
        else:
            require(False)
    return {}


@app.get("/api/archive")
def archive(pid: str = "", u=auth):
    with db() as d:
        data = d.all(
            "SELECT j.pid,e.filename FROM jobs j JOIN exports e ON e.id=j.id WHERE j.uid=?"
            + (" AND j.pid=?" if pid else ""),
            *([u["id"], pid] if pid else [u["id"]]),
        )
    require(data, "No exports available")
    with tempfile.NamedTemporaryFile(dir=DATA, delete=False, suffix=".zip") as tmp:
        path = tmp.name
    with zipfile.ZipFile(path, "w", allowZip64=True) as z:
        for r in data:
            z.write(folder(r["pid"]) / r["filename"], r["filename"])
    return FileResponse(
        path, filename="ReelForge.zip", background=BackgroundTask(os.unlink, path)
    )


@app.post("/api/assets/{kind}")
def add_asset(kind: str, file: UploadFile, u=auth):
    ext = Path(file.filename or "").suffix.lower()[1:]
    require(
        ext
        in {
            "image": {"png", "jpg", "jpeg", "webp"},
            "music": {"mp3", "wav", "ogg", "m4a", "aac", "flac"},
            "font": {"ttf", "otf"},
            "video": EXT,
        }.get(kind, set()),
        "Unsupported asset type",
    )
    require(
        file.size and file.size < min(MAX, 512 * 1024**2),
        "Assets must be below 512 MiB",
    )
    i = uid()
    name = i + "." + ext
    path = asset(u["id"], name)
    path.parent.mkdir(exist_ok=True, parents=True)
    try:
        with path.open("wb") as f:
            shutil.copyfileobj(file.file, f)
        if kind == "image":
            from PIL import Image

            with Image.open(path) as im:
                require(
                    im.width * im.height < 30000000
                    and im.format in ["PNG", "JPEG", "WEBP"]
                )
                im.verify()
        elif kind == "font":
            from fontTools.ttLib import TTFont

            with TTFont(path) as font:
                require("name" in font)
        else:
            ff.probe(path, kind)
    except Exception:
        path.unlink(missing_ok=True)
        raise HTTPException(422, "Invalid media")
    with db() as d:
        d.run(
            "INSERT INTO assets VALUES(?,?,?,?,?,?,?)",
            i,
            u["id"],
            file.filename[:180],
            kind,
            name,
            file.size,
            now(),
        )
    return dict(id=i)


@app.delete("/api/assets/{i}")
def del_asset(i: str, u=auth):
    with db() as d:
        f = d.val("SELECT filename FROM assets WHERE id=? AND uid=?", i, u["id"])
        require(f, "Unavailable", 404)
        d.run("DELETE FROM assets WHERE id=?", i)
    asset(u["id"], f).unlink(missing_ok=True)
    return {}


@app.post("/api/kits")
def kit(x: Kit, i: str = "", u=auth):
    require(u["plan"] != "Free", "Upgrade to use brand kits", 403)
    with db() as d:
        if i:
            require(
                d.run(
                    "UPDATE kits SET data=? WHERE id=? AND uid=?",
                    pack(x.model_dump()),
                    i,
                    u["id"],
                ).rowcount
            )
        else:
            require(
                u["plan"] == "Pro"
                or not d.val("SELECT id FROM kits WHERE uid=?", u["id"]),
                "Premium includes one kit",
            )
            i = uid()
            d.run("INSERT INTO kits VALUES(?,?,?)", i, u["id"], pack(x.model_dump()))
    return dict(id=i)


@app.delete("/api/kits/{i}")
def del_kit(i: str, u=auth):
    with db() as d:
        d.run("DELETE FROM kits WHERE id=? AND uid=?", i, u["id"])
    return {}


app.mount(
    "/", StaticFiles(directory=ROOT / "frontend/public", html=True), name="studio"
)

attach_docs(app)
