"""Durable queue supervisor. Each media job runs in its own process group."""

from backend.core import db, now, migrate, ROOT, env, PG, folder, DATA
import os, subprocess, sys, time, signal, shutil, threading


def claim():
    with db() as d:
        d.lock()
        d.run(
            "UPDATE jobs SET state=CASE WHEN attempt<3 THEN 'queued' ELSE 'failed' END,stage='Interrupted',error='Worker stopped' WHERE state='running' AND updated<?",
            now() - 120,
        )
        row = d.get(
            "SELECT id FROM jobs WHERE state='queued' ORDER BY priority DESC,created ASC LIMIT 1"
            + (" FOR UPDATE SKIP LOCKED" if PG else "")
        )
        if row:
            d.run(
                "UPDATE jobs SET state='running',error=NULL,stage='Starting',attempt=attempt+1,progress=0,updated=? WHERE id=?",
                now(),
                row["id"],
            )
            return row["id"]


def stop(p):
    if p.poll() is None:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True
            )
        else:
            os.killpg(p.pid, signal.SIGKILL)
        p.wait()


def supervise(j):
    p = subprocess.Popen(
        [sys.executable, "-m", "workers.pipeline", j],
        cwd=ROOT,
        start_new_session=os.name != "nt",
    )
    t = now()
    try:
        while p.poll() is None:
            time.sleep(0.7)
            with db() as d:
                if d.val("SELECT state FROM jobs WHERE id=?", j) != "running":
                    return
                if now() - t > int(env("JOB_TIMEOUT", "14400")):
                    break
                d.run(
                    "UPDATE jobs SET updated=? WHERE id=? AND state='running'", now(), j
                )
        with db() as d:
            d.run(
                "UPDATE jobs SET state=CASE WHEN attempt<2 THEN 'queued' ELSE 'failed' END,stage='Interrupted',error='Worker stopped or time limit exceeded' WHERE id=? AND state='running'",
                j,
            )
    finally:
        stop(p)


def clean():
    with db() as d:
        d.run("DELETE FROM sessions WHERE expires<?", now())
        days = int(env("RETENTION_DAYS", "0"))
        if days:
            for row in d.all(
                "SELECT id FROM projects WHERE updated<? AND id NOT IN (SELECT pid FROM jobs WHERE state IN (?,?))",
                now() - days * 86400,
                "running",
                "queued",
            ):
                d.run("DELETE FROM projects WHERE id=?", row["id"])
                shutil.rmtree(folder(row["id"]), ignore_errors=True)
        for f in (DATA / "projects").glob("*"):
            if (
                f.is_dir()
                and f.stat().st_mtime < now() - 600
                and not d.val("SELECT id FROM projects WHERE id=?", f.name)
            ):
                shutil.rmtree(f, ignore_errors=True)


def loop():
    check = 0
    while True:
        if now() - check > 1800:
            clean()
            check = now()
        j = claim()
        if j:
            supervise(j)
        else:
            time.sleep(0.65)


if __name__ == "__main__":
    migrate()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    for _ in range(max(0, int(env("WORKERS", "1")) - 1)):
        threading.Thread(target=loop, daemon=True).start()
    loop()
