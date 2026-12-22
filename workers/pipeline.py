from backend.core import db, uid, now, pack, folder, usage, PLANS, env, MAX, get_asset
from backend.models import Options, Edit, Kit, Render, Style
import analysis_engine as ai
import render as ff
import os, sys, json, time, traceback, urllib.parse


def fetch(url, src, report):
    import httpx, socket, ipaddress

    parsed = urllib.parse.urlparse(url)
    hosts = env(
        "IMPORT_HOSTS", "storage.googleapis.com,public.blob.vercel-storage.com"
    ).split(",")
    if (
        parsed.scheme != "https"
        or parsed.hostname not in hosts
        or parsed.username
        or parsed.port not in [None, 443]
    ):
        raise ValueError(
            "Direct HTTPS links from these storage hosts are supported: "
            + ", ".join(hosts)
        )
    if any(
        not ipaddress.ip_address(r[4][0]).is_global
        for r in socket.getaddrinfo(parsed.hostname, 443)
    ):
        raise ValueError("Invalid storage address")
    with httpx.stream(
        "GET", url, timeout=40, follow_redirects=False, trust_env=False
    ) as res:
        if res.status_code != 200:
            raise ValueError(
                "The provider could not return this video. Check access and expiry."
            )
        length = int(res.headers.get("content-length", 0))
        with src.open("wb") as f:
            for block in res.iter_raw(512 * 1024):
                if f.tell() + len(block) > MAX:
                    raise ValueError("File exceeds upload limit")
                f.write(block)
                if length:
                    report(f.tell() / length)


def start(job):
    user, pid, j, cid = (job[x] for x in ("uid", "pid", "id", "cid"))
    cfg = json.loads(job["config"])
    root = folder(pid)
    last = [0, ""]

    def stage(title, pct, end=None):
        def post(frac):
            if last[1] == title and time.monotonic() - last[0] < 0.5:
                return
            last[:] = time.monotonic(), title
            with db() as d:
                if not d.run(
                    "UPDATE jobs SET progress=?,stage=?,updated=? WHERE id=? AND state='running'",
                    round(pct + ((end or pct) - pct) * frac, 2),
                    title,
                    now(),
                    j,
                ).rowcount:
                    raise SystemExit()

        post(0)
        return post

    with db() as d:
        p = d.get(
            "SELECT p.*,v.filename,v.metadata,s.plan FROM projects p JOIN videos v ON v.pid=p.id JOIN subscriptions s ON s.uid=p.uid WHERE p.id=? AND p.uid=?",
            pid,
            user,
        )
    src = root / p["filename"]
    if job["kind"] in ["render", "preview"]:
        e = Edit(**cfg["edit"])
        rc = Render(**cfg["render"])
        meta = json.loads(p["metadata"])
        preview = job["kind"] == "preview"
        if rc.resolution > PLANS[p["plan"]][1]:
            raise ValueError("Resolution exceeds plan")
        with db() as d:
            events = json.loads(
                d.val("SELECT analysis FROM transcripts WHERE pid=?", pid)
            )["events"]
        out = root / (j + (".webm" if rc.codec == "VP9" else ".mp4"))
        ff.render(
            user,
            root / "proxy.mp4" if preview else src,
            meta,
            e,
            rc,
            events,
            out,
            stage("Rendering preview" if preview else "Encoding " + rc.codec, 4, 97),
            p["plan"] == "Free",
            preview,
        )
        stage("Verifying output", 98)
        data = ff.probe(out)
        if (data["width"], data["height"]) != ff.size(e.ratio, rc.resolution):
            raise ValueError("Output dimensions did not match request")
        with db() as d:
            if d.val("SELECT state FROM jobs WHERE id=?", j) != "running":
                out.unlink(missing_ok=True)
                return
            if preview:
                os.replace(out, root / (cid + ".mp4"))
            else:
                d.run(
                    "INSERT INTO exports VALUES(?,?,?,?)",
                    j,
                    out.name,
                    pack(dict(data, title=e.title, resolution=rc.resolution)),
                    out.stat().st_size,
                )
        return
    if "url" in cfg:
        fetch(cfg["url"], src, stage("Importing video", 0, 4))
        with db() as d:
            d.run("UPDATE jobs SET config='{}' WHERE id=?", j)
    opt = Options(**json.loads(p["options"]))
    stage("Inspecting media", 5)
    meta = ff.probe(src)
    dur = meta["duration"]
    with db() as d:
        d.lock()
        from backend.core import PG

        if PG:
            d.run("SELECT id FROM users WHERE id=? FOR UPDATE", user)
        if d.val("SELECT value FROM settings WHERE id=?", "paused") == "yes":
            raise ValueError("New analysis paused by administrator")
        if not d.val("SELECT id FROM usage_log WHERE pid=?", pid):
            if usage(d, user) + dur > 60 * PLANS[p["plan"]][0]:
                raise ValueError("Monthly processing limit reached")
            d.run(
                "INSERT INTO usage_log VALUES(?,?,?,?,?)", uid(), user, pid, dur, now()
            )
        d.run(
            "UPDATE videos SET metadata=?,size=? WHERE pid=?",
            pack(meta),
            src.stat().st_size,
            pid,
        )
    proxy = root / "proxy.mp4"
    ff.proxy(src, root / "new.mp4", meta, stage("Creating editing proxy", 6, 24))
    os.replace(root / "new.mp4", proxy)
    wav = root / "sound.wav"
    if meta["audio"]:
        ff.sound(src, wav, dur, stage("Extracting audio", 24, 30))
    en, gaps, beats = ai.audio(wav, dur)
    cues, lang, model = ai.speech(
        wav, opt.lang, dur, stage("Transcribing speech", 30, 53)
    )
    wav.unlink(missing_ok=True)
    events = ai.vision(proxy, dur, en, stage("Detecting scenes and subjects", 53, 74))
    from semantics import analyze

    stage("Analyzing topics", 74)
    semantic = analyze(cues, lang)
    if semantic:
        model += " + MiniLM"
    stage("Scoring highlights", 75)
    picked = ai.rank(dur, opt, events, en, cues, gaps, beats, semantic)
    if not picked:
        raise ValueError("No usable moments found")
    ff.picture(src, root / "cover.jpg", min(picked[0]["poster"], dur * 0.9))
    stats = dict(events=events, beats=beats, waveform=en, gaps=gaps)
    brand = None
    if opt.kit:
        with db() as d:
            brand = Kit(
                **json.loads(
                    d.val("SELECT data FROM kits WHERE uid=? AND id=?", user, opt.kit)
                    or "{}"
                )
            )
    items = []
    for i, r in enumerate(picked):
        a, b = r["a"], r["b"]
        lines = [c for c in cues if a < c["b"] and b > c["a"]]
        social = ai.content(p["name"], lines, opt.category)
        cid = uid()
        style = Style(**TEMPLATES[opt.template])
        meta_settings = opt.model_dump()
        edit = Edit(
            **meta_settings,
            title=social["title"] if lines else f"{p['name'][:160]} · {i + 1}",
            parts=ai.parts(a, b, gaps, cues, opt),
            style=style,
            cues=lines,
            social=social,
        )
        if brand:
            edit.style = brand.style
            edit.logo = brand.logo if brand.watermark else ""
            edit.transition = brand.transition
            for target, at in [(brand.intro, 0), (brand.outro, len(edit.parts) + 1)]:
                if target:
                    from backend.models import Part

                    edit.parts.insert(
                        at,
                        Part(
                            a=0,
                            b=ff.probe(get_asset(user, target, ["video"]))["duration"],
                            source=target,
                        ),
                    )
        ff.render(
            user,
            proxy,
            meta,
            edit,
            Render(resolution=480, quality="Draft", fps=24),
            events,
            root / (cid + ".mp4"),
            stage(
                f"Generating reel {i + 1} of {len(picked)}",
                76 + 23 * i / len(picked),
                76 + 23 * (i + 1) / len(picked),
            ),
            p["plan"] == "Free",
            True,
        )
        items.append((cid, r, edit.model_dump()))
    with db() as d:
        if d.val("SELECT state FROM jobs WHERE id=?", j) != "running":
            return
        d.run("DELETE FROM transcripts WHERE pid=?", pid)
        d.run("INSERT INTO transcripts VALUES(?,?,?,?)", pid, lang, model, pack(stats))
        for seq, c in enumerate(cues):
            d.run(
                "INSERT INTO segments VALUES(?,?,?,?,?,?)",
                pid,
                seq,
                c["a"],
                c["b"],
                c["text"],
                pack(c["words"]),
            )
        for cid, r, e in items:
            d.run("INSERT INTO clips VALUES(?,?,?,?)", cid, pid, pack(r), now())
            d.run("INSERT INTO subtitles VALUES(?,?)", cid, pack(e.pop("cues")))
            d.run("INSERT INTO timelines(cid,edit) VALUES(?,?)", cid, pack(e))
        d.run("UPDATE projects SET updated=? WHERE id=?", now(), pid)


TEMPLATES = json.loads(
    (
        __import__("pathlib").Path(__file__).resolve().parents[1]
        / "frontend/public/styles.json"
    ).read_text()
)
if __name__ == "__main__":
    j = sys.argv[1]
    with db() as d:
        job = d.get("SELECT * FROM jobs WHERE id=?", j)
    if job:
        try:
            start(job)
            with db() as d:
                if d.run(
                    "UPDATE jobs SET state='done',stage='Completed',progress=100,updated=? WHERE id=? AND state='running'",
                    now(),
                    j,
                ).rowcount:
                    d.notify(
                        job["uid"],
                        job["kind"].title()
                        + " completed · "
                        + d.val("SELECT name FROM projects WHERE id=?", job["pid"]),
                    )
        except Exception as exc:
            traceback.print_exc()
            msg = (
                str(exc)[:900]
                if isinstance(exc, ValueError)
                else "Media processing failed. Check worker logs and retry."
            )
            with db() as d:
                d.run(
                    "UPDATE jobs SET state='failed',stage='Failed',error=?,updated=? WHERE id=? AND state='running'",
                    msg,
                    now(),
                    j,
                )
                d.notify(job["uid"], "Job failed · " + msg[:170])
