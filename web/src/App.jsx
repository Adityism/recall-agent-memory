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
  Settings,
} from "lucide-react";
import { api, setProviderKey } from "./lib/api.js";
import { Icon, Login, Brand, Modal } from "./components/Common.jsx";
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
    [pending, setPending] = useState(null),
    [docs, sources] = useState([]),
    [doc, inspect] = useState(null);
  const [id, select] = useState(""),
    [inspector, right] = useState(false),
    [nav, left] = useState(innerWidth >= 810);
  const [runs, list] = useState([]),
    [current, choose] = useState(null),
    [baseline, second] = useState(null);
  const [draft, setDraft] = useState(""),
    [workflow, setWorkflow] = useState("general");
  const [guide, showGuide] = useState(false),
    [publicDemo, setPublicDemo] = useState(false),
    [accountMode, setAccountMode] = useState(false),
    [chatKind, setChatKind] = useState("auto"),
    [profileOpen, setProfileOpen] = useState(false),
    [liveKey, setLiveKey] = useState(false),
    [providerChoice, setProviderChoice] = useState("gemini"),
    [activeProvider, setActiveProvider] = useState(""),
    [modelSettings, setModelSettings] = useState(false);
  const live = home?.mode === "live" || !!home?.provider || liveKey;
  function clearKey() {
    setProviderKey("");
    setLiveKey(false);
    setActiveProvider("");
  }
  function prepareExample(text, scope) {
    if (busy) return;
    go("Chat");
    showGuide(false);
    setChatKind("research");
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
        clearKey();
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
    if (!h.account && innerWidth >= 1060) right(true);
    if (h.account) {
      setAccountMode(true);
      setProviderChoice(h.provider || "gemini");
    }
    select(preferred || ms.at(-1)?.runs[0]?.id);
  }
  useEffect(() => {
    api("demo")
      .then((d) => {
        setPublicDemo(d.enabled);
        setAccountMode(d.accounts);
      })
      .catch(() => {});
    task(() => refresh());
    const resize = () => {
      left(innerWidth >= 810);
      if (innerWidth < 1060) right(false);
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
    if (r.mode !== "live") runCompare("B2", r);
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
      if (!key) {
        setChatKind(home.account ? "auto" : "research");
        if (home.account) right(false);
      }
    });
  }
  async function send(turn) {
    if (busy) return false;
    setPending(turn.text);
    const request_id = crypto.randomUUID().replaceAll("-", "");
    let accepted = false;
    const ok = await task(async () => {
      const dest = sid || (await api("sessions", {})).id;
      const personLookup =
        home.account &&
        chatKind === "research" &&
        /^who is [a-z][a-z .'-]{0,40}\??$/i.test(turn.text);
      if (
        home.account &&
        (((chatKind !== "research" || turn.force_general) && !turn.research) ||
          personLookup)
      ) {
        const r = await api("sessions/" + dest + "/conversation", {
          text: turn.text,
          route: personLookup
            ? "workspace"
            : chatKind === "auto" && !turn.force_general
              ? "auto"
              : "general",
          workflow: turn.workflow || "general",
          use_memory: turn.use_memory !== false,
          request_id,
        });
        accepted = true;
        await refresh(dest, r.id);
        return;
      }
      const { research, use_memory, force_general, ...researchTurn } = turn;
      const r = await api("sessions/" + dest + "/messages", {
        ...researchTurn,
        request_id,
      });
      accepted = true;
      await refresh(dest, r.id);
    });
    setPending(null);
    return ok || accepted;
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
        error={
          publicDemo && error === "Sign in with your access key." ? "" : error
        }
        publicDemo={publicDemo}
        accountMode={accountMode}
        accountSubmit={(signup, values) =>
          task(async () => {
            await api(signup ? "account/register" : "account/login", values);
            setChatKind("auto");
            await refresh();
          })
        }
        startDemo={() =>
          task(async () => {
            await api("demo", {});
            await refresh();
          })
        }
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
  const kind = home.account ? chatKind : "research";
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
                {home.memories.filter((m) => m.status === "active").length +
                  (home.facts?.length || 0)}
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
          {home.account ? (
            <button
              className="profile-link"
              onClick={() => setProfileOpen(true)}
            >
              <b>{home.name}</b>
            </button>
          ) : (
            <b>{home.name}</b>
          )}
          <small>{home.workspace}</small>
        </div>
        {import.meta.env.VITE_RELEASE !== "yes" && (
          <Icon
            title="Sign out"
            onClick={() =>
              task(async () => {
                await api("logout", {});
                clearKey();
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
          {(publicDemo || home.account) && (
            <Icon
              title="Settings"
              onClick={() => setModelSettings(true)}
              extra={!live ? "connect-indicator" : ""}
            >
              <Settings />
            </Icon>
          )}
          <Icon title="Quick guide" onClick={() => showGuide(true)}>
            <CircleHelp />
          </Icon>
          {isChat && (
            <>
              <span className="sep" />
              <Icon
                title="Toggle inspector"
                disabled={!active}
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
                  pending,
                  send,
                  busy,
                  resume,
                  open,
                  select,
                  active,
                  compare,
                  showInspector: right,
                  home,
                  kind,
                  setChatKind,
                  connectModel: () => setModelSettings(true),
                  go,
                  workflow,
                  setWorkflow,
                  draft,
                  setDraft,
                }}
              />
              {inspector && active && (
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
                <Memory
                  {...{ home, update, go, openChat, busy }}
                  addFact={(text) =>
                    task(async () => {
                      await api("account/facts", { text });
                      await refresh(sid);
                    })
                  }
                  deleteFact={(id) =>
                    task(async () => {
                      await api("account/facts/" + id, undefined, "DELETE");
                      await refresh(sid);
                    })
                  }
                />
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
      {profileOpen && (
        <Modal title="Your profile" close={() => setProfileOpen(false)}>
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              const name = e.target.name.value.trim();
              task(async () => {
                await api("account/profile", { name }, "PATCH");
                await refresh(sid);
                setProfileOpen(false);
              });
            }}
          >
            <label>
              Display name
              <input
                name="name"
                defaultValue={home.name}
                minLength={2}
                maxLength={60}
                required
              />
            </label>
            <button className="primary" disabled={busy}>
              Save profile
            </button>
          </form>
        </Modal>
      )}
      {modelSettings && (
        <Modal title="Model settings" close={() => setModelSettings(false)}>
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              const key = e.target.providerKey.value.trim();
              if (home.account) {
                task(async () => {
                  await api(
                    "account/model",
                    { provider: providerChoice, key },
                    "PUT",
                  );
                  await refresh(sid);
                  setModelSettings(false);
                });
                return;
              }
              setProviderKey(key, providerChoice);
              setActiveProvider(providerChoice);
              setLiveKey(true);
              setModelSettings(false);
            }}
          >
            <p>
              Choose a provider and use your own API key. Offline mode remains
              free.
            </p>
            <label>
              Model provider
              <select
                value={providerChoice}
                onChange={(e) => setProviderChoice(e.target.value)}
              >
                <option value="gemini">Google Gemini · 3.1 Flash-Lite</option>
                <option value="openai">OpenAI · GPT-4.1 mini</option>
              </select>
            </label>
            <label>
              {providerChoice === "gemini"
                ? "Gemini API key"
                : "OpenAI API key"}
              <input
                key={providerChoice}
                name="providerKey"
                type="password"
                autoComplete="off"
                placeholder={
                  providerChoice === "gemini"
                    ? "Enter your Google AI Studio key"
                    : "sk-…"
                }
                minLength={24}
                maxLength={512}
                required
              />
            </label>
            <small>
              {providerChoice === "gemini"
                ? "Gemini supports free-tier usage subject to Google’s limits."
                : "OpenAI usage is billed to your provider account."}{" "}
              {home.account
                ? " Your key is encrypted on the server and retained with your account until you remove it. It is transmitted only to the selected model provider when needed."
                : " The key stays in tab memory and is never saved by Recall."}{" "}
              Do not submit confidential information.
            </small>
            <button className="primary" type="submit">
              Use live AI
            </button>
            <button
              type="button"
              onClick={() => {
                if (home.account)
                  task(async () => {
                    await api("account/model", undefined, "DELETE");
                    await refresh(sid);
                    setModelSettings(false);
                  });
                else {
                  clearKey();
                  setModelSettings(false);
                }
              }}
            >
              {home.account
                ? "Remove saved key · use offline research"
                : "Use offline demo"}
            </button>
          </form>
        </Modal>
      )}
      {guide && (
        <Guide
          close={() => showGuide(false)}
          pick={prepareExample}
          live={live}
        />
      )}
      {doc && <SourceModal doc={doc} open={open} close={() => inspect(null)} />}
    </main>
  );
}

export { App };
