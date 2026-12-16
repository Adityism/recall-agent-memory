import React from "react";
import { useState, useEffect } from "react";
import {
  X,
  ChartNoAxesColumn,
  Download,
  Plus,
  MessageSquare,
  Layers,
  Files,
  Columns2,
  LogOut,
  ChevronRight,
  PanelLeft,
  PanelRight,
  FileText,
  Workflow,
  LoaderCircle,
  Menu,
  CircleHelp,
} from "lucide-react";
import { api } from "./lib/api.js";
import { Icon, Login, Brand } from "./components/Common.jsx";
import { Inspector } from "./components/Inspector.jsx";
import { Guide } from "./components/Examples.jsx";
import { Chat } from "./views/Chat.jsx";
import { Memory } from "./views/Memory.jsx";
import { Sources, SourceModal } from "./views/Sources.jsx";
import { Compare } from "./views/Compare.jsx";
import { Benchmark } from "./views/Benchmark.jsx";

const views = {
  Chat: MessageSquare,
  Memory: Layers,
  Sources: Files,
  "Compare runs": Columns2,
  Benchmark: ChartNoAxesColumn,
};
function App() {
  const [home, setHome] = useState(),
    [busy, lock] = useState(false),
    [error, warn] = useState(""),
    [page, setPage] = useState("Chat");
  const [sid, chat] = useState(""),
    [messages, show] = useState([]),
    [docs, sources] = useState([]),
    [doc, inspect] = useState(null);
  const [id, select] = useState(""),
    [inspector, right] = useState(innerWidth >= 1060),
    [nav, left] = useState(innerWidth >= 810);
  const [runs, list] = useState([]),
    [current, choose] = useState(null),
    [baseline, second] = useState(null);
  const [draft, setDraft] = useState(""),
    [workflow, setWorkflow] = useState("general");
  const [guide, showGuide] = useState(false);
  function prepareExample(text, scope) {
    if (busy) return;
    go("Chat");
    showGuide(false);
    setDraft(text);
    if (scope) setWorkflow(scope);
    requestAnimationFrame(() => document.getElementById("message")?.focus());
  }
  const active = messages.flatMap((m) => m.runs).find((r) => r.id === id);
  async function task(fn) {
    if (busy) return false;
    lock(true);
    warn("");
    try {
      await fn();
      return true;
    } catch (e) {
      if (e.status === 401) {
        setHome(null);
        showGuide(false);
        show([]);
        sources([]);
        list([]);
        choose(null);
        second(null);
        inspect(null);
        chat("");
        setDraft("");
        setPage("Chat");
      }
      warn(e.message);
      return false;
    } finally {
      lock(false);
    }
  }
  async function refresh(target, preferred) {
    let h = await api("home");
    const key = target || h.sessions[0]?.id;
    const [ms, ds, rs] = await Promise.all([
      key ? api("sessions/" + key) : [],
      api("sources"),
      api("runs"),
    ]);
    sources(ds);
    show(ms);
    list(rs);
    chat(key);
    setHome(h);
    select(preferred || ms.at(-1)?.runs[0]?.id);
  }
  useEffect(() => {
    task(() => refresh());
    const resize = () => {
      left(innerWidth >= 810);
      right(innerWidth >= 1060);
    };
    window.addEventListener("resize", resize);
    return () => window.removeEventListener("resize", resize);
  }, []);
  const open = (key) => {
    let d = docs.find((d) => d.id === key);
    if (d) inspect(d);
    else warn("This source is no longer available.");
  };
  function go(name) {
    if (busy) return;
    if (innerWidth < 810) left(false);
    if (innerWidth < 1060) right(false);
    if (name === "Compare runs")
      pickRun(active?.answer ? active.id : runs[0]?.id);
    setPage(name);
  }
  function pickRun(key) {
    second(null);
    if (!key) {
      choose(null);
      return;
    }
    task(async () => choose(await api("runs/" + key)));
  }
  function compare(r) {
    if (busy) return;
    setPage("Compare runs");
    choose(r);
    second(null);
    if (home.mode === "offline") runCompare("B2", r);
  }
  function runCompare(config, r = current) {
    if (busy) return;
    second(null);
    task(async () =>
      second(await api("runs/" + r.id + "/compare", { config })),
    );
  }
  function openChat(key) {
    go("Chat");
    task(async () => {
      const dest = key || (await api("sessions", {})).id;
      await refresh(dest);
      setWorkflow("general");
      setDraft("");
    });
  }
  function send(turn) {
    return task(async () => {
      let dest = sid || (await api("sessions", {})).id;
      const r = await api("sessions/" + dest + "/messages", {
        ...turn,
        request_id: Array.from(
          crypto.getRandomValues(new Uint8Array(16)),
          (v) => v.toString(16).padStart(2, "0"),
        ).join(""),
      });
      await refresh(dest, r.id);
    });
  }
  const resume = (key) =>
    task(async () => {
      await api("runs/" + key + "/resume", {});
      await refresh(sid, key);
    });
  const update = (key, action, style) =>
    task(async () => {
      await api(
        "memory/" + key,
        action === "delete" ? undefined : { action, style },
        action === "delete" ? "DELETE" : "PATCH",
      );
      await refresh(sid);
      choose(null);
      second(null);
    });
  if (home === undefined && !error)
    return (
      <div className="login">
        <LoaderCircle className="spin" />
      </div>
    );
  if (!home)
    return (
      <Login
        error={error}
        busy={busy}
        submit={(key) =>
          task(async () => {
            await api("login", { key });
            await refresh();
          })
        }
      />
    );
  const isChat = page === "Chat";
  const menu = (
    <>
      <div className="row spread">
        <Brand />
        <Icon title="Collapse navigation" onClick={() => left(false)}>
          <PanelLeft />
        </Icon>
      </div>
      <button
        className="primary new"
        disabled={busy}
        onClick={() => openChat()}
      >
        <Plus />
        New chat
      </button>
      <nav>
        {Object.entries(views).map(([name, Glyph]) => (
          <button
            key={name}
            aria-current={page === name ? "page" : undefined}
            className={page === name ? "active" : ""}
            onClick={() => go(name)}
          >
            <Glyph />
            {name}
            {name === "Memory" && (
              <span className="count">
                {home.memories.filter((m) => m.status === "active").length}
              </span>
            )}
          </button>
        ))}
      </nav>
      <hr />
      <div className="caption">Recent chats</div>
      <div className="chats">
        {home.sessions.map((s) => (
          <button
            key={s.id}
            className={sid === s.id && isChat ? "selected" : ""}
            onClick={() => openChat(s.id)}
          >
            <MessageSquare />
            <span>{s.title}</span>
          </button>
        ))}
      </div>
      {import.meta.env.VITE_RELEASE === "yes" && (
        <div className="release">
          <a href="/review/">
            <FileText />
            Guide & offline tour
          </a>
          <a href="/download/agent-memory.zip" download>
            <Download />
            Download project
          </a>
          <a href="/download/report.pdf" target="_blank" rel="noreferrer">
            <FileText />
            Research report
          </a>
        </div>
      )}
      <div className="account row">
        <div className="avatar">
          {home.name
            .split(" ")
            .map((x) => x[0])
            .slice(0, 2)
            .join("")}
        </div>
        <div className="grow">
          <b>{home.name}</b>
          <small>{home.workspace}</small>
        </div>
        {import.meta.env.VITE_RELEASE !== "yes" && (
          <Icon
            title="Sign out"
            onClick={() =>
              task(async () => {
                await api("logout", {});
                location.reload();
              })
            }
          >
            <LogOut />
          </Icon>
        )}
      </div>
    </>
  );
  const trace = (
    <>
      <div className="row spread">
        <h3 className="row">
          <Workflow />
          Run inspector
        </h3>
        <Icon title="Close inspector" onClick={() => right(false)}>
          <X />
        </Icon>
      </div>
      <Inspector r={active} open={open} compare={() => compare(active)} />
    </>
  );
  return (
    <main
      onKeyDown={(e) => {
        if (
          e.key === "Escape" &&
          !doc &&
          !document.querySelector("dialog[open]")
        ) {
          if (innerWidth < 810) left(false);
          if (innerWidth < 1060) right(false);
        }
      }}
    >
      {nav && (
        <>
          <button
            className="backdrop nav-back"
            aria-label="Dismiss menu"
            onClick={() => left(false)}
          />
          <aside className="sidebar">{menu}</aside>
        </>
      )}
      <section className="workspace">
        <header className="row">
          {!nav && (
            <Icon title="Open navigation" onClick={() => left(true)}>
              <Menu />
            </Icon>
          )}
          <div className="crumb row">
            {isChat ? (
              <>
                <span>Chat</span>
                <ChevronRight />
                <b>
                  {home.sessions.find((s) => s.id === sid)?.title || "New chat"}
                </b>
              </>
            ) : (
              <b>{page}</b>
            )}
          </div>
          <div className="mode row">
            <i />
            {home.mode === "offline" ? "Offline demo" : "Live model"}
          </div>
          <button
            className="guide-open"
            aria-label="Quick guide"
            title="Quick guide"
            onClick={() => showGuide(true)}
            disabled={busy}
          >
            <CircleHelp />
            <span>Guide</span>
          </button>
          {isChat && (
            <>
              <span className="sep" />
              <Icon
                title="Toggle inspector"
                extra={inspector ? "toggled" : ""}
                onClick={() => right(!inspector)}
              >
                <PanelRight />
              </Icon>
            </>
          )}
        </header>
        {error && (
          <div className="error row" role="alert">
            {error}
            <Icon title="Dismiss" onClick={() => warn("")}>
              <X />
            </Icon>
          </div>
        )}
        <div className="body">
          {isChat ? (
            <>
              <Chat
                key={sid}
                {...{
                  prepareExample,
                  messages,
                  send,
                  busy,
                  resume,
                  open,
                  select,
                  active,
                  compare,
                  showInspector: right,
                  home,
                  go,
                  workflow,
                  setWorkflow,
                  draft,
                  setDraft,
                }}
              />
              {inspector && (
                <>
                  <button
                    className="backdrop inspector-back"
                    aria-label="Dismiss inspector"
                    onClick={() => right(false)}
                  />
                  <aside className="right">{trace}</aside>
                </>
              )}
            </>
          ) : (
            <div className="scroll">
              {page === "Memory" ? (
                <Memory {...{ home, update, go, openChat, busy }} />
              ) : page === "Sources" ? (
                <Sources {...{ docs, open }} />
              ) : page === "Benchmark" ? (
                <Benchmark />
              ) : (
                <Compare
                  {...{
                    runs,
                    current,
                    choose: pickRun,
                    compare: runCompare,
                    baseline,
                    busy,
                    open,
                  }}
                />
              )}
            </div>
          )}
        </div>
      </section>
      {guide && (
        <Guide
          close={() => showGuide(false)}
          pick={prepareExample}
          live={home.mode === "live"}
        />
      )}
      {doc && <SourceModal doc={doc} open={open} close={() => inspect(null)} />}
    </main>
  );
}

export { App };
