import React, { useRef, useState, useEffect } from "react";
import {
  Sparkles,
  ArrowRight,
  CloudUpload,
  Upload,
  Link2,
  Film,
  Scissors,
  Image as ImageIcon,
  Captions,
  Scan,
  Plus,
  ChevronRight,
  ChevronDown,
  Play,
  Folder,
  Trash2,
  RefreshCcw,
  Download,
  Clapperboard,
  Pencil,
  SlidersHorizontal,
  Check,
  LoaderCircle,
  X,
  Clock,
  ArrowUpRight,
  AudioLines,
  WandSparkles,
  MonitorPlay,
  Layers3,
  Maximize,
  Ellipsis,
  Archive,
  ArrowLeft,
  Video,
} from "lucide-react";
import {
  ctx,
  go,
  api,
  post,
  del,
  Modal,
  Empty,
  Field,
  Icon,
  useData,
  Load,
  Select,
  Ratio,
  Toggle,
  Styles,
  templates,
  langs,
  active,
  bytes,
  date,
  stamp,
  Job,
  wait,
} from "./shared";

const accept = ".mp4,.mov,.avi,.mkv,.webm,.m4v";
function Waves() {
  return (
    <svg
      viewBox="0 0 1200 330"
      preserveAspectRatio="none"
      className="waves"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="w">
          <stop stopColor="#7c51ff" />
          <stop offset=".19" stopColor="#bb78ff" />
          <stop offset=".44" stopColor="#682aca" stopOpacity="0" />
          <stop offset=".54" stopColor="#512adf" stopOpacity="0" />
          <stop offset=".84" stopColor="#7044ff" />
          <stop offset="1" stopColor="#5093ff" />
        </linearGradient>
        <filter id="glow">
          <feGaussianBlur stdDeviation="13" />
        </filter>
        <g id="waveMesh">
          {Array.from({ length: 58 }, (_, i) => {
            const t = i / 57;
            return (
              <path
                key={i}
                d={
                  "M -10 " +
                  (82 + 210 * t) +
                  " C 160 " +
                  (382 - 325 * t) +
                  " 254 " +
                  (20 + 296 * t) +
                  " 450 " +
                  (235 - 70 * t) +
                  " S 728 " +
                  (304 - 178 * t) +
                  " 910 " +
                  (174 + 43 * t) +
                  " S 1090 " +
                  (15 + 235 * t) +
                  " 1210 " +
                  (142 - 118 * t)
                }
                fill="none"
                stroke="url(#w)"
                strokeWidth={i % 8 === 0 ? 1.3 : 0.7}
                opacity={0.19 + 0.5 * t}
              />
            );
          })}
        </g>
      </defs>
      <use href="#waveMesh" filter="url(#glow)" opacity=".92" />
      <use href="#waveMesh" />
      {Array.from({ length: 48 }, (_, i) => (
        <circle
          key={i}
          cx={i % 2 ? i * 8 : 1200 - i * 8}
          cy={(i * i * 9 + 65) % 299}
          r={i % 4 === 0 ? 1.4 : 0.8}
          fill="#c6adff"
          opacity=".65"
        />
      ))}
    </svg>
  );
}
export function Hero({ landing = false }: any) {
  const { open, state } = ctx();
  const f = useRef<HTMLInputElement>(null);
  const [hover, h] = useState(false);
  const add = (files) => {
    h(false);
    if (files?.length) open({ files: [...files] });
  };
  return (
    <div
      className={"hero " + (hover ? "over" : "")}
      onDragOver={(e) => {
        e.preventDefault();
        h(true);
      }}
      onDragLeave={() => h(false)}
      onDrop={(e) => {
        e.preventDefault();
        if (!landing) add(e.dataTransfer.files);
      }}
    >
      <Waves />
      <div className="heroInner">
        <div className="glassIcon">
          <div />
          <div />
          <span>
            <Play size={29} fill="white" strokeWidth={1} />
          </span>
          <Sparkles size={23} fill="#dbcaff" />
        </div>
        <h1>
          {hover ? (
            "Drop your videos here"
          ) : (
            <>
              Turn long videos into <em>reels</em>
            </>
          )}
        </h1>
        <p>Find the best moments, add captions and reframe with AI.</p>
        <div className="row center wrap">
          {landing ? (
            <>
              <a href={state ? "#/home" : "#/register"} className="btn primary">
                Open studio <ArrowRight />
              </a>
              <a href="#/pricing" className="btn">
                View plans
              </a>
            </>
          ) : (
            <>
              <button className="primary" onClick={() => f.current.click()}>
                <Upload />
                Upload video
              </button>
              <button onClick={() => open({ link: true })}>
                <Link2 />
                Import from link
              </button>
              <input
                type="file"
                accept={accept}
                multiple
                hidden
                ref={f}
                onChange={(e) => {
                  add(e.target.files);
                  e.target.value = "";
                }}
              />
            </>
          )}
        </div>
        {!landing && <small>or drag and drop your video here</small>}
      </div>
    </div>
  );
}

const tools = [
  [Captions, "Auto captions", "captions", "violet"],
  [Scan, "Smart reframe", "reframe", "blue"],
  [Scissors, "Trim video", "trim", "green"],
  [ImageIcon, "Thumbnail maker", "thumbnail", "orange"],
];
export function Samples() {
  const { cfg, open } = ctx();
  return (
    <div className="cards">
      {cfg.samples.map((name, i) => (
        <button key={name} className="card" onClick={() => open({ sample: i })}>
          <div className="poster">
            <img src={"/" + i + ".jpg"} alt="" />
            <span className="play">
              <Play size={16} fill="white" />
            </span>
            <span className="badgeTime">{stamp(cfg.durations[i])}</span>
          </div>
          <div className="cardFoot">
            <div>
              <strong>{name}</strong>
              <small>
                {["Podcast", "Travel", "Fitness", "Music"][i]} · Sample video
              </small>
            </div>
            <ArrowUpRight size={17} />
          </div>
        </button>
      ))}
    </div>
  );
}
export function Home() {
  const { state, open } = ctx();
  const ps = state.projects.slice(0, 4),
    busy = state.jobs.filter(active);
  return (
    <>
      <Hero />
      <div className="heading">
        <h2>Quick tools</h2>
      </div>
      <div className="tools">
        {tools.map(([I, label, id, col]: any) => (
          <button key={id} onClick={() => open({ tool: id })}>
            <i className={col}>
              <I />
            </i>
            {label}
            <ChevronRight />
          </button>
        ))}
      </div>
      {busy.length > 0 && (
        <div className="heading">
          <button className="fill between" onClick={() => go("queue")}>
            <LoaderCircle className="spin" />
            {busy.length} active · {busy[0].stage}
            <progress value={busy[0].progress} max="100" />
            <ArrowRight />
          </button>
        </div>
      )}
      <div className="heading">
        <h2>{ps.length ? "Recent projects" : "Try a sample video"}</h2>
        {ps.length > 0 ? (
          <a href="#/projects">
            View all <ArrowRight />
          </a>
        ) : (
          <a href="#/help">
            <MonitorPlay />
            How it works
          </a>
        )}
      </div>
      {ps.length ? <ProjectCards items={ps} /> : <Samples />}
      <div className="heading">
        <h2>Workspace overview</h2>
        <a href="#/usage">
          View usage <ArrowRight />
        </a>
      </div>
      <Stats />
    </>
  );
}
export function Stats() {
  const {
    state: { stats },
  } = ctx();
  return (
    <div className="tools stats">
      {[
        [Film, "Source videos", stats.videos],
        [Clapperboard, "Generated reels", stats.reels],
        [Download, "Exports", stats.exports],
        [Clock, "Minutes this month", +(stats.usage / 60).toFixed(1)],
      ].map(([I, k, v]: any) => (
        <div key={k} className="panel">
          <small>
            <I size={16} /> {k}
          </small>
          <h2>{v}</h2>
        </div>
      ))}
    </div>
  );
}
export function ProjectCards({ items }: any) {
  const { state } = ctx();
  return (
    <div className="cards">
      {items.map((p) => {
        const job = state.jobs.find(
          (j) => j.pid === p.id && j.kind === "analysis",
        );
        return (
          <button
            key={p.id}
            className="card"
            onClick={() => go("project/" + p.id)}
          >
            <div className="poster">
              {p.poster ? <img src={p.poster} alt="" /> : <Clapperboard />}
              {p.metadata.duration && (
                <span className="badgeTime">{stamp(p.metadata.duration)}</span>
              )}
              {active(job) && <progress value={job.progress} max="100" />}
            </div>
            <div className="cardFoot">
              <div>
                <strong>{p.name}</strong>
                <small>
                  {job && job.state !== "done" ? job.stage : p.count + " reels"}{" "}
                  · {date(p.updated)}
                </small>
              </div>
              <ChevronRight />
            </div>
          </button>
        );
      })}
    </div>
  );
}
export function Projects() {
  const { state, open } = ctx();
  const [offset, set] = useState(0);
  const { data } = useData("state?offset=" + offset);
  return (
    <>
      <div className="heading first">
        <h2>All projects · {state.stats.videos}</h2>
        <button className="primary" onClick={() => open({})}>
          <Plus />
          New project
        </button>
      </div>
      {state.projects.length ? (
        <ProjectCards items={offset ? data?.projects || [] : state.projects} />
      ) : (
        <Empty title="Create your first project">
          <button onClick={() => open({})}>Upload a video</button>
        </Empty>
      )}
      <div className="row heading">
        {offset > 0 && (
          <button onClick={() => set(offset - 60)}>Previous</button>
        )}
        {state.stats.videos > offset + 60 && (
          <button onClick={() => set(offset + 60)}>Next</button>
        )}
      </div>
      <div className="heading">
        <h2>Sample videos</h2>
      </div>
      <Samples />
    </>
  );
}
export function UploadDialog({ spec, close }: any) {
  const { cfg, state, refresh, toast } = ctx();
  const [sample, chooseSample] = useState(spec.sample),
    [files, put] = useState<File[]>(spec.files || []),
    [url, setURL] = useState(""),
    [busy, setBusy] = useState(false),
    [progress, track] = useState<any>(),
    [more, show] = useState(false),
    [err, error] = useState("");
  const control = useRef<AbortController>(null);
  const [o, set] = useState<any>({
    duration: 0,
    count: 0,
    lang: state.user.prefs.lang || "auto",
    ratio: state.user.prefs.ratio || "9:16",
    layout: "track",
    category: "Auto",
    kit: "",
    full: !!spec.tool,
    template: 0,
    ...spec.options,
  });
  const [custom, setCustom] = useState(
    ![0, 15, 30, 45, 60, 90].includes(o.duration),
  );
  const link = spec.link,
    example = sample !== undefined,
    title = tools.find((t) => t[2] === spec.tool)?.[1] as string;
  const update = (k, v) => set((old) => ({ ...old, [k]: v }));
  const begin = async () => {
    setBusy(true);
    error("");
    control.current = new AbortController();
    const signal = control.current.signal;
    try {
      let res;
      if (spec.pid) res = await post("projects/" + spec.pid + "/generate", o);
      else if (example) res = await post("samples/" + sample, o);
      else if (link) res = await post("import", { x: o, url });
      else
        for (const file of files) {
          if (
            !accept
              .split(",")
              .includes("." + file.name.split(".").pop().toLowerCase()) ||
            file.size > cfg.maximum ||
            !file.size
          )
            throw Error("Choose a supported video up to " + bytes(cfg.maximum));
          const hash = await crypto.subtle.digest(
            "SHA-256",
            await file.slice(0, 65536).arrayBuffer(),
          );
          const fingerprint =
            file.lastModified +
            "-" +
            [...new Uint8Array(hash)]
              .map((n) => n.toString(16).padStart(2, "0"))
              .join("");
          const opts = {
            ...o,
            filename: file.name,
            size: file.size,
            fingerprint,
          };
          const info = await post("uploads", opts);
          let offset = info.offset;
          const start = performance.now(),
            initial = offset;
          while (offset < file.size) {
            const block = file.slice(offset, offset + 4 * 1024 ** 2);
            for (let i = 0; i < 3; i++) {
              try {
                offset = (
                  await api(
                    "uploads/" + info.pid + "?offset=" + offset,
                    "PUT",
                    block,
                    signal,
                  )
                ).offset;
                break;
              } catch (e) {
                if (signal.aborted || i === 2) throw e;
                await wait(500);
                const saved = await post("uploads", opts);
                if (saved.offset !== offset) {
                  offset = saved.offset;
                  break;
                }
              }
            }
            track({
              name: file.name,
              percent: Math.floor((100 * offset) / file.size),
              seconds:
                (((file.size - offset) / (offset - initial)) *
                  (performance.now() - start)) /
                1000,
            });
          }
          res = await post("uploads/" + info.pid + "/complete");
        }
      if (spec.tool) sessionStorage.setItem("tool:" + res.pid, spec.tool);
      await refresh();
      close();
      go(files.length > 1 ? "queue" : "project/" + res.pid);
    } catch (e) {
      error(
        signal.aborted
          ? "Upload paused. You can resume with the same file."
          : e.message,
      );
    } finally {
      setBusy(false);
    }
  };
  return (
    <Modal
      title={
        title ||
        (spec.pid
          ? "Generate more reels"
          : link
            ? "Import from link"
            : example
              ? "Try a sample video"
              : "New project")
      }
      close={() => {
        control.current?.abort();
        close();
      }}
    >
      <div className="stack">
        {example ? (
          <div className="row sample">
            <img src={"/" + sample + ".jpg"} />
            <div>
              {cfg.samples[sample]}
              <small>
                Narrated photo essay · {stamp(cfg.durations[sample])}
              </small>
            </div>
          </div>
        ) : link ? (
          <Field label="Direct HTTPS video URL">
            <input
              placeholder="https://storage.googleapis.com/…"
              value={url}
              onChange={(e) => setURL(e.target.value)}
            />
            <small>
              Allowed storage hosts · {cfg.hosts}. Use a link you have
              permission to import.
            </small>
          </Field>
        ) : (
          !spec.pid && (
            <>
              <label
                className="drop file"
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  put([...e.dataTransfer.files]);
                }}
              >
                <CloudUpload />
                {files.length
                  ? files.map((f) => f.name).join(", ")
                  : "Choose videos or drop them here"}
                <small>
                  {files.length
                    ? bytes(files.reduce((n, f) => n + f.size, 0))
                    : "MP4, MOV, MKV, AVI, WEBM, M4V · " +
                      bytes(cfg.maximum) +
                      " max"}
                </small>
                <input
                  type="file"
                  multiple
                  accept={accept}
                  onChange={(e) => put([...e.target.files])}
                />
              </label>
              {spec.tool && !files.length && (
                <details>
                  <summary>Or use a sample video</summary>
                  <div className="row wrap">
                    {cfg.samples.map((n, i) => (
                      <button
                        key={i}
                        onClick={() => {
                          chooseSample(i);
                          put([]);
                        }}
                      >
                        {n}
                      </button>
                    ))}
                  </div>
                </details>
              )}
            </>
          )
        )}
        <div className="two">
          <Ratio value={o.ratio} on={(v) => update("ratio", v)} />
          <Select
            label="Spoken language"
            value={o.lang}
            on={(v) => update("lang", v)}
            options={langs}
          />
          {!o.full && (
            <>
              <Select
                label="Target clip length"
                options={{
                  0: "AI recommended",
                  15: "15 seconds",
                  30: "30 seconds",
                  45: "45 seconds",
                  60: "60 seconds",
                  90: "90 seconds",
                  custom: "Custom",
                }}
                value={custom ? "custom" : o.duration}
                on={(v) => {
                  setCustom(v === "custom");
                  update("duration", v === "custom" ? 20 : +v);
                }}
              />
              <Select
                label="Maximum reels"
                value={o.count}
                options={{
                  0: "Automatic",
                  ...Object.fromEntries(
                    Array.from({ length: 20 }, (_, i) => [i + 1, i + 1]),
                  ),
                }}
                on={(v) => update("count", +v)}
              />
              {custom && (
                <Field label="Seconds (1–600)">
                  <input
                    type="number"
                    value={o.duration}
                    onChange={(e) => update("duration", +e.target.value)}
                  />
                </Field>
              )}
            </>
          )}
        </div>
        <Toggle
          label="Keep full video for manual editing"
          value={o.full}
          on={(v) => update("full", v)}
        />
        <button className="lite" onClick={() => show(!more)}>
          <SlidersHorizontal />
          Advanced options <ChevronDown />
        </button>
        {more && (
          <>
            <div className="two">
              <Select
                label="Category"
                options={[
                  "Auto",
                  "Podcast",
                  "Interview",
                  "Education",
                  "Gaming",
                  "Vlog",
                  "Motivation",
                  "News",
                  "Business",
                  "Product",
                  "Travel",
                  "Entertainment",
                  "Sports",
                ]}
                value={o.category}
                on={(v) => update("category", v)}
              />
              <Select
                label="Framing"
                options={{
                  track: "Track subject",
                  manual: "Center",
                  blur: "Blur fill",
                  split: "Split screen",
                  gaming: "Gaming",
                }}
                value={o.layout}
                on={(v) => update("layout", v)}
              />
            </div>
            {state.kits.length > 0 && (
              <Select
                label="Brand kit"
                value={o.kit}
                on={(v) => update("kit", v)}
                options={{
                  "": "No brand kit",
                  ...Object.fromEntries(state.kits.map((k) => [k.id, k.name])),
                }}
              />
            )}
            <Toggle
              label="Remove long pauses"
              value={o.silence}
              on={(v) => update("silence", v)}
            />
            <Toggle
              label="Cut detected filler words"
              value={o.fillers}
              on={(v) => update("fillers", v)}
            />
            {!o.kit && (
              <>
                <small>Caption style</small>
                <Styles value={o.template} on={(v) => update("template", v)} />
              </>
            )}
          </>
        )}
        {cfg.writer && (
          <small>
            The workspace text provider receives transcript excerpts to write
            suggestions.
          </small>
        )}
        {progress && (
          <>
            <small>
              {progress.name} · {progress.percent}% · ~{stamp(progress.seconds)}{" "}
              left
            </small>
            <progress max="100" value={progress.percent} />
          </>
        )}
        {err && <p className="danger">{err}</p>}
        {busy ? (
          <button onClick={() => control.current.abort()}>
            <LoaderCircle className="spin" />
            Pause upload
          </button>
        ) : (
          <button
            className="primary"
            disabled={!files.length && !example && !spec.pid && !url}
            onClick={begin}
          >
            <Sparkles />
            {err ? "Retry" : o.full ? "Prepare video" : "Generate reels"}
          </button>
        )}
      </div>
    </Modal>
  );
}
export function Project({ id }: any) {
  const { state, refresh, open, toast } = ctx();
  const jobs = state.jobs.filter((j) => j.pid === id);
  const job = jobs.find((j) => j.kind === "analysis");
  const {
    data: p,
    error,
    refresh: reload,
  } = useData("projects/" + id, jobs.map((j) => j.id + j.state).join());
  const [exp, set] = useState<any>(null);
  useEffect(() => {
    const tool = sessionStorage.getItem("tool:" + id);
    if (tool && p?.clips.length) {
      sessionStorage.removeItem("tool:" + id);
      go(
        (tool === "thumbnail" ? "thumbnail/" : "edit/") +
          p.clips[0].id +
          "/" +
          tool,
      );
    }
  }, [p]);
  if (!p) return <Load error={error} />;
  const m = p.metadata;
  const latest = (cid) => jobs.find((j) => j.cid === cid && j.url);
  return (
    <>
      <div className="row between wrap">
        <div>
          <div className="row">
            <h2>{p.name}</h2>
            <Icon
              i={Pencil}
              label="Rename project"
              onClick={async () => {
                const name = prompt("Project name", p.name);
                if (name) {
                  await api("projects/" + id, "PATCH", { name });
                  reload();
                  refresh();
                }
              }}
            />
          </div>
          <small>
            {bytes(p.size)}{" "}
            {m.width &&
              " · " +
                m.width +
                " × " +
                m.height +
                " · " +
                stamp(m.duration) +
                " · " +
                m.fps +
                " fps · " +
                m.codec +
                " · " +
                (m.audio || "Silent")}
          </small>
        </div>
        <div className="row wrap">
          <a className="btn" href={p.source + "&download=true"}>
            <Download />
            Source
          </a>
          <Icon
            i={Trash2}
            label="Delete project"
            onClick={async () => {
              if (
                confirm(
                  "Delete this project, its original video and all exports?",
                )
              ) {
                await del("projects/" + id);
                await refresh();
                go("projects");
              }
            }}
          />
        </div>
      </div>
      {!job && !p.clips.length && (
        <Empty title="Upload incomplete">
          <button onClick={() => open({})}>Resume with the same file</button>
        </Empty>
      )}
      {job && job.state !== "done" && (
        <div className="section">
          <Job j={job} />
        </div>
      )}
      {p.speech && (
        <p className="hint">
          {p.speech.engine} · {p.speech.lang}
        </p>
      )}
      {!!p.clips.length && (
        <>
          <div className="heading wrap">
            <h2>Generated reels · {p.clips.length}</h2>
            <div className="row wrap">
              <button onClick={() => open({ pid: id, options: p.options })}>
                <Sparkles />
                Generate more
              </button>
              {state.user.plan === "Pro" && (
                <button
                  className="primary"
                  onClick={() => set(p.clips.slice(0, 30))}
                >
                  <Download />
                  Export {p.clips.length > 30 ? "first 30" : "all"}
                </button>
              )}
            </div>
          </div>
          <p>
            Scores estimate engagement from the content. They don’t predict
            views or guarantee performance.
          </p>
          <div className="reels">
            {p.clips.map((c) => {
              const j = jobs.find(
                (j) => j.cid === c.id && j.kind === "preview",
              );
              const r = c.info;
              return (
                <div className="panel reel" key={c.id}>
                  <video
                    controls
                    playsInline
                    preload="metadata"
                    src={c.preview + "&v=" + (j?.updated || 0) + "#t=0.2"}
                  />
                  <h3>{c.title}</h3>
                  <small>
                    {stamp(r.a, true)} – {stamp(r.b, true)} ·{" "}
                    {stamp(c.duration, true)} · {c.ratio}
                  </small>
                  <div className="numbers">
                    {[
                      ["Engagement", r.score],
                      ["Hook", r.hook],
                      ["Quality", r.quality],
                    ].map(([n, v]) => (
                      <span key={n}>
                        <b>{v}</b>
                        {n}
                      </span>
                    ))}
                  </div>
                  <p>{r.why}</p>
                  {j && active(j) && <progress max="100" value={j.progress} />}
                  <div className="row wrap">
                    <button onClick={() => go("edit/" + c.id)}>
                      <Pencil />
                      Edit
                    </button>
                    <button className="primary" onClick={() => set([c])}>
                      Export
                    </button>
                    <Icon
                      i={RefreshCcw}
                      label="Regenerate preview from saved edits"
                      onClick={async () => {
                        await post("clips/" + c.id + "/preview");
                        refresh();
                      }}
                    />
                    <Icon
                      i={Trash2}
                      label="Delete reel"
                      onClick={async () => {
                        if (confirm("Delete reel and associated exports?")) {
                          await del("clips/" + c.id);
                          reload();
                          refresh();
                        }
                      }}
                    />
                  </div>
                  <div className="row between">
                    <a href={c.preview + "&download=true"}>Download preview</a>
                    {latest(c.id) && (
                      <a href={latest(c.id).url + "&download=true"}>
                        Last export
                      </a>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </>
      )}
      {exp && <ExportDialog clips={exp} meta={m} close={() => set(null)} />}
    </>
  );
}
export function ExportDialog({ clips, meta, close }: any) {
  const { state, cfg, refresh } = ctx();
  const ceiling = cfg.plans[state.user.plan][1];
  const [x, set] = useState({
    resolution: Math.min(1080, ceiling),
    fps: 30,
    codec: "H264",
    quality: "Balanced",
    bitrate: 0,
  });
  const [busy, b] = useState(false);
  const [w, h] = clips[0].ratio.split(":").map(Number);
  const W = w >= h ? 2 * Math.round((x.resolution * w) / h / 2) : x.resolution,
    H = w >= h ? x.resolution : 2 * Math.round((x.resolution * h) / w / 2);
  const total = clips.reduce((a, c) => a + c.duration, 0);
  return (
    <Modal title="Export studio" close={close}>
      <div className="stack">
        <div>
          <h3>
            {clips.length === 1
              ? clips[0].title
              : clips.length + " selected reels"}
          </h3>
          <p>
            {W} × {H} px {clips.length > 1 ? "(first reel)" : ""} ·{" "}
            {x.codec === "VP9" ? "WebM" : "MP4"}
          </p>
          {W > meta.width || H > meta.height ? (
            <p className="notice">
              Standard upscaling from {meta.width} × {meta.height}. Resizing
              can’t recover missing detail.
            </p>
          ) : (
            <small>
              Within source dimensions · framing may still enlarge the crop
            </small>
          )}
        </div>
        <div className="two">
          <Select
            label="Resolution"
            options={Object.fromEntries(
              [480, 720, 1080, 1440, 2160]
                .filter((n) => n <= ceiling)
                .map((n) => [n, n === 2160 ? "2160p · 4K" : n + "p"]),
            )}
            value={x.resolution}
            on={(v) => set({ ...x, resolution: +v })}
          />
          <Select
            label="Frames per second"
            options={[24, 25, 30, 50, 60]}
            value={x.fps}
            on={(v) => set({ ...x, fps: +v })}
          />
          <Select
            label="Codec"
            options={{ H264: "H.264", HEVC: "H.265 / HEVC", VP9: "VP9" }}
            value={x.codec}
            on={(v) => set({ ...x, codec: v })}
          />
          <Select
            label="Quality"
            options={["Draft", "Balanced", "High"]}
            value={x.quality}
            on={(v) => set({ ...x, quality: v })}
          />
        </div>
        <Field label="Target Mbps · 0 for automatic quality">
          <input
            type="number"
            min="0"
            max="150"
            step=".5"
            value={x.bitrate}
            onChange={(e) => set({ ...x, bitrate: +e.target.value })}
          />
        </Field>
        <small>
          Estimated size ·{" "}
          {bytes(
            total *
              125000 *
              ((x.bitrate || (W * H * x.fps * 0.11) / 1e6) + 0.14),
          )}{" "}
          {state.user.plan === "Free" ? " · Includes watermark" : ""}
        </small>
        <button
          className="primary"
          disabled={busy}
          onClick={async () => {
            b(true);
            try {
              await post("render", { ...x, ids: clips.map((c) => c.id) });
              await refresh();
              close();
              go("exports");
            } finally {
              b(false);
            }
          }}
        >
          <Download />
          Start export
        </button>
      </div>
    </Modal>
  );
}
export function Queue({ all }: any) {
  const { state } = ctx();
  const jobs = state.jobs.filter((j) => all || j.kind === "render");
  return (
    <>
      <div className="heading first">
        <h2>{all ? "Activity" : "Export history"}</h2>
        {jobs.some((j) => j.url) && (
          <a className="btn" href="/api/archive">
            <Archive />
            Download all ZIP
          </a>
        )}
      </div>
      <div className="stack">
        {jobs.map((j) => (
          <div key={j.id}>
            <a href={"#/project/" + j.pid}>
              {j.name} <ArrowUpRight />
            </a>
            {j.metadata && (
              <p>
                {j.metadata.title} · {j.metadata.width} × {j.metadata.height} ·{" "}
                {j.metadata.codec}
              </p>
            )}
            <Job j={j} />
          </div>
        ))}
        {!jobs.length && (
          <Empty title={all ? "Your queue is empty" : "No exports yet"}>
            <a href="#/projects">Browse projects</a>
          </Empty>
        )}
      </div>
    </>
  );
}
