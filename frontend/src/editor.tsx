import React, { useState, useRef, useEffect, useMemo } from "react";
import {
  ctx,
  api,
  post,
  go,
  useData,
  Load,
  Field,
  Select,
  Toggle,
  Slider,
  Styles,
  Ratio,
  templates,
  Asset,
  stamp,
  Icon,
  langs,
  Modal,
  active,
} from "./shared";
import { ExportDialog } from "./studio";
import {
  Captions,
  Scissors,
  Scan,
  Text,
  Image,
  Music,
  Layers,
  Palette,
  SlidersHorizontal,
  Sparkles,
  Undo2,
  Redo2,
  Trash2,
  Plus,
  ArrowLeft,
  ArrowRight,
  Pause,
  Play,
  Maximize,
  Focus,
  Diamond,
  Film,
  Download,
  Copy,
  RefreshCw,
  ZoomIn,
  ZoomOut,
  Check,
  Clapperboard,
  Volume2,
  Type,
  RotateCw,
  MousePointer2,
  Eye,
} from "lucide-react";
const tabs: any[] = [
  ["trim", "Clips", Scissors],
  ["reframe", "Frame", Scan],
  ["captions", "Captions", Captions],
  ["text", "Text", Type],
  ["image", "Assets", Layers],
  ["audio", "Audio", Music],
  ["effects", "Effects", SlidersHorizontal],
  ["social", "Social", Sparkles],
];
const dur = (e) => e.parts.reduce((a, p) => a + (p.b - p.a) / e.speed, 0);
const src = (s, v) => s.assets.find((a) => a.id === v)?.url;
export function Editor({ id, tab }: any) {
  const { data, error } = useData("clips/" + id);
  return data ? (
    <Workspace c={data} tab={tab || "trim"} />
  ) : (
    <Load error={error} />
  );
}
function Workspace({ c, tab }: any) {
  const { state, cfg, refresh, toast } = ctx();
  const [e, set] = useState<any>(c.edit);
  const past = useRef<any[]>([]),
    future = useRef<any[]>([]),
    rev = useRef(e.revision),
    last = useRef(e),
    pending = useRef(Promise.resolve()),
    current = useRef(e);
  const [status, mark] = useState("Saved"),
    [exp, show] = useState(false),
    [view, choose] = useState(tab),
    [playing, play] = useState(false),
    [t, time] = useState(0),
    [index, pick] = useState(0),
    [safe, guides] = useState(false),
    [z, magnify] = useState(1),
    [platform, platformSet] = useState("Instagram"),
    [variant, vary] = useState(0),
    [preview, setPreview] = useState(""),
    [translated, trans] = useState("en");
  const video = useRef<HTMLVideoElement>(null),
    screen = useRef<HTMLDivElement>(null),
    audio = useRef<HTMLAudioElement>(null);
  const total = dur(e),
    p = e.parts[Math.min(index, e.parts.length - 1)],
    vsrc = p.source ? src(state, p.source) : c.proxy;
  const base = e.parts
    .slice(0, index)
    .reduce((a, b) => a + (b.b - b.a) / e.speed, 0);
  const now = Math.max(p.a, Math.min(p.b, p.a + (t - base) * e.speed));
  const cue = e.cues.find(
    (r) => r.a <= now && r.b > now && (r.source || "") === p.source,
  );
  const title = e.title,
    style = e.style;
  const update = (obj, group = false) => {
    if (!group || !past.current.length)
      past.current = [...past.current.slice(-69), current.current];
    future.current = [];
    const next = { ...current.current, ...obj };
    current.current = next;
    set(next);
    mark("Unsaved");
  };
  const undo = (back = true) => {
    const [from, to] = back ? [past, future] : [future, past];
    if (!from.current.length) return;
    to.current.push(e);
    const n = from.current.pop();
    set(n);
    current.current = n;
    pick(0);
    time(0);
  };
  const save = () => {
    const en = current.current;
    pending.current = pending.current
      .catch(() => {})
      .then(async () => {
        if (en === last.current) return;
        mark("Saving…");
        try {
          const r = await api("clips/" + c.id, "PUT", {
            ...en,
            revision: rev.current,
          });
          rev.current = r.revision;
          last.current = en;
          mark("Saved");
        } catch (ex) {
          mark("Save failed");
          throw ex;
        }
      });
    return pending.current;
  };
  useEffect(() => {
    const timer = setTimeout(
      () => save().catch((err) => toast(err.message)),
      700,
    );
    return () => clearTimeout(timer);
  }, [e]);
  useEffect(() => {
    const warn = (ev) => {
      if (current.current !== last.current) {
        ev.preventDefault();
        ev.returnValue = true;
      }
    };
    window.addEventListener("beforeunload", warn);
    return () => {
      window.removeEventListener("beforeunload", warn);
      save().catch((err) => toast(err.message));
    };
  }, []);
  const seek = (sec, force = -1) => {
    let b = 0;
    sec = Math.max(0, Math.min(total, sec));
    let i = 0;
    for (; i < e.parts.length - 1; i++) {
      const d = (e.parts[i].b - e.parts[i].a) / e.speed;
      if (i === force || (force < 0 && b + d > sec)) break;
      b += d;
    }
    if (force >= 0) sec = b;
    pick(i);
    time(sec);
    if (video.current)
      video.current.currentTime = e.parts[i].a + (sec - b) * e.speed;
    if (audio.current && audio.current.duration)
      audio.current.currentTime = sec % audio.current.duration;
  };
  const sync = () => {
    const v = video.current;
    if (!v) return;
    v.playbackRate = e.speed;
    v.volume = Math.min(1, e.volume);
    if (playing) v.play().catch(() => play(false));
    else v.pause();
    if (audio.current) {
      audio.current.volume = Math.min(1, e.musicVolume);
      if (playing) audio.current.play().catch(() => {});
      else audio.current.pause();
    }
  };
  useEffect(() => {
    sync();
  }, [playing, e.volume, e.speed, e.music, e.musicVolume, index]);
  useEffect(() => {
    if (video.current) video.current.currentTime = p.a;
    time(base);
  }, [p.a, index, vsrc]);
  useEffect(() => {
    if (!playing) return;
    let frame = 0;
    const tick = () => {
      let v = video.current;
      if (v && !v.seeking) {
        if (v.currentTime >= p.b - 0.025 || v.ended) {
          if (index + 1 < e.parts.length) seek(0, index + 1);
          else {
            play(false);
            seek(0);
            return;
          }
        } else time(base + (v.currentTime - p.a) / e.speed);
      }
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [playing, index, e]);
  const change = (k, v) => update({ [k]: v });
  const setStyle = (obj) => change("style", { ...style, ...obj });
  const parts = (items, i = 0) => {
    change("parts", items);
    pick(i);
    play(false);
    if (video.current) video.current.currentTime = items[i].a;
    time(items.slice(0, i).reduce((a, x) => a + (x.b - x.a) / e.speed, 0));
  };
  const split = () => {
    if (now - p.a < 0.06 || p.b - now < 0.06)
      return toast("Move the playhead inside the section first.");
    parts(
      e.parts.flatMap((r, i) =>
        i === index
          ? [
              { ...p, b: now },
              { ...p, a: now },
            ]
          : [r],
      ),
      index + 1,
    );
  };
  const remove = () => {
    if (e.parts.length > 1) parts(e.parts.filter((_, i) => i !== index));
  };
  const move = (delta) => {
    let next = [...e.parts];
    let to = index + delta;
    if (to < 0 || to >= next.length) return;
    [next[to], next[index]] = [p, next[to]];
    parts(next, to);
  };
  const append = async (id, atEnd = true) => {
    if (!id) return;
    const v = document.createElement("video");
    v.src = src(state, id);
    await new Promise((ok, err) => {
      v.onloadedmetadata = ok;
      v.onerror = () =>
        err(Error("Use a browser-compatible MP4 or WebM for inserts."));
    });
    const a = { a: 0, b: v.duration, source: id };
    const items = [...e.parts];
    items.splice(atEnd ? items.length : index, 0, a);
    parts(items, atEnd ? items.length - 1 : index);
  };
  const trim = (key, n) => {
    if (
      (key === "a" && (n < 0 || n > p.b - 0.05)) ||
      (key === "b" &&
        (n < p.a + 0.05 ||
          n > (p.source ? video.current.duration : c.metadata.duration)))
    )
      return;
    parts(
      e.parts.map((r, i) => (i === index ? { ...p, [key]: n } : r)),
      index,
    );
  };
  useEffect(() => {
    const key = (ev) => {
      if (
        /INPUT|TEXTAREA|SELECT/.test(ev.target.tagName) ||
        document.querySelector("dialog[open]")
      )
        return;
      if (ev.code === "Space") {
        ev.preventDefault();
        play(!playing);
      }
      if (ev.key === "s" && !ev.ctrlKey) split();
      if (ev.key === "Delete") remove();
      if (ev.key === "ArrowRight") seek(t + 1 / 24);
      if (ev.key === "ArrowLeft") seek(t - 1 / 24);
      if ((ev.ctrlKey || ev.metaKey) && ev.key === "z") {
        ev.preventDefault();
        undo(!ev.shiftKey);
      }
      if ((ev.ctrlKey || ev.metaKey) && ev.key === "s") {
        ev.preventDefault();
        save();
      }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  });
  const field = (k, l, opts) => (
    <Select label={l} options={opts} value={e[k]} on={(v) => change(k, v)} />
  );
  const toggle = (k, l) => (
    <Toggle label={l} value={e[k]} on={(v) => change(k, v)} />
  );
  const slide = (k, l, min = 0, max = 100, step = 1) => (
    <Slider
      label={l}
      min={min}
      max={max}
      step={step}
      value={e[k]}
      on={(v) => change(k, v)}
    />
  );
  const number = (l, v, on) => (
    <Field label={l}>
      <input
        type="number"
        min={0}
        step=".05"
        value={+v.toFixed(3)}
        onChange={(ev) => on(+ev.target.value)}
      />
    </Field>
  );
  const color = (l, v, on) => (
    <Field label={l}>
      <input type="color" value={v} onChange={(ev) => on(ev.target.value)} />
    </Field>
  );
  const sub = (i, obj) =>
    change(
      "cues",
      e.cues.map((q, j) => (j === i ? { ...q, ...obj, words: [] } : q)),
    );
  const tracked = c.stats.events.reduce(
    (a, r) => (r.t <= now ? r : a),
    c.stats.events[0],
  );
  const focus =
    e.keys.filter((key) => key.t <= t).at(-1) ||
    (e.layout === "track" ? tracked : e);
  const aspect = e.ratio.split(":").map(Number);
  const scaleX = c.metadata.width / c.metadata.height / (aspect[0] / aspect[1]);
  const follow = (v, k) =>
    k <= 1.001 ? 50 : Math.min(100, Math.max(0, (v * k - 50) / (k - 1)));
  const ox =
    e.layout === "track" || e.keys.length ? follow(focus.x, scaleX) : focus.x;
  const oy =
    e.layout === "track" || e.keys.length
      ? follow(focus.y, 1 / scaleX)
      : focus.y;
  const [w, h] = e.ratio.split(":").map(Number);
  const len = Math.max(1, total);
  const tryPreview = async () => {
    play(false);
    await save();
    const r = await post("clips/" + c.id + "/preview");
    setPreview(r.job);
    await refresh();
  };
  const j = state.jobs.find((r) => r.id === preview);
  const percent = (v) => (v / total) * 100 + "%";
  const cutGaps = (gaps) => {
    let list = [...e.parts];
    for (const [a, b] of gaps)
      list = list.flatMap((r) =>
        r.source || a >= r.b || b <= r.a
          ? [r]
          : [
              ...(a - r.a > 0.1 ? [{ ...r, b: a }] : []),
              ...(r.b - b > 0.1 ? [{ ...r, a: b }] : []),
            ],
      );
    if (list.length && list.length <= 120) parts(list);
    else toast("Select a shorter region or add cuts manually.");
  };
  const fillers = c.transcript
    .flatMap((c) => c.words)
    .filter((w) => /^(um+|uh|erm|ah|hmm|উম|अं)[,.!?]?$/i.test(w[2]));
  const waveform = useMemo(
    () =>
      Array.from({ length: 230 }, (_, i) => {
        let s = (i * total) / 230;
        for (const a of e.parts) {
          const d = (a.b - a.a) / e.speed;
          if (s <= d)
            return a.source
              ? 0
              : c.stats.waveform[Math.floor((a.a + s * e.speed) * 10)] || 0;
          s -= d;
        }
        return 0;
      }),
    [e.parts, e.speed],
  );
  return (
    <div className="editor">
      <div className="row between wrap toolbar">
        <div className="row">
          <Icon
            i={ArrowLeft}
            label="Back to reels"
            onClick={async () => {
              await save();
              go("project/" + c.pid);
            }}
          />
          <input
            aria-label="Reel title"
            className="rename"
            value={title}
            onChange={(ev) => change("title", ev.target.value)}
          />
          <small>{status}</small>
        </div>
        <div className="row">
          <Icon
            i={Undo2}
            label="Undo"
            disabled={!past.current.length}
            onClick={() => undo()}
          />
          <Icon
            i={Redo2}
            label="Redo"
            disabled={!future.current.length}
            onClick={() => undo(false)}
          />
          <button onClick={tryPreview}>
            <Eye />
            Proof
          </button>
          <button
            className="primary"
            onClick={async () => {
              await save();
              show(true);
            }}
          >
            <Download />
            Export
          </button>
        </div>
      </div>
      <div className="editGrid">
        <div className="tabs">
          {tabs.map(([key, l, I]: any) => (
            <button
              key={key}
              className={view === key ? "selected" : ""}
              onClick={() => choose(key)}
            >
              <I />
              {l}
            </button>
          ))}
        </div>
        <div className="monitor">
          <div
            className="stage"
            ref={screen}
            style={{
              aspectRatio: w / h || 0.5625,
              width:
                "min(100%, " +
                Math.min(innerHeight * 0.46, 490) * (w / h || 0.5625) +
                "px)",
            }}
          >
            <video
              ref={video}
              src={vsrc}
              playsInline
              onLoadedMetadata={() => {
                video.current.currentTime = now;
                sync();
              }}
              style={{
                objectFit: e.layout === "blur" ? "contain" : "cover",
                objectPosition: ox + "% " + oy + "%",
                transform: "rotate(" + e.rotate + "deg) scale(" + e.zoom + ")",
                filter:
                  "brightness(" +
                  (1 + e.brightness) +
                  ") contrast(" +
                  e.contrast +
                  ") saturate(" +
                  e.saturation +
                  ")",
              }}
            />
            {e.music && <audio loop ref={audio} src={src(state, e.music)} />}
            {safe && <div className="guides" />}
            {e.logo && (
              <img
                className="stageLogo"
                src={src(state, e.logo)}
                style={{
                  left: e.logoX + "%",
                  top: e.logoY + "%",
                  width: e.logoSize + "%",
                  transform: "translate(-" + e.logoX + "%,-" + e.logoY + "%)",
                }}
              />
            )}
            {e.overlay && t >= e.textFrom && (!e.textTo || t <= e.textTo) && (
              <b
                className="overlay"
                style={{
                  color: e.textColor,
                  left: e.textX + "%",
                  top: e.textY + "%",
                  fontSize: 7 * Math.min(1, h / w) + "cqw",
                }}
              >
                {e.overlay}
              </b>
            )}
            {cue && e.captions && (
              <b
                className={
                  "overlay movable " + (style.animation === "pop" ? "pop" : "")
                }
                key={cue.a}
                onPointerDown={(ev) =>
                  ev.currentTarget.setPointerCapture(ev.pointerId)
                }
                onPointerMove={(ev) => {
                  if (!ev.currentTarget.hasPointerCapture(ev.pointerId)) return;
                  const r = screen.current.getBoundingClientRect();
                  const clamp = (n) => Math.max(0, Math.min(100, n));
                  update(
                    {
                      style: {
                        ...style,
                        x: clamp((100 * (ev.clientX - r.left)) / r.width),
                        y: clamp((100 * (ev.clientY - r.top)) / r.height),
                      },
                    },
                    true,
                  );
                }}
                style={{
                  fontSize: (style.size / 10.8) * Math.min(1, h / w) + "cqw",
                  fontFamily: style.font,
                  color: style.color,
                  background: style.box ? style.bg : "transparent",
                  left: style.x + "%",
                  top: style.y + "%",
                  textTransform: style.upper ? "uppercase" : "none",
                  WebkitTextStroke: style.outline / 14 + "cqw black",
                  paintOrder: "stroke fill",
                }}
              >
                {cue.words?.length &&
                ["words", "karaoke"].includes(style.animation)
                  ? cue.words.map(([a, b, word], i) =>
                      style.animation === "words" &&
                      (now < a || now >= b) ? null : (
                        <span
                          key={i}
                          style={{
                            color: now >= a ? style.accent : style.color,
                          }}
                        >
                          {word}{" "}
                        </span>
                      ),
                    )
                  : cue.text}
              </b>
            )}
          </div>
          <div className="row center">
            <Icon
              i={playing ? Pause : Play}
              label={playing ? "Pause" : "Play"}
              onClick={() => play(!playing)}
            />
            <span className="time">
              {stamp(t, true)} / {stamp(total, true)}
            </span>
            <Icon i={Focus} label="Safe guides" onClick={() => guides(!safe)} />
            <Icon
              i={Maximize}
              label="Full screen"
              onClick={() => screen.current.requestFullscreen()}
            />
          </div>
          <small>Proxy preview · Use Proof to render all effects</small>
        </div>
        <div className="properties stack">
          <h3>{tabs.find((v) => v[0] === view)?.[1]} settings</h3>
          {view === "trim" && (
            <>
              <small>
                Section {index + 1} of {e.parts.length} · source seconds
              </small>
              <div className="two">
                {number("Start", p.a, (n) => trim("a", n))}
                {number("End", p.b, (n) => trim("b", n))}
              </div>
              <div className="row">
                <button onClick={() => trim("a", now)}>Set in</button>
                <button onClick={() => trim("b", now)}>Set out</button>
              </div>
              <button
                onClick={() => {
                  parts([{ a: c.info.a, b: c.info.b, source: "" }]);
                }}
              >
                Restore original selection
              </button>
              {slide("speed", "Playback speed", 0.5, 2, 0.05)}
              <button onClick={() => cutGaps(c.stats.gaps)}>
                Remove pauses · {c.stats.gaps.length}
              </button>
              <button
                onClick={() => cutGaps(fillers)}
                disabled={!fillers.length}
              >
                Cut fillers · {fillers.length}
              </button>
              <Asset
                label="Append and merge video"
                kind="video"
                value=""
                on={(v) => append(v)}
              />
              <button
                onClick={() => {
                  parts([{ a: 0, b: c.metadata.duration, source: "" }]);
                  change("cues", c.transcript);
                }}
              >
                Use full source and transcript
              </button>
            </>
          )}
          {view === "reframe" && (
            <>
              <Ratio value={e.ratio} on={(v) => change("ratio", v)} />
              {field("layout", "Layout", {
                track: "Follow subject",
                manual: "Manual crop",
                blur: "Blurred background",
                split: "Podcast split",
                gaming: "Gaming facecam",
              })}
              {slide("zoom", "Scale", 1, 3, 0.05)}
              {slide("x", "Manual horizontal")}
              {slide("y", "Manual vertical")}
              <button onClick={() => change("rotate", (e.rotate + 90) % 360)}>
                <RotateCw />
                Rotate · {e.rotate}°
              </button>
              <button
                onClick={() =>
                  change(
                    "keys",
                    [
                      ...e.keys.filter((k) => Math.abs(k.t - t) > 0.01),
                      { x: e.x, y: e.y, t },
                    ].sort((a, b) => a.t - b.t),
                  )
                }
              >
                <Diamond />
                Add crop keyframe
              </button>
              {e.keys.map((k, i) => (
                <div key={i} className="row between">
                  <button onClick={() => seek(k.t)}>
                    {stamp(k.t, true)} · {k.x}, {k.y}
                  </button>
                  <Icon
                    i={Trash2}
                    label="Remove key"
                    onClick={() =>
                      change(
                        "keys",
                        e.keys.filter((_, j) => j !== i),
                      )
                    }
                  />
                </div>
              ))}
            </>
          )}
          {view === "captions" && (
            <>
              {toggle("captions", "Burn in captions")}
              <div className="row">
                {["srt", "vtt"].map((f) => (
                  <button
                    key={f}
                    onClick={async () => {
                      await save();
                      location.href = "/api/clips/" + c.id + "/captions/" + f;
                    }}
                  >
                    <Download />
                    {f.toUpperCase()}
                  </button>
                ))}
              </div>
              <details>
                <summary>Caption styles</summary>
                <Styles
                  value={style.template}
                  on={(v) => setStyle(templates[v])}
                />
                <Select
                  label="Animation"
                  options={["still", "karaoke", "words", "pop"]}
                  value={style.animation}
                  on={(animation) => setStyle({ animation })}
                />
                <Field label="Font family">
                  <input
                    value={style.font}
                    onChange={(ev) => setStyle({ font: ev.target.value })}
                  />
                </Field>
                <Asset
                  label="Font file"
                  kind="font"
                  value={style.fontFile}
                  on={(fontFile) => setStyle({ fontFile })}
                />
                <div className="row">
                  {["color", "accent", "bg"].map((k) => (
                    <React.Fragment key={k}>
                      {color(k, style[k], (v) => setStyle({ [k]: v }))}
                    </React.Fragment>
                  ))}
                </div>
                <Toggle
                  label="Background"
                  value={style.box}
                  on={(box) => setStyle({ box })}
                />
                <Toggle
                  label="Uppercase"
                  value={style.upper}
                  on={(upper) => setStyle({ upper })}
                />
                <Field label="Highlight word in still or pop">
                  <input
                    value={style.keyword}
                    onChange={(ev) => setStyle({ keyword: ev.target.value })}
                  />
                </Field>
                {["size", "x", "y", "outline", "shadow"].map((k) => (
                  <Slider
                    key={k}
                    value={style[k]}
                    min={k === "size" ? 12 : 0}
                    max={{ size: 156, outline: 14, shadow: 12 }[k] || 100}
                    label={k}
                    on={(v) => setStyle({ [k]: v })}
                  />
                ))}
              </details>
              {cfg.translate && (
                <>
                  <Select
                    label="Translate to"
                    options={Object.fromEntries(
                      Object.entries(langs).filter(
                        ([k]) => !["off", "auto"].includes(k),
                      ),
                    )}
                    value={translated}
                    on={trans}
                  />
                  <button
                    onClick={async () => {
                      await save();
                      change(
                        "cues",
                        await post("clips/" + c.id + "/translate", {
                          target: translated,
                        }),
                      );
                    }}
                  >
                    Translate captions
                  </button>
                </>
              )}
              <button onClick={() => change("cues", c.transcript)}>
                Reload source captions
              </button>
              <button
                onClick={() =>
                  change("cues", [
                    ...e.cues,
                    {
                      a: now,
                      b: Math.min(p.b, now + 2),
                      text: "New caption",
                      source: p.source,
                      words: [],
                    },
                  ])
                }
              >
                <Plus />
                Add caption here
              </button>
              {e.cues.map((q, i) => (
                <div key={i} className={"cue " + (q === cue ? "selected" : "")}>
                  <div className="row">
                    {number("Start", q.a, (a) => sub(i, { a }))}
                    {number("End", q.b, (b) => sub(i, { b }))}
                    <Icon
                      i={Trash2}
                      label="Remove caption"
                      onClick={() =>
                        change(
                          "cues",
                          e.cues.filter((_, j) => i !== j),
                        )
                      }
                    />
                  </div>
                  <textarea
                    aria-label={"Caption " + (i + 1)}
                    value={q.text}
                    onChange={(ev) => sub(i, { text: ev.target.value })}
                  />
                </div>
              ))}
            </>
          )}
          {view === "text" && (
            <>
              <Field label="Overlay">
                <textarea
                  value={e.overlay}
                  onChange={(ev) => change("overlay", ev.target.value)}
                />
              </Field>
              <div className="row wrap">
                {["★", "✨", "♥", "☀", "✓", "⚡", "→"].map((s) => (
                  <button
                    key={s}
                    onClick={() => change("overlay", e.overlay + s)}
                  >
                    {s}
                  </button>
                ))}
              </div>
              {color("Text color", e.textColor, (v) => change("textColor", v))}
              {slide("textX", "Horizontal")}
              {slide("textY", "Vertical")}
              {slide("textFrom", "Start", 0, total, 0.05)}
              {slide("textTo", "End · 0 for full", 0, total, 0.05)}
            </>
          )}
          {view === "image" && (
            <>
              <Asset
                label="Logo or image overlay"
                kind="image"
                value={e.logo}
                on={(v) => change("logo", v)}
              />
              {slide("logoSize", "Width %", 3, 90)}
              {slide("logoX", "Horizontal")}
              {slide("logoY", "Vertical")}
              <Asset
                label="Insert video before selection"
                kind="video"
                value=""
                on={(v) => append(v, false)}
              />
              <a href="#/brand">
                Manage brand kits <ArrowRight />
              </a>
              {state.kits.map((k) => (
                <button
                  key={k.id}
                  onClick={() =>
                    update({
                      logo: k.logo,
                      style: k.style,
                      transition: k.transition,
                    })
                  }
                >
                  Apply {k.name}
                </button>
              ))}
            </>
          )}
          {view === "audio" && (
            <>
              {slide("volume", "Clip volume", 0, 4, 0.05)}
              {slide("fade", "Fade in and out", 0, 5, 0.05)}
              {toggle("enhance", "Enhance voice")}
              {toggle("denoise", "Reduce noise")}
              {toggle("normalize", "Normalize loudness")}
              <small>Suggested music · {c.info.music}</small>
              <Asset
                label="Background music"
                kind="music"
                value={e.music}
                on={(v) => change("music", v)}
              />
              {slide("musicVolume", "Music volume", 0, 2, 0.05)}
              {toggle("duck", "Lower music during speech")}
            </>
          )}
          {view === "effects" && (
            <>
              <small>Suggested transition · {c.info.suggestion}</small>
              {field("transition", "Between sections", {
                cut: "Cut",
                fade: "Fade through black",
                white: "Fade through white",
              })}
              {toggle("autoZoom", "Punch in on alternate cuts")}
              {toggle("autoColor", "Auto white balance")}
              {slide("brightness", "Brightness", -0.5, 0.5, 0.01)}
              {slide("contrast", "Contrast", 0.2, 2, 0.01)}
              {slide("saturation", "Saturation", 0, 3, 0.01)}
              <button
                onClick={() =>
                  update({
                    brightness: 0,
                    contrast: 1,
                    saturation: 1,
                    autoColor: false,
                  })
                }
              >
                Reset color
              </button>
            </>
          )}
          {view === "social" && (
            <>
              <Select
                label="Platform"
                on={platformSet}
                value={platform}
                options={["Instagram", "YouTube", "Facebook"]}
              />
              <button
                onClick={async () => {
                  await save();
                  change(
                    "social",
                    await post(
                      "clips/" +
                        c.id +
                        "/copy?platform=" +
                        platform +
                        "&variant=" +
                        (variant + 1),
                    ),
                  );
                  vary(variant + 1);
                }}
              >
                <RefreshCw />
                Regenerate suggestions
              </button>
              {Object.keys(e.social).map((k) => (
                <Field label={k} key={k}>
                  <textarea
                    value={e.social[k]}
                    onChange={(ev) =>
                      change("social", { ...e.social, [k]: ev.target.value })
                    }
                  />
                </Field>
              ))}
              <button
                onClick={async () => {
                  await navigator.clipboard.writeText(
                    Object.values(e.social).join("\n"),
                  );
                  toast("Copied");
                }}
              >
                <Copy />
                Copy all
              </button>
              <button
                onClick={async () => {
                  await save();
                  go("thumbnail/" + c.id);
                }}
              >
                <Image />
                Thumbnail maker
              </button>
            </>
          )}
        </div>
      </div>
      <div className="timeline">
        <div className="row between wrap">
          <div className="row">
            <Icon i={Scissors} label="Split (S)" onClick={split} />
            <Icon
              i={Trash2}
              label="Delete section"
              onClick={remove}
              disabled={e.parts.length < 2}
            />
            <Icon
              i={ArrowLeft}
              label="Move left"
              onClick={() => move(-1)}
              disabled={!index}
            />
            <Icon
              i={ArrowRight}
              label="Move right"
              onClick={() => move(1)}
              disabled={index === e.parts.length - 1}
            />
            <small>
              Section {index + 1}/{e.parts.length}
            </small>
          </div>
          <div className="row">
            <Icon
              i={ZoomOut}
              label="Zoom out"
              onClick={() => magnify(Math.max(1, z - 1))}
            />
            {z}×
            <Icon
              i={ZoomIn}
              label="Zoom in"
              onClick={() => magnify(Math.min(12, z + 1))}
            />
          </div>
        </div>
        <div className="scroll">
          <div
            className="tracks"
            style={{ width: z * 100 + "%" }}
            onPointerDown={(ev) => {
              ev.currentTarget.setPointerCapture(ev.pointerId);
              const r = ev.currentTarget.getBoundingClientRect();
              seek(((ev.clientX - r.left) / r.width) * total);
            }}
            onPointerMove={(ev) => {
              if (ev.currentTarget.hasPointerCapture(ev.pointerId)) {
                const r = ev.currentTarget.getBoundingClientRect();
                seek(((ev.clientX - r.left) / r.width) * total);
              }
            }}
          >
            <div className="row between ruler">
              {Array.from({ length: 8 * z + 1 }, (_, i) => (
                <span key={i}>{stamp((total * i) / (8 * z), total < 10)}</span>
              ))}
            </div>
            <div className="strip">
              {e.parts.map((a, i) => (
                <div
                  className={i === index ? "selected" : ""}
                  style={{ width: percent((a.b - a.a) / e.speed) }}
                  key={i}
                >
                  <Film size={14} /> {a.source ? "Insert" : c.name}
                </div>
              ))}
            </div>
            <div className="wav">
              {waveform.map((n, i) => (
                <i key={i} style={{ height: Math.max(4, n * 100) + "%" }} />
              ))}
            </div>
            <div className="bar subtrack">
              {e.parts.map((r, i) => (
                <div
                  key={i}
                  style={{
                    position: "relative",
                    width: percent((r.b - r.a) / e.speed),
                  }}
                >
                  {e.cues
                    .filter(
                      (q) => q.source === r.source && q.b > r.a && q.a < r.b,
                    )
                    .map((q, n) => (
                      <b
                        key={n}
                        style={{
                          left:
                            Math.max(0, (100 * (q.a - r.a)) / (r.b - r.a)) +
                            "%",
                          width:
                            (100 * (Math.min(r.b, q.b) - Math.max(q.a, r.a))) /
                              (r.b - r.a) +
                            "%",
                        }}
                      >
                        {q.text}
                      </b>
                    ))}
                </div>
              ))}
            </div>
            <div className="bar txttrack">
              {e.overlay && (
                <b
                  style={{
                    left: percent(e.textFrom),
                    width: percent((e.textTo || total) - e.textFrom),
                  }}
                >
                  {e.overlay}
                </b>
              )}
              {e.keys.map((k, i) => (
                <Diamond
                  key={i}
                  size={12}
                  fill="white"
                  style={{ position: "absolute", left: percent(k.t) }}
                />
              ))}
            </div>
            {e.music && (
              <div className="bar musictrack">♫ Background music</div>
            )}
            <div className="playhead" style={{ left: percent(t) }} />
          </div>
        </div>
      </div>
      {exp && (
        <ExportDialog
          clips={[{ ...c, title, ratio: e.ratio, duration: total }]}
          meta={c.metadata}
          close={() => show(false)}
        />
      )}
      {preview && (
        <Modal title="Rendered proof" close={() => setPreview("")}>
          {!j || active(j) ? (
            <>
              <p>{j?.stage || "Queued"}</p>
              <progress value={j?.progress || 0} max={100} />
            </>
          ) : j.state === "done" ? (
            <video
              className="proof"
              controls
              autoPlay
              src={c.preview + "&v=" + preview}
            />
          ) : (
            <p>{j.error || j.state}</p>
          )}
        </Modal>
      )}
    </div>
  );
}
