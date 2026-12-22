import subprocess as sp, tempfile, json, shutil, math
from pathlib import Path
from fractions import Fraction
from backend.core import get_asset, env

THREADS = env("THREADS", "4")
PROTOCOL = [
    "-protocol_whitelist",
    "file,pipe",
    "-format_whitelist",
    "mov,matroska,webm,avi,mov,mp4,m4a,3gp,3g2,mj2,mp3,wav,ogg,flac,aac,png_pipe,jpeg_pipe,webp_pipe,image2",
]


def probe(path, kind="video"):
    out = sp.run(
        [
            "ffprobe",
            "-v",
            "error",
            *PROTOCOL,
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        timeout=60,
    )
    if out.returncode:
        raise ValueError("Unsupported or corrupt media file")
    info = json.loads(out.stdout)
    streams = info["streams"]
    v = next(
        (
            s
            for s in streams
            if s["codec_type"] == "video"
            and not s.get("disposition", {}).get("attached_pic")
        ),
        None,
    )
    a = next((s for s in streams if s["codec_type"] == "audio"), {})
    if kind == "video" and not v:
        raise ValueError("This file does not contain video")
    if kind == "music" and not a:
        raise ValueError("Missing audio stream")
    v = v or {}
    w, h = v.get("width", 0), v.get("height", 0)
    if any(
        abs(int(s.get("rotation", 0))) % 180 == 90 for s in v.get("side_data_list", [])
    ):
        w, h = h, w
    duration = float(info["format"].get("duration") or v.get("duration", 0))
    if not 0.1 <= duration <= 28800 or w * h > 85000000:
        raise ValueError("Use a valid file between 0.1 seconds and 8 hours")
    try:
        fps = float(Fraction(v.get("avg_frame_rate", "0")))
    except (ZeroDivisionError, ValueError):
        fps = 0
    return dict(
        width=w,
        height=h,
        duration=duration,
        fps=round(fps, 3),
        codec=v.get("codec_name", ""),
        audio=a.get("codec_name", ""),
        channels=a.get("channels", 0),
    )


def run(args, duration, report, cwd=None):
    with tempfile.TemporaryFile() as err:
        proc = sp.Popen(
            [
                "ffmpeg",
                "-nostdin",
                "-y",
                "-loglevel",
                "error",
                "-threads",
                THREADS,
                "-filter_complex_threads",
                THREADS,
                "-progress",
                "pipe:1",
                *map(str, args),
            ],
            stdin=sp.DEVNULL,
            stdout=sp.PIPE,
            stderr=err,
            cwd=cwd,
            text=True,
        )
        try:
            for line in proc.stdout:
                if line.startswith("out_time_us="):
                    try:
                        v = float(line.split("=")[1]) / 1000000
                    except ValueError:
                        continue
                    report(max(0, min(1, v / duration)))
            if proc.wait():
                err.seek(0)
                raise RuntimeError("FFmpeg: " + err.read(1400).decode(errors="replace"))
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            proc.stdout.close()


def proxy(src, outfile, meta, report):
    run(
        [
            *PROTOCOL,
            "-i",
            src,
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            "-vf",
            "scale=w='min(960,iw)':h='min(720,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1,fps=24,format=yuv420p",
            "-c:v",
            "libx264",
            "-threads",
            THREADS,
            "-preset",
            "veryfast",
            "-crf",
            "25",
            "-c:a",
            "aac",
            "-ac",
            "2",
            "-movflags",
            "+faststart",
            outfile,
        ],
        meta["duration"],
        report,
    )


def sound(src, path, duration, report):
    run(
        [
            *PROTOCOL,
            "-i",
            src,
            "-vn",
            "-ar",
            "16000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            path,
        ],
        duration,
        report,
    )


def picture(src, dst, t):
    run(
        [
            *PROTOCOL,
            "-ss",
            max(0, t),
            "-i",
            src,
            "-frames:v",
            "1",
            "-vf",
            "scale=720:-2",
            "-q:v",
            "3",
            dst,
        ],
        1,
        lambda v: None,
    )
    if not dst.exists():
        raise ValueError("Unable to extract frame")


def size(ratio, res):
    w, h = map(int, ratio.split(":"))
    return (
        (round(res * w / h / 2) * 2, res)
        if w >= h
        else (res, round(res * h / w / 2) * 2)
    )


def stamp(t, mode="ass"):
    unit = 100 if mode == "ass" else 1000
    s, f = divmod(round(max(t, 0) * unit), unit)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    if mode == "ass":
        return f"{h}:{m:02}:{s:02}.{f:02}"
    return f"{h:02}:{m:02}:{s:02}" + ("," if mode == "srt" else ".") + f"{f:03}"


def mapped(e):
    cursor = 0
    for p in e.parts:
        for c in sorted(e.cues, key=lambda v: v.a):
            if c.source != p.source or c.a >= p.b or c.b <= p.a:
                continue
            words = [
                (
                    cursor + (max(a, p.a) - p.a) / e.speed,
                    cursor + (min(b, p.b) - p.a) / e.speed,
                    w,
                )
                for a, b, w in c.words
                if min(b, p.b) > max(a, p.a)
            ]
            if c.words and not words:
                continue
            yield (
                cursor + (max(c.a, p.a) - p.a) / e.speed,
                cursor + (min(c.b, p.b) - p.a) / e.speed,
                " ".join(w for a, b, w in words) if words else c.text,
                words,
            )
        cursor += (p.b - p.a) / e.speed


def subtitles(e, fmt):
    header = "WEBVTT\n\n" if fmt == "vtt" else ""
    return header + "".join(
        f"{i}\n{stamp(a, fmt)} --> {stamp(b, fmt)}\n{txt}\n\n"
        for i, (a, b, txt, _) in enumerate(mapped(e), 1)
    )


def color(c):
    return "&H" + c[5:7] + c[3:5] + c[1:3] + "&"


def clean(t):
    return (
        t.replace("\\", "＼")
        .replace("{", "(")
        .replace("}", ")")
        .replace("\r", "")
        .replace("\n", r"\N")
    )


def ass(e, dim, total, free):
    w, h = dim
    s = e.style
    factor = min(w, h) / 1080
    lines = [
        f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
ScaledBorderAndShadow: yes
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{s.font},{s.size * factor},{color(s.accent)[:-1]},{color(s.color)[:-1]},{color(s.bg if s.box else "#080810")[:-1]},&H80000000,-1,0,0,0,100,100,0,0,{3 if s.box else 1},{(9 if s.box else s.outline) * factor},{s.shadow * factor},5,{int(0.05 * w)},{int(0.05 * w)},0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"""
    ]

    def add(a, b, x, y, text, tags=""):
        lines.append(
            f"Dialogue: 0,{stamp(a)},{stamp(b)},Default,,0,0,0,,{{\\pos({int(w * x / 100)},{int(h * y / 100)}){tags}}}"
            + text
        )

    if e.captions:
        for a, b, txt, words in mapped(e):
            if not words:
                ws = txt.split()
                words = [
                    (a + i * (b - a) / len(ws), a + (i + 1) * (b - a) / len(ws), word)
                    for i, word in enumerate(ws)
                ]
            words = [
                (l, u, clean(word.upper() if s.upper else word)) for l, u, word in words
            ]
            if s.animation == "words":
                for l, u, word in words:
                    add(l, u, s.x, s.y, word, r"\fad(45,40)")
                continue
            tags = (
                r"\fscx80\fscy80\t(0,125,\fscx100\fscy100)"
                if s.animation == "pop"
                else ""
            )
            out = []
            for i, (l, u, word) in enumerate(words):
                if s.animation == "karaoke":
                    until = words[i + 1][0] if i + 1 < len(words) else b
                    out.append(
                        r"{\kf" + str(max(1, round((until - l) * 100))) + "}" + word
                    )
                else:
                    c = (
                        s.accent
                        if s.keyword and s.keyword.lower() in word.lower()
                        else s.color
                    )
                    out.append(r"{\c" + color(c) + "}" + word)
            add(a, b, s.x, s.y, " ".join(out), tags)
    if e.overlay:
        add(
            e.textFrom,
            e.textTo or total,
            e.textX,
            e.textY,
            clean(e.overlay),
            r"\c" + color(e.textColor) + r"\fs" + str(round(76 * factor)),
        )
    if free:
        add(
            0,
            total,
            81,
            95,
            "ReelForge AI",
            r"\c&HFFFFFF&\fs" + str(round(40 * factor)),
        )
    return "\n".join(lines) + "\n"


def interp(keys, axis):
    if not keys:
        return "0.5"
    keys = sorted(keys, key=lambda k: k["t"])
    val = str(keys[-1][axis] / 100)
    for l, r in reversed(list(zip(keys, keys[1:]))):
        slope = (r[axis] - l[axis]) / 100 / max(0.001, r["t"] - l["t"])
        val = f"if(lt(t,{r['t']:.3f}),{l[axis] / 100:.4f}+max(0,t-{l['t']:.3f})*{slope:.5f},{val})"
    return val


def render(user, src, meta, e, config, events, dst, report, free=False, preview=False):
    W, H = size(e.ratio, config.resolution)
    fps = config.fps
    total = sum(p.b - p.a for p in e.parts) / e.speed
    args = []
    graph = []
    cursor = 0
    flabel = ""
    extra = {}
    if len(e.parts) > 120:
        raise ValueError("Timeline too complex")
    # Bound the number of simultaneously opened decoders for large cut lists.
    if len(e.parts) > 12:
        with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
            clips = []
            for j in range(0, len(e.parts), 12):
                small = e.model_copy(deep=True)
                small.parts = e.parts[j : j + 12]
                partdur = sum(p.b - p.a for p in small.parts) / e.speed
                small.textFrom = max(0, e.textFrom - cursor)
                if e.textTo and e.textTo <= cursor:
                    small.overlay = ""
                small.textTo = max(0, e.textTo - cursor)
                small.keys = [k.model_copy(update={"t": k.t - cursor}) for k in e.keys]
                small.music = ""
                clip = Path(tmp) / ("part" + str(j) + dst.suffix)
                render(
                    user,
                    src,
                    meta,
                    small,
                    config,
                    events,
                    clip,
                    lambda v: report(0.94 * (cursor + partdur * v) / total),
                    free,
                    preview,
                )
                clips.append(clip)
                cursor += partdur
            (Path(tmp) / "parts.txt").write_text(
                "".join("file " + p.name + "\n" for p in clips)
            )
            args = ["-f", "concat", "-i", "parts.txt"]
            if e.music:
                args += [
                    "-stream_loop",
                    "-1",
                    "-i",
                    get_asset(user, e.music, ["music"]),
                    "-filter_complex",
                    mix("0:a", 1, e, total),
                    "-map",
                    "0:v",
                    "-map",
                    "[audio]",
                    "-c:a",
                    "libopus" if config.codec == "VP9" else "aac",
                ]
            else:
                args += ["-c:a", "copy"]
            run(
                args + ["-c:v", "copy", "-t", total, dst],
                total,
                lambda v: report(0.94 + 0.06 * v),
                tmp,
            )
        return
    for i, p in enumerate(e.parts):
        path, data = src, meta
        if p.source:
            if p.source not in extra:
                file = get_asset(user, p.source, ["video"])
                extra[p.source] = (file, probe(file))
            path, data = extra[p.source]
        if p.b > data["duration"] + 0.12:
            raise ValueError("Trim exceeds source duration")
        dur = (p.b - p.a) / e.speed
        args += ["-threads", "2", *PROTOCOL, "-ss", p.a, "-t", p.b - p.a, "-i", path]
        rotation = {
            0: "",
            90: "transpose=1,",
            180: "hflip,vflip,",
            270: "transpose=2,",
        }[e.rotate]
        base = f"[{i}:v]setpts=(PTS-STARTPTS)/{e.speed},fps={fps},{rotation}setsar=1,"
        if e.layout == "blur":
            base += f"split[back{i}][front{i}];[back{i}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma=28[blur{i}];[front{i}]scale={W}:{H}:force_original_aspect_ratio=decrease[fit{i}];[blur{i}][fit{i}]overlay=(W-w)/2:(H-h)/2,"
        elif e.layout in ["split", "gaming"]:
            h1 = round(H * (0.32 if e.layout == "gaming" else 0.5) / 2) * 2
            base += f"split[top{i}][bot{i}];"
            for label, ht, x in [
                ("top", h1, 0.5 if e.layout == "gaming" else 0.2),
                ("bot", H - h1, 0.5 if e.layout == "gaming" else 0.8),
            ]:
                base += f"[{label}{i}]scale={W}:{ht}:force_original_aspect_ratio=increase,crop={W}:{ht}:(iw-ow)*{x}:(ih-oh)*{0.05 if label == 'top' else 0.5}[{label}c{i}];"
            base += f"[topc{i}][botc{i}]vstack,"
        else:
            zoom = e.zoom * (1.12 if e.autoZoom and (i % 2 or len(e.parts) == 1) else 1)
            # Scale only after cropping the source. Normalized subject coordinates are clamped at borders.
            keys = [{"t": k.t - cursor, "x": k.x, "y": k.y} for k in e.keys]
            if not keys and e.layout == "track" and not p.source and not e.rotate:
                keys = [
                    dict(t=(v["t"] - p.a) / e.speed, x=v["x"], y=v["y"])
                    for v in events
                    if p.a - 0.6 <= v["t"] <= p.b + 0.6
                ]
            keys = keys[:: max(1, math.ceil(len(keys) / 36))]
            coords = []
            for axis in ["x", "y"]:
                span = "iw" if axis == "x" else "ih"
                out = "ow" if axis == "x" else "oh"
                coords.append(
                    f"clip({span}*({interp(keys, axis)})-{out}/2,0,{span}-{out})"
                    if keys
                    else f"({span}-{out})*{getattr(e, axis) / 100}"
                )
            base += f"crop='max(2,trunc(min(iw,ih*{W}/{H})/{zoom}/2)*2)':'max(2,trunc(min(ih,iw*{H}/{W})/{zoom}/2)*2)':'{coords[0]}':'{coords[1]}',scale={W}:{H}:flags=lanczos,"
        base += f"format=yuv420p,setsar=1,eq=brightness={e.brightness}:contrast={e.contrast}:saturation={e.saturation}"
        if e.autoColor:
            base += ",grayworld,format=yuv420p"
        if e.transition != "cut":
            fade = min(0.24, dur / 3)
            col = "white" if e.transition == "white" else "black"
            base += f",fade=t=in:d={fade}:c={col},fade=t=out:st={dur - fade}:d={fade}:c={col}"
        graph.append(base + f",trim=duration={dur},setpts=PTS-STARTPTS[v{i}]")
        audio = (
            f"[{i}:a]aresample=48000,asetpts=PTS-STARTPTS,atempo={e.speed},apad"
            if data["audio"]
            else "anullsrc=r=48000:cl=stereo"
        )
        graph.append(
            audio
            + f",aformat=sample_rates=48000:channel_layouts=stereo,atrim=duration={dur},asetpts=PTS-STARTPTS[a{i}]"
        )
        flabel += f"[v{i}][a{i}]"
        cursor += dur
    graph.append(flabel + f"concat=n={len(e.parts)}:v=1:a=1[vid][snd]")
    effects = [f"volume={e.volume}"]
    if e.denoise:
        effects += ["afftdn=nf=-25"]
    if e.enhance:
        effects += ["highpass=f=85", "acompressor", "equalizer=f=3000:t=q:w=1:g=3"]
    if e.normalize:
        effects += ["dynaudnorm=f=150:g=5"]
    if e.fade:
        f = min(total / 2, e.fade)
        effects.extend([f"afade=t=in:d={f}", f"afade=t=out:st={total - f}:d={f}"])
    graph.append("[snd]" + ",".join(effects) + ("[voice]" if e.music else "[audio]"))
    idx = len(e.parts)
    if e.music:
        args += [
            "-stream_loop",
            "-1",
            *PROTOCOL,
            "-i",
            get_asset(user, e.music, ["music"]),
        ]
        graph.append(mix("voice", idx, e, total))
        idx += 1
    if e.logo:
        args += ["-i", get_asset(user, e.logo, ["image"])]
        graph.append(
            f"[{idx}:v]scale={int(W * e.logoSize / 100)}:-1[logo];[vid][logo]overlay=(W-w)*{e.logoX / 100}:(H-h)*{e.logoY / 100}[branded]"
        )
    graph.append(
        ("[branded]" if e.logo else "[vid]")
        + "ass=style.ass:fontsdir=fonts,format=yuv420p[out]"
    )
    vp = config.codec == "VP9"
    encoder = {"H264": "libx264", "VP9": "libvpx-vp9", "HEVC": "libx265"}[config.codec]
    params = ["-crf", {"Draft": "27", "Balanced": "21", "High": "17"}[config.quality]]
    if config.bitrate:
        params = ["-b:v", f"{config.bitrate}M"]
    elif vp:
        params += ["-b:v", "0"]
    if vp:
        params += ["-row-mt", "1", "-cpu-used", "4"]
    else:
        params += [
            "-preset",
            "ultrafast"
            if preview or config.quality == "Draft"
            else "veryfast"
            if config.quality == "Balanced"
            else "medium",
            "-movflags",
            "+faststart",
        ]
    if config.codec == "HEVC":
        params += ["-x265-params", "pools=2:frame-threads=2", "-tag:v", "hvc1"]
    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        Path(tmp, "style.ass").write_text(ass(e, (W, H), total, free), encoding="utf-8")
        shutil.copytree(Path(__file__).resolve().parent / "fonts", Path(tmp, "fonts"))
        if e.style.fontFile:
            shutil.copy(
                get_asset(user, e.style.fontFile, ["font"]),
                Path(tmp, "fonts/custom.ttf"),
            )
        Path(tmp, "filters.txt").write_text(";".join(graph))
        args += [
            "-/filter_complex",
            "filters.txt",
            "-map",
            "[out]",
            "-map",
            "[audio]",
            "-r",
            fps,
            "-fps_mode",
            "cfr",
            "-c:a",
            "libopus" if vp else "aac",
            "-threads",
            THREADS,
            "-t",
            total,
        ]
        if env("NVENC") == "1" and not vp:
            try:
                run(
                    args
                    + [
                        "-c:v",
                        "h264_nvenc" if config.codec == "H264" else "hevc_nvenc",
                        "-b:v",
                        f"{config.bitrate or 12}M",
                        dst,
                    ],
                    total,
                    report,
                    tmp,
                )
                return
            except RuntimeError:
                pass
        run(args + ["-c:v", encoder, *params, dst], total, report, tmp)


def mix(label, idx, e, total):
    result = f"[{idx}:a]atrim=duration={total},asetpts=PTS-STARTPTS,volume={e.musicVolume}[music];"
    if e.duck:
        return (
            result
            + f"[{label}]asplit[voc][key];[music][key]sidechaincompress=threshold=0.025:ratio=8[bed];[voc][bed]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[audio]"
        )
    return (
        result
        + f"[{label}][music]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[audio]"
    )
