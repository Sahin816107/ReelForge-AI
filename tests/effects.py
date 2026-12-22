"""Short software-render matrix. Run independently of the HTTP tests."""

import tempfile, subprocess, os, shutil
from pathlib import Path


def run():
    with tempfile.TemporaryDirectory() as temp:
        os.environ.update(STORAGE=temp, DATABASE_URL="", APP_MODE="local", NVENC="0")
        from backend.core import migrate, db, asset, uid, ROOT, now
        from backend.models import Edit, Render
        import render as ff

        migrate()
        u = uid()
        logo = uid()
        music = uid()
        extra = uid()
        temp = Path(temp)
        src = ROOT / "backend/samples/0.mp4"
        m = ff.probe(src)

        def cmd(*args):
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args], check=True)

        asset(u, "x").parent.mkdir(parents=True)
        shutil.copy(ROOT / "frontend/public/1.jpg", asset(u, logo + ".jpg"))
        shutil.copy(ROOT / "backend/samples/1.mp4", asset(u, extra + ".mp4"))
        cmd(
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=300:duration=2",
            asset(u, music + ".wav"),
        )
        with db() as d:
            d.run("INSERT INTO users(id,name) VALUES(?,?)", u, "Tester")
            for name, kind, ext in [
                (music, "music", ".wav"),
                (logo, "image", ".jpg"),
                (extra, "video", ".mp4"),
            ]:
                d.run(
                    "INSERT INTO assets VALUES(?,?,?,?,?,?,?)",
                    name,
                    u,
                    "demo",
                    kind,
                    name + ext,
                    1,
                    now(),
                )

        def test(name, e, rc, src=src, m=m):
            dst = temp / (name + (".webm" if rc.codec == "VP9" else ".mp4"))
            ff.render(u, src, m, e, rc, [], dst, lambda v: None, True)
            out = ff.probe(dst)
            assert (out["width"], out["height"]) == ff.size(e.ratio, rc.resolution)
            assert (
                abs(out["duration"] - sum(p.b - p.a for p in e.parts) / e.speed) < 0.28
            ), (name, out)
            cmd("-xerror", "-i", dst, "-f", "null", "-")
            print(
                "PASS",
                name,
                out["width"],
                out["height"],
                out["codec"],
                round(out["duration"], 3),
                flush=True,
            )

        opts = dict(
            title="Sample",
            parts=[dict(a=0.1, b=0.8), dict(a=2, b=2.7, source=extra)],
            cues=[dict(a=0.1, b=0.8, text="পরীক্ষা • नमस्ते")],
            overlay="Video",
            logo=logo,
            music=music,
            duck=True,
            enhance=True,
            normalize=True,
            denoise=True,
            autoColor=True,
            fade=0.1,
            speed=1.2,
            transition="white",
        )
        for i, v in enumerate(["blur", "split", "gaming", "manual"]):
            test(
                v,
                Edit(
                    **opts,
                    layout=v,
                    rotate=90 if i == 3 else 0,
                    ratio=["4:5", "9:16", "1:1", "16:9"][i],
                ),
                Render(
                    resolution=480,
                    codec=["VP9", "H264", "HEVC", "H264"][i],
                    fps=[25, 50, 60, 30][i],
                    quality="Draft",
                ),
            )
        silent = temp / "silent.webm"
        cmd(
            "-i",
            src,
            "-an",
            "-t",
            "3",
            "-c:v",
            "libvpx-vp9",
            "-cpu-used",
            "6",
            "-threads",
            "3",
            silent,
        )
        test(
            "silent",
            Edit(title="Silent", parts=[dict(a=0, b=1)], ratio="2:3"),
            Render(resolution=720, fps=24, bitrate=2),
            silent,
            ff.probe(silent),
        )
        test(
            "long-timeline",
            Edit(
                title="Long",
                parts=[dict(a=i, b=i + 0.25) for i in range(14)],
                music=music,
            ),
            Render(resolution=480, fps=24, quality="Draft"),
        )


if __name__ == "__main__":
    run()
