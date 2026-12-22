import React, { useEffect, useRef, useState } from "react";
import {
  ctx,
  api,
  post,
  del,
  go,
  Modal,
  useData,
  Load,
  Field,
  Select,
  Toggle,
  Ratio,
  Slider,
  Styles,
  templates,
  Asset,
  AddAsset,
  stamp,
  bytes,
  date,
  Icon,
  Empty,
  langs,
  Brand,
} from "./shared";
import {
  Trash2,
  Plus,
  ArrowRight,
  ArrowLeft,
  Download,
  Check,
  Settings,
  LogOut,
  ExternalLink,
  User,
  Crown,
  HardDrive,
  Activity,
  Mail,
  FileText,
  Globe,
  Lock,
  Shield,
  Scissors,
  Film,
} from "lucide-react";
import { Hero, Stats } from "./studio";
export function Thumbnail({ id }: any) {
  const { data: c, error } = useData("clips/" + id);
  const { state } = ctx(),
    video = useRef<HTMLVideoElement>(null),
    canvas = useRef<HTMLCanvasElement>(null),
    logo = useRef<HTMLImageElement>(null);
  const [x, set] = useState<any>({
    t: 0,
    text: "",
    color: "#ffffff",
    size: 8,
    x: 50,
    y: 69,
    blur: 0,
    contrast: 1,
    logo: "",
    lx: 80,
    ly: 7,
  });
  const put = (k, v) => set((x) => ({ ...x, [k]: v }));
  useEffect(() => {
    if (c)
      set((x) => ({
        ...x,
        t: c.info.poster,
        text: c.edit.social.thumbnail || c.edit.title,
        logo: c.edit.logo,
      }));
  }, [c]);
  function draw() {
    const cv = canvas.current,
      v = video.current;
    if (!v || v.readyState < 2 || !cv) return;
    cv.width = 1920;
    cv.height = 1080;
    const g = cv.getContext("2d");
    const k = Math.max(1920 / v.videoWidth, 1080 / v.videoHeight);
    g.filter = "blur(" + x.blur + "px) contrast(" + x.contrast + ")";
    g.drawImage(
      v,
      (1920 - k * v.videoWidth) / 2,
      (1080 - k * v.videoHeight) / 2,
      k * v.videoWidth,
      k * v.videoHeight,
    );
    g.filter = "none";
    g.font = "900 " + x.size * 10 + "px Inter, sans-serif";
    g.fillStyle = x.color;
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.shadowColor = "black";
    g.shadowBlur = 12;
    g.shadowOffsetY = 6;
    x.text
      .split("\n")
      .forEach((t, i) =>
        g.fillText(t, 19.2 * x.x, x.y * 10.8 + i * x.size * 11, 1700),
      );
    if (x.logo && logo.current?.naturalWidth)
      g.drawImage(
        logo.current,
        x.lx * 16,
        x.ly * 9,
        260,
        (260 * logo.current.height) / logo.current.width,
      );
  }
  useEffect(() => {
    if (video.current) video.current.currentTime = x.t;
    draw();
  }, [x]);
  if (!c) return <Load error={error} />;
  return (
    <>
      <a href={"#/edit/" + id}>
        <ArrowLeft />
        Back to editor
      </a>
      <div className="split section">
        <div>
          <video
            ref={video}
            hidden
            playsInline
            preload="auto"
            src={c.source}
            onError={() => {
              if (video.current.src.includes("source."))
                video.current.src = c.proxy;
            }}
            onLoadedMetadata={() => (video.current.currentTime = x.t)}
            onLoadedData={draw}
            onSeeked={draw}
          />
          {x.logo && (
            <img
              hidden
              ref={logo}
              onLoad={draw}
              src={state.assets.find((a) => a.id === x.logo)?.url}
            />
          )}
          <canvas ref={canvas} />
          <Slider
            label={"Frame · " + stamp(x.t, true)}
            min={0}
            max={c.metadata.duration - 0.05}
            step={0.05}
            value={x.t}
            on={(v) => put("t", v)}
          />
          <div className="row wrap">
            <button onClick={() => put("t", c.info.poster)}>Best frame</button>
            {[0.22, 0.5, 0.8].map((v, i) => (
              <button
                key={i}
                onClick={() => put("t", c.info.a + (c.info.b - c.info.a) * v)}
              >
                Option {i + 1}
              </button>
            ))}
          </div>
        </div>
        <div className="panel stack">
          <Field label="Thumbnail text">
            <textarea
              value={x.text}
              onChange={(e) => put("text", e.target.value)}
            />
          </Field>
          <div className="row wrap">
            <input
              type="color"
              aria-label="Color"
              value={x.color}
              onChange={(e) => put("color", e.target.value)}
            />
            {state.kits.map((k) => (
              <button
                key={k.id}
                onClick={() =>
                  set({ ...x, color: k.style.accent, logo: k.logo })
                }
              >
                {k.name}
              </button>
            ))}
          </div>
          {[
            ["size", "Size", 2, 19],
            ["x", "Horizontal", 0, 100],
            ["y", "Vertical", 0, 100],
            ["blur", "Blur", 0, 30],
            ["contrast", "Contrast", 0.5, 2],
            ...(x.logo
              ? [
                  ["lx", "Logo left", 0, 100],
                  ["ly", "Logo top", 0, 100],
                ]
              : []),
          ].map(([k, l, a, b]: any) => (
            <Slider
              key={k}
              label={l}
              min={a}
              max={b}
              step={k === "contrast" ? 0.05 : 1}
              value={x[k]}
              on={(v) => put(k, v)}
            />
          ))}
          <Asset
            kind="image"
            label="Logo"
            value={x.logo}
            on={(v) => put("logo", v)}
          />
          <button
            className="primary"
            onClick={() => {
              draw();
              const a = document.createElement("a");
              a.download = "ReelForge-thumbnail.jpg";
              a.href = canvas.current.toDataURL("image/jpeg", 0.96);
              a.click();
            }}
          >
            <Download />
            Download 1920 × 1080
          </button>
        </div>
      </div>
    </>
  );
}
export function Media() {
  const { state, refresh } = ctx();
  return (
    <>
      <div className="row wrap">
        {["image", "music", "video", "font"].map((k) => (
          <AddAsset key={k} kind={k} />
        ))}
      </div>
      <p>
        Use your own or licensed assets. Inserts can be up to 512 MiB. Upload
        your main footage in the studio.
      </p>
      <div className="cards section">
        {state.assets.map((a) => (
          <div className="panel stack" key={a.id}>
            {a.kind === "image" ? (
              <img className="asset" src={a.url} />
            ) : a.kind === "music" ? (
              <audio controls src={a.url} />
            ) : a.kind === "video" ? (
              <video controls src={a.url} />
            ) : (
              <b>Aa · Font</b>
            )}
            <strong>{a.name}</strong>
            <div className="row between">
              <small>{bytes(a.size)}</small>
              <a href={a.url + "&download=true"}>Download</a>
              <Icon
                i={Trash2}
                label="Remove"
                onClick={async () => {
                  if (
                    confirm(
                      "Remove this asset? Edits using it will need a replacement.",
                    )
                  ) {
                    await del("assets/" + a.id);
                    refresh();
                  }
                }}
              />
            </div>
          </div>
        ))}
      </div>
      {!state.assets.length && (
        <Empty title="Your media library is empty">
          Add a logo, soundtrack, font or video to reuse across projects.
        </Empty>
      )}
    </>
  );
}
export function Brands() {
  const { state, refresh, toast } = ctx();
  const blank = {
    id: "",
    name: "My brand",
    style: { ...templates[0], fontFile: "" },
    watermark: true,
    logo: "",
    intro: "",
    outro: "",
    transition: "cut",
  };
  const [k, set] = useState<any>(state.kits[0] || blank);
  const style = (o) => set({ ...k, style: { ...k.style, ...o } });
  if (state.user.plan === "Free")
    return (
      <Empty title="Brand kits are available on Premium and Pro">
        <a href="#/pricing">View plans</a>
      </Empty>
    );
  return (
    <>
      <div className="row wrap">
        {state.kits.map((r) => (
          <button
            key={r.id}
            className={r.id === k.id ? "selected" : ""}
            onClick={() => set(r)}
          >
            {r.name}
          </button>
        ))}
        <button onClick={() => set(blank)}>
          <Plus />
          New kit
        </button>
      </div>
      <div className="two section">
        <div className="panel stack">
          <Field label="Brand name">
            <input
              value={k.name}
              onChange={(e) => set({ ...k, name: e.target.value })}
            />
          </Field>
          {["logo", "intro", "outro"].map((t) => (
            <Asset
              key={t}
              label={t}
              kind={t === "logo" ? "image" : "video"}
              value={k[t]}
              on={(v) => set({ ...k, [t]: v })}
            />
          ))}
          <Toggle
            label="Apply logo as watermark"
            value={k.watermark}
            on={(v) => set({ ...k, watermark: v })}
          />
          <Select
            label="Default transition"
            options={["cut", "fade", "white"]}
            value={k.transition}
            on={(v) => set({ ...k, transition: v })}
          />
        </div>
        <div className="panel stack">
          <h3>Caption style</h3>
          <Styles value={k.style.template} on={(n) => style(templates[n])} />
          <div className="row">
            {["color", "accent"].map((t) => (
              <Field key={t} label={t === "color" ? "Primary" : "Secondary"}>
                <input
                  type="color"
                  value={k.style[t]}
                  onChange={(e) => style({ [t]: e.target.value })}
                />
              </Field>
            ))}
          </div>
          <Field label="Font family">
            <input
              value={k.style.font}
              onChange={(e) => style({ font: e.target.value })}
            />
          </Field>
          <Asset
            label="Custom font"
            kind="font"
            value={k.style.fontFile}
            on={(fontFile) => style({ fontFile })}
          />
          <div className="row">
            <button
              className="primary"
              onClick={async () => {
                const r = await post("kits?i=" + k.id, k);
                set({ ...k, id: r.id });
                await refresh();
                toast("Brand saved");
              }}
            >
              Save kit
            </button>
            {k.id && (
              <button
                onClick={async () => {
                  await del("kits/" + k.id);
                  set(blank);
                  refresh();
                }}
              >
                Delete
              </button>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
export function Auth({ page, token }: any) {
  const { cfg, refresh } = ctx();
  const [email, mail] = useState(""),
    [password, pw] = useState(""),
    [name, n] = useState(""),
    [message, msg] = useState(""),
    [busy, b] = useState(false);
  const title = {
    register: "Create account",
    login: "Welcome back",
    verify: "Verify email",
    reset: "Reset password",
    forgot: "Forgot password",
  }[page];
  const submit = async (e) => {
    e.preventDefault();
    b(true);
    try {
      const r = await post(token ? "confirm/" + page : "auth/" + page, {
        email,
        password,
        name,
        token,
      });
      if (r.message) msg(r.message);
      else {
        localStorage.removeItem("signedout");
        await refresh();
        go("home");
      }
    } catch (e) {
      msg(e.message);
    } finally {
      b(false);
    }
  };
  return (
    <div className="auth">
      <form className="panel stack" onSubmit={submit}>
        <Brand />
        <h2>{title}</h2>
        {page === "register" && (
          <Field label="Name">
            <input required value={name} onChange={(e) => n(e.target.value)} />
          </Field>
        )}
        {!token && (
          <Field label="Email">
            <input
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => mail(e.target.value)}
            />
          </Field>
        )}
        {!["forgot", "verify"].includes(page) && (
          <Field label="Password · 9+ characters">
            <input
              type="password"
              autoComplete={
                page === "login" ? "current-password" : "new-password"
              }
              required
              minLength={9}
              value={password}
              onChange={(e) => pw(e.target.value)}
            />
          </Field>
        )}
        {message && <p className="notice">{message}</p>}
        <button className="primary" disabled={busy}>
          {page === "login"
            ? "Sign in"
            : page === "forgot"
              ? "Send recovery link"
              : title}
          <ArrowRight />
        </button>
        {page === "login" && (
          <>
            <a href="#/forgot">Forgot password?</a>
            <a href="#/register">Create an account</a>
            {email && (
              <button
                type="button"
                onClick={async () =>
                  msg((await post("auth/resend", { email })).message)
                }
              >
                Resend verification
              </button>
            )}
          </>
        )}
        {page !== "login" && <a href="#/login">Back to sign in</a>}
        {cfg.google && (
          <a className="btn" href="/api/google">
            Continue with Google
          </a>
        )}
        {cfg.local && (
          <small>
            Local mode · Verification and reset links appear in the server
            terminal when email is unconfigured.
          </small>
        )}
        <a href="#/welcome">About ReelForge AI</a>
      </form>
    </div>
  );
}
export function Welcome() {
  const { state, cfg, refresh } = ctx();
  return (
    <main className="landing">
      <div className="row between">
        <Brand />
        <a href={state ? "#/home" : "#/login"}>
          {state ? "Dashboard" : "Sign in"}
          <ArrowRight />
        </a>
      </div>
      <Hero landing />
      <div className="cards">
        {cfg.samples.map((n, i) => (
          <div className="card" key={i}>
            <div className="poster">
              <img src={"/" + i + ".jpg"} />
            </div>
            <div className="cardFoot">
              {
                [
                  "Find highlights",
                  "Track your subject",
                  "Style captions",
                  "Render up to 4K",
                ][i]
              }
            </div>
          </div>
        ))}
      </div>
      <div className="row section wrap">
        <a href="#/privacy">Privacy</a>
        <a href="#/terms">Terms</a>
        {cfg.local && !state && (
          <button
            onClick={async () => {
              await post("local");
              await refresh();
              localStorage.removeItem("signedout");
              go("home");
            }}
          >
            Start a local session
          </button>
        )}
      </div>
    </main>
  );
}
export function Pricing() {
  const { state, cfg, refresh, toast } = ctx(),
    [receipt, set] = useState<any>();
  return (
    <>
      <h2>Choose your plan</h2>
      <p>
        {cfg.development
          ? "Development billing is active. Changing your plan only creates a local test entry. No money is charged."
          : cfg.billing
            ? "Monthly subscriptions through Razorpay."
            : "Online checkout has not been configured."}
      </p>
      <div className="plans section">
        {Object.entries(cfg.plans).map(
          ([plan, [minutes, res, amount]]: any) => (
            <div className="panel stack" key={plan}>
              <h3>{plan}</h3>
              <h1>
                ₹{amount}
                <small> / month</small>
              </h1>
              {[
                minutes + " minutes / month",
                "Up to " + res + "p",
                plan === "Free" ? "ReelForge watermark" : "No watermark",
                plan === "Pro"
                  ? "Batch export and multiple kits"
                  : plan === "Premium"
                    ? "One brand kit"
                    : "Automatic highlights",
              ].map((i) => (
                <div className="row" key={i}>
                  <Check size={15} />
                  {i}
                </div>
              ))}
              {!state ? (
                <a className="btn" href="#/register">
                  Create account
                </a>
              ) : state.user.plan === plan &&
                !(plan === "Free" && state.user.remote) ? (
                <span className="pill">Current plan</span>
              ) : (
                (cfg.development || cfg.billing) && (
                  <button
                    className="primary"
                    onClick={async () => {
                      if (
                        !cfg.development &&
                        !confirm(
                          plan === "Free"
                            ? "Cancel your subscription now?"
                            : "Continue to Razorpay checkout?",
                        )
                      )
                        return;
                      const r = await post("billing/plan/" + plan);
                      if (r.url) location.assign(r.url);
                      else {
                        await refresh();
                        toast("Plan updated");
                      }
                    }}
                  >
                    {cfg.development
                      ? "Test " + plan
                      : plan === "Free"
                        ? "Cancel subscription"
                        : "Choose " + plan}
                  </button>
                )
              )}
            </div>
          ),
        )}
      </div>
      {state && (
        <>
          <div className="heading">
            <h2>Billing history</h2>
          </div>
          {state.payments.map((p) => (
            <button className="fill between" key={p.id} onClick={() => set(p)}>
              {date(p.created)} · {p.plan} · {p.provider}
              <span>₹{p.amount / 100} · Receipt</span>
            </button>
          ))}
          {receipt && (
            <Modal title="Payment receipt" close={() => set(null)}>
              <h2>ReelForge AI · {receipt.plan}</h2>
              <p>
                {receipt.provider === "Development"
                  ? "Test entry · no payment collected"
                  : "Razorpay payment"}
              </p>
              <p>
                {date(receipt.created)} · ₹{receipt.amount / 100}
              </p>
              <p>{receipt.invoice || receipt.id}</p>
              <button onClick={() => window.print()}>Print / Save PDF</button>
            </Modal>
          )}
        </>
      )}
    </>
  );
}
export function Account({ page }: any) {
  const {
    state: { user: u },
    state,
    cfg,
    refresh,
    toast,
    signout,
  } = ctx();
  const [name, n] = useState(u.name),
    [prefs, set] = useState(u.prefs);
  return (
    <div className="narrow stack">
      <div className="row">
        <a className="btn" href="#/profile">
          Profile
        </a>
        <a className="btn" href="#/settings">
          Settings
        </a>
        <a className="btn" href="#/pricing">
          Billing
        </a>
      </div>
      <div className="panel stack">
        {page === "profile" ? (
          <>
            <h2>{u.email || "Local workspace"}</h2>
            <p>
              {u.plan} ·{" "}
              {u.email
                ? u.verified
                  ? "Email verified"
                  : "Email unverified"
                : "This workspace is linked to your browser cookie. Download your projects before clearing it or signing out."}
            </p>
            <Field label="Display name">
              <input value={name} onChange={(e) => n(e.target.value)} />
            </Field>
            {!u.email && (
              <div className="row">
                <a href="#/register">Create separate account</a>
                <a href="#/login">Sign in</a>
              </div>
            )}
          </>
        ) : (
          <>
            <h3>New project defaults</h3>
            <Ratio
              value={prefs.ratio || "9:16"}
              on={(ratio) => set({ ...prefs, ratio })}
            />
            <Select
              label="Language"
              value={prefs.lang || "auto"}
              on={(lang) => set({ ...prefs, lang })}
              options={langs}
            />
            <Select
              label="Appearance"
              value={prefs.theme || "Dark"}
              on={(theme) => set({ ...prefs, theme })}
              options={["Dark", "Light"]}
            />
          </>
        )}
        <button
          className="primary"
          onClick={async () => {
            await api("me", "PATCH", { name, prefs });
            await refresh();
            toast("Saved");
          }}
        >
          Save changes
        </button>
      </div>
      <button onClick={signout}>
        <LogOut />
        Sign out
      </button>
      {page === "settings" && (
        <button
          className="danger"
          onClick={async () => {
            if (
              prompt(
                "Permanently delete all projects and your account? Type DELETE to continue.",
              ) === "DELETE"
            ) {
              await del("me");
              localStorage.setItem("signedout", "1");
              location.assign("/#/welcome");
              location.reload();
            }
          }}
        >
          Delete account and media
        </button>
      )}
    </div>
  );
}
export function Help() {
  const { state, refresh, toast } = ctx();
  const [msg, set] = useState("");
  return (
    <div className="narrow stack">
      <h2>From video to reel</h2>
      {[
        "Upload your video or open a sample on Home. Select language, framing and target length.",
        "Watch the processing queue. Whisper needs a model download on first use. Keep the server and worker running.",
        "Review highlights and edit the timeline. S splits, Delete removes a section, Space plays and Ctrl+Z undoes. Use Proof to check exact effects.",
        "Choose Export and download from Exports. Large 4K jobs may take longer than the video itself.",
      ].map((s, i) => (
        <div key={i} className="panel">
          {i + 1}. {s}
        </div>
      ))}
      <div className="row wrap">
        <a href="/docs" target="_blank">
          API docs
        </a>
        <a href="#/privacy">Privacy</a>
        <a href="#/terms">Terms</a>
        <a href="#/welcome">About</a>
      </div>
      <h2>Ask your workspace administrator</h2>
      <textarea
        placeholder="Describe the problem…"
        value={msg}
        onChange={(e) => set(e.target.value)}
      />
      <button
        onClick={async () => {
          await post("support", { message: msg });
          set("");
          refresh();
          toast("Ticket saved");
        }}
      >
        Submit support ticket
      </button>
      {state.tickets.map((t) => (
        <div className="panel" key={t.id}>
          {t.message}
          <p>{t.reply || "Waiting for a reply"}</p>
        </div>
      ))}
    </div>
  );
}
export function Legal({ page }: any) {
  const { cfg } = ctx();
  return (
    <div className="panel stack narrow">
      <h2>{page === "terms" ? "Terms of use" : "Privacy"}</h2>
      {page === "terms" ? (
        <>
          <p>
            Use only footage, voices, fonts and music that you have permission
            to process. Get consent where needed. You retain responsibility for
            your uploads and exports.
          </p>
          <p>
            Review captions, crops and scores before publishing. Engagement
            estimates are editorial suggestions. They do not guarantee audience
            performance.
          </p>
          <p>
            Development billing transfers no funds. For configured
            subscriptions, check the provider’s amount and renewal schedule
            before confirming. Contact the workspace operator through Help.
          </p>
        </>
      ) : (
        <>
          <p>
            This installation stores account information, media, transcripts,
            edits, usage and job history on the configured server. Projects are
            private to your session. The application does not train models on
            your uploads.
          </p>
          <p>
            {cfg.retention
              ? "Projects are scheduled for removal after " +
                cfg.retention +
                " days of inactivity."
              : "Projects remain until deleted."}{" "}
            Delete a project in its gallery or remove your account in Settings.
            Download anything you want to keep first.
          </p>
          <p>
            Google sign-in, email, cloud imports, translation and payments may
            send the data needed for those requests to configured providers.
            Optional translation and writing providers receive caption text or
            transcript excerpts when enabled. The login cookie identifies your
            session.
          </p>
        </>
      )}
      <a href="#/home">Return to studio</a>
    </div>
  );
}
export function Usage() {
  const {
    state: { stats, user },
  } = ctx();
  const n = new Date().getUTCDate(),
    counts = Array.from({ length: n }, (_, i) =>
      stats.days
        .filter((d) => new Date(d.created * 1000).getUTCDate() === i + 1)
        .reduce((a, b) => a + b.seconds / 60, 0),
    );
  return (
    <>
      <Stats />
      <div className="panel section">
        <h3>Processing minutes · this month (UTC)</h3>
        <div className="chart">
          {counts.map((v, i) => (
            <div key={i} title={v.toFixed(2) + " minutes"}>
              <i
                style={{
                  height: Math.max(1, (v / Math.max(...counts, 1)) * 90) + "%",
                }}
              />
              {i + 1}
            </div>
          ))}
        </div>
        <p>
          {bytes(stats.bytes)} in sources, media and exports · {user.plan}
        </p>
      </div>
    </>
  );
}
export function Admin() {
  const [offset, set] = useState(0);
  const { data: d, error, refresh } = useData("admin?offset=" + offset);
  const send = async (k, x) => {
    await post("admin/" + k, x);
    refresh();
  };
  if (!d) return <Load error={error} />;
  return (
    <div className="stack">
      <h2>Administration</h2>
      <div className="panel stack">
        <h3>
          ₹{d.revenue / 100} received · {bytes(d.disk.free)} available
        </h3>
        <p>FFmpeg {d.ffmpeg ? "available" : "missing"}</p>
        <Toggle
          label="Pause new analysis"
          on={(paused) => send("pause", { paused })}
          value={d.paused}
        />
        <button onClick={refresh}>Refresh</button>
        <button
          onClick={() => {
            if (
              confirm(
                "Delete incomplete uploads inactive for over 48 hours across all accounts?",
              )
            )
              send("cleanup", {});
          }}
        >
          Clean up inactive uploads
        </button>
      </div>
      <h3>Accounts</h3>
      {d.users.map((r) => (
        <div key={r.id} className="row between wrap panel">
          <div>
            {r.name} · {r.email || r.id}
            <small>{stamp(r.seconds)} processing</small>
          </div>
          <Select
            label="Plan"
            value={r.plan}
            options={["Free", "Premium", "Pro"]}
            on={(plan) => send("plan", { id: r.id, plan })}
          />
          <button onClick={() => send("suspend", { id: r.id })}>
            {r.suspended ? "Restore" : "Suspend"}
          </button>
        </div>
      ))}
      <div className="row">
        {offset > 0 && (
          <button onClick={() => set(offset - 100)}>Previous</button>
        )}
        {d.users.length === 100 && (
          <button onClick={() => set(offset + 100)}>Next</button>
        )}
      </div>
      {["tickets", "jobs", "payments", "audit"].map((k) => (
        <details key={k}>
          <summary>
            {k} · {d[k].length}
          </summary>
          {d[k].map((r) => (
            <div key={r.id} className="panel">
              {Object.entries(r).map(([key, v]) => (
                <small key={key}>
                  {key} · {key === "created" ? date(+v) : String(v ?? "—")}
                </small>
              ))}
              {k === "jobs" && ["running", "queued"].includes(r.state) && (
                <button onClick={() => send("stop", { id: r.id })}>
                  Cancel job
                </button>
              )}
              {k === "tickets" && (
                <button
                  onClick={() => {
                    const reply = prompt("Reply");
                    if (reply) send("reply", { id: r.id, reply });
                  }}
                >
                  Reply
                </button>
              )}
            </div>
          ))}
        </details>
      ))}
    </div>
  );
}
