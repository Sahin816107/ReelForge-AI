"""Run from root with python -m tests.integration. Owns temporary accounts and media."""

import os, subprocess, tempfile, socket, time, zipfile, io, sys, json, shutil
from pathlib import Path
import httpx

root = Path(__file__).resolve().parents[1]


def test_run():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with tempfile.TemporaryDirectory() as temp:
        url = f"http://127.0.0.1:{port}"
        env = dict(
            os.environ,
            APP_MODE="local",
            PUBLIC_URL=url,
            STORAGE=temp,
            PORT=str(port),
            BILLING="development",
            DATABASE_URL=os.getenv("TEST_DB", ""),
            REDIS_URL="",
            SMTP_HOST="",
            ADMIN_EMAIL="editor@example.test",
            WHISPER_MODEL="tiny",
            WRITER_URL="",
            WRITER_MODEL="",
        )

        def client():
            return httpx.Client(
                base_url=url + "/api/",
                headers={"x-reelforge": "1"},
                trust_env=False,
                timeout=60,
            )

        c = client()
        other = client()

        def check(resp):
            if not resp.is_success:
                raise AssertionError((resp.status_code, resp.text))
            return resp.json()

        def post(path, x=None):
            return check(c.post(path, json=x or {}))

        def get(path):
            return check(c.get(path))

        def verify(name, ok):
            assert ok, name
            print("PASS", name, flush=True)

        def wait(j, goal="done"):
            end = time.time() + 360
            while time.time() < end:
                if worker and worker.poll() is not None:
                    raise RuntimeError("Worker stopped")
                job = next(r for r in get("state")["jobs"] if r["id"] == j)
                if job["state"] not in ["queued", "running"]:
                    assert job["state"] == goal, job
                    return job
                time.sleep(0.7)
            raise TimeoutError(j)

        def inspect(path):
            return json.loads(
                subprocess.check_output(
                    ["ffprobe", "-v", "error", "-show_streams", "-of", "json", path]
                )
            )["streams"]

        def upload(data, **opts):
            opts.update(
                filename="sample.mp4",
                fingerprint="sample" + str(len(data)),
                size=len(data),
            )
            pid = post("uploads", opts)["pid"]
            n = len(data) // 2
            check(c.put(f"uploads/{pid}?offset=0", content=data[:n]))
            verify("Resumable chunk offset", post("uploads", opts)["offset"] == n)
            check(c.put(f"uploads/{pid}?offset={n}", content=data[n:]))
            return pid, post("uploads/" + pid + "/complete")["job"]

        log = open(Path(temp) / "app.log", "w")
        http = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "backend.app:app",
                "--port",
                str(port),
                "--no-access-log",
            ],
            cwd=root,
            env=env,
            stdout=log,
            stderr=log,
        )
        worker = None
        try:
            for _ in range(50):
                try:
                    if c.get("config").status_code == 200:
                        break
                except httpx.ConnectError:
                    time.sleep(0.2)
            worker = subprocess.Popen(
                [sys.executable, "-m", "workers.run"],
                cwd=root,
                env=env,
                stdout=log,
                stderr=log,
            )
            user = {
                "email": "editor@example.test",
                "name": "Editor",
                "password": "test-only-12345",
            }
            who = post("auth/register", user)["id"]
            post("logout")
            verify(
                "Registration, logout, login",
                c.get("state").status_code == 401
                and post("auth/login", user)["id"] == who,
            )
            verify("Admin protection", c.get("admin").status_code == 403)
            post("auth/forgot", user)
            import re

            tokens = re.findall(
                r"/#/(verify|reset)/([\w-]+)", (Path(temp) / "app.log").read_text()
            )
            for kind, key in tokens:
                post("confirm/" + kind, dict(token=key, password=user["password"]))
            verify(
                "Verify, reset, admin access",
                len(tokens) == 2 and get("admin")["ffmpeg"],
            )
            post("billing/plan/Pro")
            state = get("state")
            verify(
                "Development billing and ledger",
                state["user"]["plan"] == "Pro"
                and state["payments"][0]["provider"] == "Development",
            )
            verify(
                "Invalid payment signature rejected",
                c.post("billing/webhook", json={}).status_code == 403,
            )
            samples = root / "backend/samples"
            pid, j = upload((samples / "0.mp4").read_bytes(), lang="en")
            wait(j)
            p = get("projects/" + pid)
            verify(
                "Metadata and preview generation",
                p["metadata"]["audio"] == "aac" and len(p["clips"]) >= 2,
            )
            cid = p["clips"][0]["id"]
            cl = get("clips/" + cid)
            verify("Extracted audio and waveform", max(cl["stats"]["waveform"]) > 0.2)
            text = " ".join(q["text"] for q in cl["transcript"])
            if os.getenv("REQUIRE_SEMANTICS") == "1":
                verify("MiniLM inference", "MiniLM" in p["speech"]["engine"])
            verify(
                "Whisper speech and timestamps",
                len(text) > 50
                and "interview" in text.lower()
                and cl["transcript"][0]["words"],
            )
            verify(
                "OpenCV face tracking",
                any(v["mode"] == "face" for v in cl["stats"]["events"]),
            )
            verify(
                "Clip ranking",
                all(r["info"]["why"] for r in p["clips"])
                and len({r["info"]["a"] for r in p["clips"]}) > 1,
            )
            verify(
                "Stream range",
                c.get(url + cl["preview"], headers={"range": "bytes=0-100"}).status_code
                == 206,
            )
            check(other.post("local"))
            verify(
                "Cross-account isolation",
                other.get("projects/" + pid).status_code == 404
                and other.get(url + cl["preview"]).status_code == 403
                and other.get("clips/" + cid).status_code == 404,
            )
            e = cl["edit"]
            start = e["cues"][0]["words"][0][0]
            e.update(
                title="An edited short",
                parts=[
                    {"a": start, "b": start + 0.55},
                    {"a": start + 0.7, "b": start + 1.15},
                ],
                overlay="শুরু • नमस्ते",
                transition="fade",
                keys=[dict(t=0, x=40), dict(t=0.8, x=62)],
            )
            check(c.put("clips/" + cid, json=e))
            verify(
                "Timeline edit and stale revision rejection",
                get("clips/" + cid)["edit"]["title"] == e["title"]
                and c.put("clips/" + cid, json=e).status_code == 409,
            )
            verify(
                "SRT and VTT",
                "-->" in c.get(f"clips/{cid}/captions/srt").text
                and c.get(f"clips/{cid}/captions/vtt").text.startswith("WEBVTT"),
            )
            for res, ratio, expected in [
                (1080, "9:16", (1080, 1920)),
                (2160, "9:16", (2160, 3840)),
                (2160, "16:9", (3840, 2160)),
            ]:
                e = get("clips/" + cid)["edit"]
                e["ratio"] = ratio
                check(c.put("clips/" + cid, json=e))
                r = wait(
                    post(
                        "render",
                        dict(ids=[cid], resolution=res, quality="Draft", fps=24),
                    )[0]
                )
                out = Path(temp) / "file.mp4"
                out.write_bytes(c.get(url + r["url"]).content)
                v, a = inspect(out)[:2]
                subprocess.run(
                    ["ffmpeg", "-v", "error", "-xerror", "-i", out, "-f", "null", "-"],
                    check=True,
                )
                verify(
                    f"Download, full decode, FFprobe {expected}",
                    (v["width"], v["height"]) == expected
                    and a["codec_name"] == "aac"
                    and v["r_frame_rate"] == "24/1",
                )
            verify(
                "Archive integrity",
                len(zipfile.ZipFile(io.BytesIO(c.get("archive").content)).namelist())
                == 3,
            )
            ids = [row["id"] for row in p["clips"][:2]]
            batch = post("render", dict(ids=ids, resolution=480, quality="Draft"))
            post("jobs/" + batch[1] + "/cancel")
            wait(batch[1], "cancelled")
            wait(batch[0])
            verify("Batch scheduling and cancellation", len(batch) == 2)
            post("billing/plan/Free")
            verify(
                "Plan ceiling",
                c.post("render", json=dict(ids=[cid], resolution=2160)).status_code
                == 403,
            )
            post("billing/plan/Pro")
            broken, bj = upload(b"invalid media")
            wait(bj, "failed")
            # Repair the fixture on disk to check retry against the original job identity.
            shutil.copy(
                samples / "1.mp4", Path(temp) / "projects" / broken / "source.mp4"
            )
            post("jobs/" + bj + "/retry")
            wait(bj)
            verify("Failed job retry", get("projects/" + broken)["clips"])
            check(c.delete("projects/" + pid))
            verify(
                "Project deletion",
                c.get("projects/" + pid).status_code == 404
                and not (Path(temp) / "projects" / pid).exists(),
            )
        except BaseException:
            log.flush()
            print((Path(temp) / "app.log").read_text()[-2800:])
            raise
        finally:
            if worker:
                worker.terminate()
                worker.wait()
            http.terminate()
            http.wait()
            log.close()


if __name__ == "__main__":
    test_run()
