import React, {
  useState,
  useEffect,
  useContext,
  createContext,
  useRef,
} from "react";
import {
  X,
  ChevronDown,
  LoaderCircle,
  Upload,
  CloudUpload,
  Sparkles,
  Check,
  AlertCircle,
  Clapperboard,
  ArrowUpRight,
} from "lucide-react";
import templates from "../public/styles.json";
export { templates };
export const Ctx = createContext<any>({});
export const ctx = () => useContext(Ctx);
export const go = (s: string) => (location.hash = "/" + s);
export const wait = (n: number) => new Promise((r) => setTimeout(r, n));
export const stamp = (t: number, dec = false) =>
  [
    ...(t >= 3600 ? [Math.floor(t / 3600)] : []),
    Math.floor(t / 60) % 60,
    Math.floor(t) % 60,
  ]
    .map((n) => String(n).padStart(2, "0"))
    .join(":") + (dec ? "." + Math.floor((t % 1) * 10) : "");
export const date = (t: number) =>
  new Date(t * 1000).toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
export const bytes = (n: number) =>
  n >= 1073741824
    ? (n / 1073741824).toFixed(1) + " GB"
    : n >= 1048576
      ? (n / 1048576).toFixed(1) + " MB"
      : Math.round(n / 1024) + " KB";
export const ratios = ["9:16", "16:9", "1:1", "4:5"];
export const langs = {
  auto: "Detect language",
  en: "English",
  bn: "Bengali",
  hi: "Hindi",
  ta: "Tamil",
  te: "Telugu",
  es: "Spanish",
  fr: "French",
  ar: "Arabic",
  de: "German",
  ja: "Japanese",
  pt: "Portuguese",
  zh: "Chinese",
  ko: "Korean",
  off: "Skip speech recognition",
};
export const active = (j: any) => j && ["running", "queued"].includes(j.state);
export async function api(
  path: string,
  method = "GET",
  body?: any,
  signal?: AbortSignal,
) {
  const raw = body instanceof Blob || body instanceof FormData;
  const res = await fetch("/api/" + path, {
    method,
    headers: {
      "x-reelforge": "1",
      ...(!raw && body ? { "Content-Type": "application/json" } : {}),
    },
    body: raw ? body : body ? JSON.stringify(body) : undefined,
    signal,
  });
  const r = await res.json().catch(() => ({}));
  if (!res.ok)
    throw Object.assign(
      new Error(
        Array.isArray(r.detail)
          ? r.detail
              .map((v) => v.loc.slice(1).join(" ") + " " + v.msg)
              .join(", ")
          : r.detail || "The server could not complete this request.",
      ),
      { status: res.status },
    );
  return r;
}
export const post = (p: string, b?: any) => api(p, "POST", b);
export const del = (p: string) => api(p, "DELETE");
export function useData(path: string, dep = "") {
  const [data, set] = useState<any>(null);
  const [error, fail] = useState("");
  const refresh = () =>
    api(path)
      .then(set)
      .catch((e) => fail(e.message));
  useEffect(() => {
    set(null);
    fail("");
    refresh();
  }, [path, dep]);
  return { data, refresh, error };
}
export function Brand() {
  return (
    <a className="brand" href="#/home">
      <img src="/mark.svg" />
      ReelForge<span>AI</span>
    </a>
  );
}
export function Icon({ i: I, label, ...rest }: any) {
  return (
    <button className="icon" aria-label={label} title={label} {...rest}>
      <I size={18} />
    </button>
  );
}
export function Modal({ title, children, close, wide = false }: any) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    d.showModal();
    return () => d.close();
  }, []);
  return (
    <dialog
      className={wide ? "wide" : ""}
      ref={ref}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <section>
        <div className="row between">
          <h2>{title}</h2>
          <Icon i={X} label="Close" onClick={close} />
        </div>
        {children}
      </section>
    </dialog>
  );
}
export function Empty({ title, children }: any) {
  return (
    <div className="empty">
      <Clapperboard size={28} />
      <h3>{title}</h3>
      {children}
    </div>
  );
}
export function Load({ error = "" }: any) {
  return error ? (
    <Empty title={error}>
      <a href="#/home">Return home</a>
    </Empty>
  ) : (
    <div className="skeleton" />
  );
}
export function Field({ label, children, className = "" }: any) {
  return (
    <label className={"field " + className}>
      <span>{label}</span>
      {children}
    </label>
  );
}
export function Select({ label, value, on, options }: any) {
  return (
    <Field label={label}>
      <div className="select">
        <select
          aria-label={label}
          value={value ?? ""}
          onChange={(e) => on(e.target.value)}
        >
          {(Array.isArray(options)
            ? options.map((v) => [v, v])
            : Object.entries(options)
          ).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <ChevronDown size={15} />
      </div>
    </Field>
  );
}
export function Toggle({ label, value, on }: any) {
  return (
    <label className="switch">
      <input
        type="checkbox"
        checked={!!value}
        onChange={(e) => on(e.target.checked)}
      />
      <i />
      {label}
    </label>
  );
}
export function Slider({
  label,
  value,
  on,
  min = 0,
  max = 100,
  step = 1,
}: any) {
  return (
    <Field
      label={
        <span className="row between">
          {label} <b>{Number(value).toFixed(step < 1 ? 2 : 0)}</b>
        </span>
      }
    >
      <input
        aria-label={label}
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => on(+e.target.value)}
      />
    </Field>
  );
}
export function Ratio({ value, on }: any) {
  const [custom, set] = useState(!ratios.includes(value));
  return (
    <>
      <Select
        label="Aspect ratio"
        value={custom ? "Custom" : value}
        options={[...ratios, "Custom"]}
        on={(v) => {
          set(v === "Custom");
          if (v !== "Custom") on(v);
        }}
      />
      {custom && (
        <Field label="Custom W:H">
          <input value={value} onChange={(e) => on(e.target.value)} />
        </Field>
      )}
    </>
  );
}
export function Styles({ value, on }: any) {
  return (
    <div className="styles">
      {templates.map((s, i) => (
        <button
          className={i === value ? "selected" : ""}
          key={i}
          onClick={() => on(i)}
          style={{
            fontFamily: s.font,
            color: s.accent,
            textTransform: s.upper ? "uppercase" : "none",
          }}
        >
          {s.name}
        </button>
      ))}
    </div>
  );
}
export function AddAsset({ kind, on }: any) {
  const { refresh, toast } = ctx();
  const [busy, set] = useState(false);
  return (
    <label className="btn file">
      {busy ? <LoaderCircle className="spin" /> : <Upload />}Add {kind}
      <input
        type="file"
        disabled={busy}
        accept={
          {
            image: "image/png,image/jpeg,image/webp",
            music: ".mp3,.wav,.ogg,.m4a,.flac,.aac",
            font: ".ttf,.otf",
            video: ".mp4,.mov,.avi,.mkv,.webm,.m4v",
          }[kind]
        }
        onChange={async (e) => {
          const f = e.target.files[0];
          if (!f) return;
          const body = new FormData();
          body.set("file", f);
          e.target.value = "";
          set(true);
          try {
            const r = await post("assets/" + kind, body);
            await refresh();
            on?.(r.id);
            toast("Added to your media library");
          } finally {
            set(false);
          }
        }}
      />
    </label>
  );
}
export function Asset({ kind, label, value, on }: any) {
  const { state } = ctx();
  return (
    <div className="assetSelect">
      <Select
        label={label}
        value={value}
        on={on}
        options={{
          "": "None",
          ...Object.fromEntries(
            state.assets
              .filter((a) => a.kind === kind)
              .map((a) => [a.id, a.name]),
          ),
        }}
      />
      <AddAsset kind={kind} on={on} />
    </div>
  );
}
export function Job({ j }: any) {
  const { refresh } = ctx();
  const busy = active(j);
  const remaining =
    (Math.max(0, Date.now() / 1000 - j.created) * (100 - j.progress)) /
    Math.max(1, j.progress);
  return (
    <div className="job panel">
      <div className="row between">
        <div className="row">
          {busy ? (
            <LoaderCircle className="spin" />
          ) : j.state === "done" ? (
            <Check />
          ) : (
            <AlertCircle />
          )}
          <strong>{j.stage}</strong>
        </div>
        {busy ? (
          <span>{Math.floor(j.progress)}%</span>
        ) : (
          <span>{date(j.updated)}</span>
        )}
      </div>
      {busy && <progress value={j.progress} max="100" />}
      {j.error && <p className="danger">{j.error}</p>}
      <div className="row between wrap">
        <span className="muted">
          {j.name} · {j.kind}{" "}
          {busy && j.progress > 5 && " · ~" + stamp(remaining) + " left"}
        </span>
        {j.url ? (
          <a className="btn" href={j.url + "&download=true"}>
            Download {bytes(j.size)}
          </a>
        ) : (
          j.state !== "done" && (
            <button
              onClick={async () => {
                await post("jobs/" + j.id + "/" + (busy ? "cancel" : "retry"));
                refresh();
              }}
            >
              {busy ? "Cancel" : "Retry"}
            </button>
          )
        )}
      </div>
    </div>
  );
}
