import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import { motion } from "framer-motion";
import {
  House,
  FolderOpen,
  Layers3,
  Settings2,
  CloudUpload,
  Film,
  Palette,
  ChartNoAxesColumn,
  HardDrive,
  Clapperboard,
  Folder,
  LayoutGrid,
  Search,
  Bell,
  ChevronDown,
  ChevronRight,
  Clock3,
  PanelLeft,
  Upload,
  Download,
  Menu,
  Plus,
  Settings,
  LifeBuoy,
  CircleHelp,
  UserRound,
  LogOut,
  ArrowUpRight,
  Shield,
  Check,
  Scan,
  FileVideo,
  Crown,
  X,
  GalleryHorizontalEnd,
  PackageOpen,
  LoaderCircle,
  ArrowRight,
  Zap,
  Image,
  Activity,
} from "lucide-react";
import {
  api,
  post,
  go,
  Ctx,
  Brand,
  Modal,
  Icon,
  Load,
  active,
  date,
  bytes,
  Empty,
} from "./shared";
import { Home, Projects, UploadDialog, Project, Queue } from "./studio";
import {
  Admin,
  Account,
  Welcome,
  Auth,
  Pricing,
  Help,
  Legal,
  Usage,
  Media,
  Brands,
  Thumbnail,
} from "./pages";
import { Editor } from "./editor";
import "./styles.css";

const nav: any[] = [
  ["home", "Home", House],
  ["projects", "Projects", Folder],
  ["media", "Media library", GalleryHorizontalEnd],
  ["brand", "Brand kits", Palette],
  ["exports", "Exports", Download],
  ["queue", "Processing queue", Layers3],
  ["usage", "Usage", ChartNoAxesColumn],
];
const more: any[] = [
  ["help", "Help & support", CircleHelp],
  ["settings", "Settings", Settings],
];
const titles = {
  ...Object.fromEntries([...nav, ...more].map(([k, v]) => [k, v])),
  home: "Dashboard",
  edit: "Video editor",
  project: "Project",
  thumbnail: "Thumbnail maker",
  pricing: "Plans & billing",
  profile: "Profile",
  admin: "Administration",
  terms: "Terms",
  privacy: "Privacy",
};
function App() {
  const [cfg, config] = useState<any>(),
    [state, set] = useState<any>(null),
    [boot, setBoot] = useState(true),
    [fatal, fail] = useState(""),
    [hash, route] = useState(location.hash),
    [popup, show] = useState(""),
    [spec, open] = useState<any>(),
    [msg, message] = useState(""),
    [q, query] = useState(""),
    [drawer, expand] = useState(false),
    [slim, collapse] = useState(false);
  const timer = useRef<any>(null);
  const toast = (s: string) => {
    message(s);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => message(""), 4500);
  };
  const refresh = async () => {
    const s = await api("state");
    set(s);
    return s;
  };
  const signout = async () => {
    if (
      !state.user.email &&
      !confirm(
        "This browser-only workspace cannot be reopened after signing out. Download your projects first. Sign out?",
      )
    )
      return;
    await post("logout");
    localStorage.setItem("signedout", "1");
    set(null);
    go("welcome");
  };
  useEffect(() => {
    const moved = () => {
      route(location.hash);
      expand(false);
      show("");
      window.scrollTo(0, 0);
    };
    const reject = (e) => {
      e.preventDefault();
      toast(e.reason?.message || "Something went wrong");
    };
    const shortcuts = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "k") {
        e.preventDefault();
        show("search");
      }
      if (e.key === "Escape") {
        show("");
        expand(false);
      }
    };
    window.addEventListener("hashchange", moved);
    window.addEventListener("unhandledrejection", reject);
    window.addEventListener("keydown", shortcuts);
    async function start() {
      const conf = await api("config");
      config(conf);
      let signedIn = conf.signedIn !== false;
      try {
        if (signedIn) await refresh();
      } catch (e) {
        if (e.status !== 401) throw e;
        signedIn = false;
      }
      if (
        !signedIn &&
        conf.local &&
        !localStorage.getItem("signedout") &&
        ["", "#/home"].includes(location.hash)
      ) {
        await post("local");
        await refresh();
      }
      setBoot(false);
    }
    start().catch((e) => fail(e.message));
    return () => {
      window.removeEventListener("hashchange", moved);
      window.removeEventListener("unhandledrejection", reject);
      window.removeEventListener("keydown", shortcuts);
    };
  }, []);
  const user = state?.user;
  useEffect(() => {
    document.documentElement.dataset.theme = user?.prefs.theme || "Dark";
  }, [user?.prefs.theme]);
  useEffect(() => {
    if (!user) return;
    const es = new EventSource("/api/events");
    let previous = "";
    es.onmessage = (ev) => {
      const rows = JSON.parse(ev.data);
      const signature = rows
        .map((r) => r.id + r.state)
        .sort()
        .join();
      if (previous !== signature) {
        previous = signature;
        refresh().catch((err) => {
          if (err.status === 401) set(null);
        });
      } else
        set((old) =>
          old
            ? {
                ...old,
                jobs: old.jobs.map((j) => ({
                  ...j,
                  ...rows.find((r) => r.id === j.id),
                })),
              }
            : old,
        );
    };
    return () => es.close();
  }, [user?.id]);
  if (boot) return <Load error={fatal} />;
  const [page, id, tab] = hash.replace(/^#\/?/, "").split("/");
  const current = page || "home";
  const context = { cfg, state, open, refresh, toast, signout };
  let body: any,
    standalone = false;
  if (["login", "register", "forgot", "reset", "verify"].includes(page)) {
    body = <Auth page={page} token={id} />;
    standalone = true;
  } else if (
    page === "welcome" ||
    (!state && !["terms", "privacy", "pricing"].includes(page))
  ) {
    body = <Welcome />;
    standalone = true;
  } else if (!state) {
    body = (
      <main className="landing">
        <Brand />
        {page === "pricing" ? <Pricing /> : <Legal page={page} />}
      </main>
    );
    standalone = true;
  } else
    switch (current) {
      case "projects":
        body = <Projects />;
        break;
      case "project":
        body = <Project id={id} />;
        break;
      case "edit":
        body = <Editor id={id} tab={tab} />;
        break;
      case "thumbnail":
        body = <Thumbnail id={id} />;
        break;
      case "exports":
      case "queue":
        body = <Queue all={page === "queue"} />;
        break;
      case "media":
        body = <Media />;
        break;
      case "brand":
        body = <Brands />;
        break;
      case "pricing":
        body = <Pricing />;
        break;
      case "settings":
      case "profile":
        body = <Account page={page} />;
        break;
      case "usage":
        body = <Usage />;
        break;
      case "privacy":
      case "terms":
        body = <Legal page={page} />;
        break;
      case "help":
        body = <Help />;
        break;
      case "admin":
        body = <Admin />;
        break;
      default:
        body = <Home />;
    }
  const links = (items) =>
    items.map(([k, label, I]) => (
      <a
        key={k}
        href={"#/" + k}
        className={
          current === k ||
          (k === "projects" && ["project", "edit", "thumbnail"].includes(page))
            ? "on"
            : ""
        }
        title={label}
        onClick={() => expand(false)}
      >
        <I />
        <span>{label}</span>
        {k === "queue" && state.jobs.some(active) && <i className="dot" />}
      </a>
    ));
  const cap = cfg.plans[user?.plan]?.[0],
    used = state?.stats.usage / 60;
  return (
    <Ctx.Provider value={context}>
      {standalone ? (
        <div key={hash}>{body}</div>
      ) : (
        <div
          className={
            "layout " +
            (drawer ? "drawer " : "") +
            (slim !== (page === "edit") ? "slim " : "") +
            (page === "edit" ? "editing" : "")
          }
        >
          {drawer && (
            <button
              className="shade"
              aria-label="Close menu"
              onClick={() => expand(false)}
            />
          )}
          <aside>
            <Brand />
            <button
              title="New project"
              className="primary new"
              onClick={() => {
                expand(false);
                open({});
              }}
            >
              <Plus />
              <span>New project</span>
            </button>
            <nav>
              {links(nav.slice(0, 5))}
              <hr />
              {links(nav.slice(5))}
              {user.role === "admin" && links([["admin", "Admin", Shield]])}
            </nav>
            <div className="bottom">
              <nav>{links(more)}</nav>
              <a href="#/pricing" className="plan">
                <div className="row between">
                  <strong>
                    <Crown size={17} />
                    {user.plan} plan
                  </strong>
                  <ArrowUpRight size={15} />
                </div>
                <progress max={cap} value={used} />
                <small>
                  {Math.ceil(used)} of {cap.toLocaleString("en-US")} min used
                </small>
              </a>
            </div>
          </aside>
          <div className="shell">
            <header>
              <div className="row">
                <Icon
                  i={innerWidth <= 900 ? Menu : PanelLeft}
                  label="Toggle sidebar"
                  onClick={() =>
                    innerWidth <= 900 ? expand(!drawer) : collapse(!slim)
                  }
                />
                <div className="divider" />
                <h3>{titles[current] || "Dashboard"}</h3>
              </div>
              <div className="row headRight">
                <button
                  className="search"
                  aria-label="Search projects"
                  onClick={() => {
                    query("");
                    show("search");
                  }}
                >
                  <Search />
                  <span>Search projects</span>
                  <kbd>Ctrl K</kbd>
                </button>
                <div className="bell">
                  <Icon
                    i={Bell}
                    label="Notifications"
                    onClick={() => {
                      show("notifications");
                      post("notices").then(refresh);
                    }}
                  />
                  {state.notices.some((n) => !n.seen) && <i className="dot" />}
                </div>
                <div className="divider" />
                <button
                  className="identity"
                  aria-label="Account"
                  onClick={() => show("account")}
                >
                  <b>
                    {user.name
                      .split(" ")
                      .slice(0, 2)
                      .map((s) => s[0])
                      .join("")
                      .toUpperCase()}
                  </b>
                  <ChevronDown size={14} />
                </button>
              </div>
            </header>
            <motion.main
              key={hash}
              initial={{ opacity: 0, y: 4 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.2 }}
            >
              {body}
            </motion.main>
          </div>
          {popup && (
            <Modal
              title={
                {
                  search: "Search projects",
                  notifications: "Notifications",
                  account: user.name,
                }[popup]
              }
              close={() => show("")}
            >
              <div className="stack">
                {popup === "search" ? (
                  <>
                    <input
                      placeholder="Search by project name"
                      autoFocus
                      value={q}
                      onChange={(e) => query(e.target.value)}
                    />
                    {state.projects
                      .filter((p) =>
                        p.name.toLowerCase().includes(q.toLowerCase()),
                      )
                      .map((p) => (
                        <a
                          className="btn between"
                          key={p.id}
                          href={"#/project/" + p.id}
                          onClick={() => show("")}
                        >
                          {p.name}
                          <ChevronRight />
                        </a>
                      ))}
                    {!state.projects.length && (
                      <p>Upload a video or try a sample to create a project.</p>
                    )}
                  </>
                ) : popup === "account" ? (
                  <>
                    <a href="#/profile" onClick={() => show("")}>
                      <UserRound />
                      Your profile
                    </a>
                    <a href="#/pricing">
                      <Crown />
                      Plans & billing
                    </a>
                    <a href="#/settings">
                      <Settings />
                      Settings
                    </a>
                    <a href="#/welcome">About ReelForge</a>
                    <button onClick={signout}>
                      <LogOut />
                      Sign out
                    </button>
                  </>
                ) : state.notices.length ? (
                  state.notices.map((n) => (
                    <div key={n.id}>
                      {n.message}
                      <small>{date(n.created)}</small>
                    </div>
                  ))
                ) : (
                  <p>You’re all caught up.</p>
                )}
              </div>
            </Modal>
          )}
          {spec && <UploadDialog spec={spec} close={() => open(undefined)} />}
        </div>
      )}
      {msg && (
        <div className="toast" role="alert" onClick={() => message("")}>
          {msg}
        </div>
      )}
    </Ctx.Provider>
  );
}
createRoot(document.getElementById("root")).render(<App />);
