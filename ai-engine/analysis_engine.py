"""Deterministic audiovisual ranking and time-aligned speech for local clips."""

import math, os, re, wave
from collections import Counter
from functools import lru_cache
import numpy as np
import cv2

cv2.setNumThreads(1)


@lru_cache(maxsize=1)
def whisper():
    from faster_whisper import WhisperModel

    device = os.getenv("WHISPER_DEVICE", "cpu")
    return WhisperModel(
        os.getenv("WHISPER_MODEL", "tiny"),
        device=device,
        compute_type="float16" if device == "cuda" else "int8",
        cpu_threads=int(os.getenv("THREADS", "4")),
        local_files_only=os.getenv("OFFLINE") == "1",
    )


def speech(path, lang, duration, report):
    if lang == "off" or not path.exists():
        return (
            [],
            "off",
            "Speech recognition disabled" if path.exists() else "No audio track",
        )
    try:
        result = []
        detected = None if lang == "auto" else lang
        model = whisper()
        with wave.open(str(path)) as wav:
            while wav.tell() < wav.getnframes():
                offset = wav.tell() / 16000
                samples = (
                    np.frombuffer(wav.readframes(16000 * 600), "<i2").astype(np.float32)
                    / 32768
                )
                stream, info = model.transcribe(
                    samples,
                    language=detected,
                    word_timestamps=True,
                    vad_filter=True,
                    beam_size=3,
                    condition_on_previous_text=False,
                )
                detected = info.language
                for seg in stream:
                    buf = []
                    for w in seg.words or []:
                        if w.end <= w.start:
                            continue
                        buf.append(
                            [
                                round(w.start + offset, 3),
                                round(w.end + offset, 3),
                                w.word.strip(),
                            ]
                        )
                        if (
                            len(buf) >= 6
                            or w.word.endswith((".", "!", "?", ",", "।", "؟"))
                            or buf[-1][1] - buf[0][0] > 2.6
                        ):
                            result.append(cue(buf))
                            buf = []
                    if buf:
                        result.append(cue(buf))
                    report(min((offset + seg.end) / duration, 1))
        return result, detected or "unknown", "Faster-Whisper"
    except Exception as exc:
        return (
            [],
            "unknown",
            "Speech unavailable ("
            + type(exc).__name__
            + "). Check the model cache and retry or add captions manually.",
        )


def cue(buf):
    return dict(a=buf[0][0], b=buf[-1][1], text=" ".join(w[2] for w in buf), words=buf)


def audio(path, duration):
    energy = []
    if path.exists():
        with wave.open(str(path)) as f:
            while b := f.readframes(1600):
                x = np.frombuffer(b, "<i2").astype(float) / 32768
                energy.append(float(np.sqrt(np.mean(x * x))))
    if not energy:
        return [], [], []
    e = np.array(energy)
    onsets = np.maximum(0, np.diff(e, prepend=0))
    peaks = np.where(
        (onsets > np.percentile(onsets, 89))
        & (onsets >= np.roll(onsets, 1))
        & (onsets > np.roll(onsets, -1))
    )[0]
    beats = []
    for p in peaks:
        if not beats or p * 0.1 - beats[-1] > 0.32:
            beats.append(round(p * 0.1, 2))
    e = np.minimum(1, e / max(0.005, np.percentile(e, 97)))
    silent = (e < 0.045).astype(int)
    gaps = [
        [round(i / 10 + 0.12, 3), round(j / 10 - 0.12, 3)]
        for i, j in np.where(np.diff(np.r_[0, silent, 0]))[0].reshape(-1, 2)
        if j - i >= 7
    ]
    return e.round(3).tolist(), gaps, beats


def vision(proxy, duration, energy, report):
    """Track face centres. Lip-region frame change weighted by audio is a speaker heuristic."""
    det = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )
    hog = cv2.HOGDescriptor()
    hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
    capture = cv2.VideoCapture(str(proxy))
    fps = max(1, capture.get(cv2.CAP_PROP_FPS))
    interval = max(0.4, duration / 5000)
    step = max(1, round(fps * interval))
    events = []
    prev = None
    center = np.array([0.5, 0.5])
    previous_hist = None
    last_person = None
    i = 0
    try:
        while capture.grab():
            n = i
            i += 1
            if n % step:
                continue
            ok, f = capture.retrieve()
            if not ok:
                break
            t = n / fps
            h, w = f.shape[:2]
            scale = 384 / max(h, w)
            w, h = round(w * scale), round(h * scale)
            g = cv2.cvtColor(cv2.resize(f, (w, h)), cv2.COLOR_BGR2GRAY)
            hist = cv2.calcHist([g], [0], None, [32], [0, 256]) / (w * h)
            delta = cv2.absdiff(g, prev) if prev is not None else g * 0
            cut = (
                cv2.compareHist(hist, previous_hist, cv2.HISTCMP_BHATTACHARYYA)
                if prev is not None
                else 0
            )
            motion = min(1, float(np.mean(delta)) / 43)
            quality = 0.65 * min(
                1, cv2.Laplacian(g, cv2.CV_32F).var() / 450
            ) + 0.35 * min(1, g.std() / 52)
            faces = (
                det.detectMultiScale(g, 1.12, 5, minSize=(22, 22))
                if not det.empty()
                else []
            )
            level = energy[min(len(energy) - 1, int(t * 10))] if energy else 0

            def speaker(rect):
                x, y, a, b = rect
                lip = delta[
                    y + int(0.6 * b) : y + int(0.9 * b), x + a // 4 : x + 3 * a // 4
                ].mean()
                score = (
                    a / w
                    + min(1, lip / 40) * level * 0.55
                    - 0.25 * abs((x + a / 2) / w - center[0])
                )
                return score

            mode = "center"
            target = np.array([0.5, 0.5])
            if len(faces):
                x, y, a, b = max(faces, key=speaker)
                target = np.array([(x + a / 2) / w, (y + b * 0.78) / h])
                mode = "face"
                last_person = None
            else:
                if len(events) % 4 == 0 and w >= 80 and h >= 140:
                    people, _ = hog.detectMultiScale(g, winStride=(8, 8), scale=1.15)
                    last_person = (
                        max(people, key=lambda r: r[2] * r[3]) if len(people) else None
                    )
                if last_person is not None:
                    x, y, a, b = last_person
                    target = np.array([(x + a / 2) / w, (y + b * 0.45) / h])
                    mode = "person"
                elif 0.015 < motion < 0.85:
                    _, mask = cv2.threshold(delta, 22, 255, cv2.THRESH_BINARY)
                    blobs, _ = cv2.findContours(
                        cv2.dilate(mask, np.ones((5, 5), np.uint8)),
                        cv2.RETR_EXTERNAL,
                        cv2.CHAIN_APPROX_SIMPLE,
                    )
                    if blobs:
                        x, y, a, b = cv2.boundingRect(max(blobs, key=cv2.contourArea))
                        if a * b > 0.012 * w * h:
                            target = np.array([(x + a / 2) / w, (y + b / 2) / h])
                            mode = "motion"
            alpha = (
                1 if not events or cut > 0.38 else 0.32 if mode != "center" else 0.07
            )
            center = (1 - alpha) * center + alpha * target
            events.append(
                dict(
                    t=round(t, 3),
                    x=round(float(center[0]) * 100, 2),
                    y=round(float(center[1]) * 100, 2),
                    cut=round(cut, 3),
                    motion=round(motion, 3),
                    quality=round(float(quality), 3),
                    mode=mode,
                    faces=len(faces),
                )
            )
            if len(events) % 5 == 0:
                report(min(1, t / duration))
            prev = g
            previous_hist = hist
    finally:
        capture.release()
    if not events:
        raise ValueError("No decodable frames")
    return events


STOP = set(
    "what your this does they have that from with there about then will would could when like some into very them their just which where make people because take have best after time really were than more only going know right think".split()
)


def tokens(s):
    return [
        v for v in re.findall(r"[^\W_]+", s.lower()) if len(v) > 3 and v not in STOP
    ]


def content(title, lines, category, variant=0, platform="Instagram"):
    raw = " ".join(c["text"] for c in lines)
    words = Counter(tokens(raw or title))
    topic = " ".join(w for w, _ in words.most_common(3))
    first = (re.split(r"(?<=[?!.।])\s+", raw)[0][:85] or title[:85]).strip()
    headline = [first, title[:85], topic.title() or first][variant % 3]
    tags = list(
        dict.fromkeys(
            [w for w, _ in words.most_common(5)]
            + ([category] if category != "Auto" else [])
        )
    )
    cta = {
        "YouTube": "Subscribe for the next chapter.",
        "Facebook": "Share this with someone who would enjoy it.",
        "Instagram": "Save this reel for later.",
    }[platform]
    from writer import suggest

    return suggest(
        dict(
            title=headline,
            caption=headline + " " + cta,
            hashtags=" ".join("#" + re.sub(r"\W", "", w) for w in tags),
            description=raw[:450] or title,
            hook=(
                first
                if "?" in first
                else "What stands out about " + (topic or title) + "?"
            ),
            cta=cta,
            alternative=topic.title() or title,
            thumbnail=" ".join(headline.split()[:5]),
        ),
        lines,
        platform,
        variant,
    )


def rank(duration, opt, events, energy, cues, gaps, beats, semantic=None):
    """Rank irregular windows constrained by phrases, silences and scene boundaries."""
    target = (
        duration
        if opt.full
        else min(duration, opt.duration or max(8, min(40, duration / 3)))
    )
    starts = {0.0}
    ends = {duration}
    sentence_ends = {duration}
    spoken_starts = {0.0}
    for ev in events:
        if ev["cut"] > 0.26 or ev["motion"] > 0.65:
            starts.add(ev["t"])
            ends.add(ev["t"])
    for a, b in gaps:
        starts.add(b)
        ends.add(a)
    for i, c in enumerate(cues):
        if (
            not i
            or cues[i - 1]["text"].endswith((".", "!", "?", "।", "؟"))
            or c["a"] - cues[i - 1]["b"] > 0.42
        ):
            start = max(0, c["a"] - 0.15, cues[i - 1]["b"] if i else 0)
            starts.add(start)
            spoken_starts.add(start)
        following = cues[i + 1]["a"] if i + 1 < len(cues) else duration
        stop = min(duration, c["b"] + 0.12, max(c["b"], following))
        if c["text"].endswith((".", "!", "?", "।", "؟")) or following - c["b"] > 0.42:
            sentence_ends.add(stop)
        ends.add(stop)
    if not opt.full and len(starts) < duration / target:
        starts.update(max(0, t - 0.35) for t in beats[:: max(1, int(target / 3))])
        starts.update(e["t"] for e in events[:: max(1, int(target / 1.5))])
    if opt.full or target >= duration * 0.94:
        starts = {0.0}
    category = opt.category
    action = category in ["Gaming", "Travel", "Sports", "Entertainment"]
    if len(starts) > 3500:
        starts = sorted(starts)[:: math.ceil(len(starts) / 3500)]
    windows = []
    all_tokens = Counter(tokens(" ".join(c["text"] for c in cues)))
    import bisect

    sentences = sorted(sentence_ends)
    ends = sorted(ends)
    ct = [c["b"] for c in cues]
    vt = [v["t"] for v in events]
    for a in sorted(starts):
        if duration - a < target * 0.55 and a > 0:
            continue
        idx = bisect.bisect_left(ends, a + target)
        choices = [
            v
            for v in ends[max(0, idx - 2) : idx + 2]
            if target * 0.72 <= v - a <= target * 1.25
        ]
        # Prefer a completed thought even when a caption group is closer to the requested length.
        completed = sentences[
            bisect.bisect_left(sentences, a + target * 0.68) : bisect.bisect_right(
                sentences, a + target * 1.28
            )
        ]
        choices = completed or choices
        b = (
            duration
            if opt.full or target >= duration * 0.94
            else min(choices, key=lambda v: abs(v - a - target))
            if choices
            else min(duration, a + target)
        )
        cut = (
            events[max(0, bisect.bisect_left(vt, a) - 1) : bisect.bisect_right(vt, b)]
            or events[:1]
        )
        lines = [
            c
            for c in cues[bisect.bisect_right(ct, a) : bisect.bisect_right(ct, b) + 1]
            if c["a"] < b
        ]
        raw = " ".join(c["text"] for c in lines)
        text = tokens(raw)
        info = min(
            1,
            sum(1 / math.sqrt(all_tokens[v]) for v in set(text))
            / max(2, (b - a) * 0.52),
        )
        e = energy[int(a * 10) : int(b * 10)]
        level = min(1, (np.mean(e) + np.std(e)) if e else 0)
        visual = np.mean([p["motion"] for p in cut])
        quality = np.mean([p["quality"] for p in cut])
        face = np.mean([int(p["faces"] > 0) for p in cut])
        scenes = min(1, sum(p["cut"] > 0.32 for p in cut) / max(1, (b - a) / 5))
        hook = min(
            1,
            0.45
            * bool(
                re.search(
                    r"\?|!|why|how|secret|imagine|কেন|কীভাবে|क्यों|कैसे|¿|؟", raw[:110], re.I
                )
            )
            + 0.24 * info
            + 0.23 * level
            + 0.29 * max(v["motion"] for v in cut[:4])
            + 0.12 * face,
        )
        weights = {
            "Opening question or early energy": hook,
            "Vocal or musical energy": level,
            "Visual activity": visual,
            "Topic density": info,
            "Scene changes": scenes,
            "On-camera presence": face,
        }
        score = (
            0.24 * hook
            + 0.16 * level
            + 0.21 * quality
            + (0.24 if action else 0.10) * visual
            + (0.05 if action else 0.19) * info
            + 0.06 * scenes
            + 0.04 * face
        )
        if semantic and lines:
            from semantics import feature

            pos = bisect.bisect_right(ct, a)
            focus, label = feature(semantic, pos, pos + len(lines))
            score = 0.80 * score + 0.20 * focus
            if label:
                weights[label] = focus
        if lines and not opt.full:
            if a not in spoken_starts and lines[0]["a"] < a + 0.05:
                score *= 0.77
            if b not in sentence_ends and lines[-1]["b"] > b - 0.16:
                score *= 0.87
        best = max(
            cut,
            key=lambda v: (
                v["quality"]
                + 0.18 * bool(v["faces"])
                - 0.15 * v["motion"]
                - 0.16 * (v["t"] < a)
            ),
        )
        reason = (
            " • ".join(
                k
                for k in sorted(weights, key=weights.get, reverse=True)[:2]
                if weights[k] > 0.05
            )
            or "Best available frame quality"
        )
        windows.append(
            dict(
                a=round(a, 3),
                b=round(b, 3),
                score=round(score * 100),
                hook=round(100 * hook),
                quality=round(100 * quality),
                why=reason,
                poster=max(a, best["t"]),
                suggestion="Cut on action"
                if visual > 0.3 or scenes > 0.45
                else "Soft fade",
                music="Rhythmic" if visual > 0.3 else "Ambient",
            )
        )
    wanted = opt.count or max(1, min(10, round(duration / target)))
    picked = []
    for item in sorted(windows, key=lambda x: -x["score"]):
        if all(
            min(item["b"], p["b"]) - max(item["a"], p["a"]) < target * 0.21
            for p in picked
        ):
            picked.append(item)
        if len(picked) >= wanted:
            break
    return picked


def parts(a, b, gaps, cues, opt):
    discard = list(gaps) if opt.silence else []
    if opt.fillers:
        discard.extend(
            (s, e)
            for c in cues
            for s, e, w in c["words"]
            if w.lower().strip("?!,. ")
            in ["um", "umm", "uh", "ah", "erm", "hmm", "উম", "अं"]
        )
    out = []
    start = a
    for x, y in sorted(discard):
        if y <= start or x >= b:
            continue
        if x - start >= 0.15:
            out.append(dict(a=start, b=x))
        start = max(start, y)
        if len(out) >= 110:
            break
    if b - start >= 0.15:
        out.append(dict(a=start, b=b))
    return out if out and sum(i["b"] - i["a"] for i in out) > 0.4 else [dict(a=a, b=b)]
