import React from "react";
import { useState, useRef, useEffect } from "react";
import {
  Columns2,
  ChevronDown,
  ArrowUp,
  Globe2,
  BriefcaseBusiness,
  CalendarDays,
  Check,
  Layers,
  Copy,
  RotateCcw,
  Workflow,
  SlidersHorizontal,
  ArrowRight,
  LoaderCircle,
  GitBranch,
  ShieldCheck,
  Sparkles,
  Brain,
} from "lucide-react";
import { date, cap, workflows } from "../lib/format.js";
import { Icon, Modal } from "../components/Common.jsx";
import { Suggestions } from "../components/Examples.jsx";
import { MessageText } from "../components/MessageText.jsx";
import { Answer } from "../components/Answer.jsx";

function Composer({
  busy,
  send,
  clock,
  showSuggestions,
  prepareExample,
  draft,
  setDraft,
  workflow,
  setWorkflow,
  kind,
  setChatKind,
  account,
}) {
  const [remember, setRemember] = useState(true);
  const [settings, show] = useState(false),
    [opts, set] = useState({ fault: "none" });
  const active = opts.known_at || opts.valid_at || opts.fault !== "none";
  const submit = async (e) => {
    e.preventDefault();
    if (busy || !draft.trim()) return;
    const text = draft.trim();
    setDraft("");
    set({ fault: "none" });
    let ok = await send({
      text,
      workflow,
      use_memory: remember,
      ...(kind === "research" ? { ...opts, research: true } : {}),
    });
    if (!ok) setDraft((current) => current || text);
  };
  return (
    <div className="compose-wrap">
      {kind === "research" && showSuggestions && !draft && !active && !busy && (
        <Suggestions compact pick={prepareExample} />
      )}
      <form onSubmit={submit} className="composer">
        {active && (
          <button type="button" className="badge" onClick={() => show(true)}>
            Custom settings for this message
          </button>
        )}
        <textarea
          id="message"
          readOnly={busy}
          rows="2"
          maxLength={kind === "research" ? 900 : 8000}
          aria-label="Message"
          placeholder={
            kind === "research"
              ? "Ask about workplace policies or preferences…"
              : "Ask anything, or tell Recall what to remember…"
          }
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing)
              submit(e);
          }}
        />
        <div className="row">
          {account && (
            <select
              className="kind-select"
              aria-label="Chat mode"
              value={kind}
              onChange={(e) => setChatKind(e.target.value)}
            >
              <option value="auto">Auto</option>
              <option value="conversation">General chat</option>
              <option value="research">Verified research</option>
            </select>
          )}
          {account && kind !== "research" && (
            <button
              className={"memory-switch " + (remember ? "memory-on" : "")}
              type="button"
              onClick={() => setRemember(!remember)}
              aria-pressed={remember}
              title="Use relevant saved memories for general chat"
            >
              <Brain /> <span>Memory {remember ? "on" : "off"}</span>
            </button>
          )}
          {kind === "research" && (
            <>
              <div className="workflow">
                {workflow === "general" ? <Globe2 /> : <BriefcaseBusiness />}
                <select
                  aria-label="Workflow"
                  value={workflow}
                  onChange={(e) => setWorkflow(e.target.value)}
                >
                  {Object.entries(workflows).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
                <ChevronDown />
              </div>
              <Icon
                type="button"
                title="Run settings"
                extra={active ? "active" : ""}
                onClick={() => show(true)}
              >
                <SlidersHorizontal />
              </Icon>
            </>
          )}
          <button
            className="primary send"
            aria-label="Send message"
            disabled={busy || !draft.trim()}
          >
            {busy ? <LoaderCircle className="spin" /> : <ArrowUp />}
          </button>
        </div>
      </form>
      <div className="hint row">
        <CalendarDays />
        {kind === "research"
          ? "Workspace date · " + date(clock)
          : "Recall can make mistakes. Check important information."}
        <span>Enter to send · Shift + Enter for a new line</span>
      </div>
      {settings && (
        <Modal title="Next run" close={() => show(false)}>
          <div className="stack">
            <p>Leave dates blank to use the dates in your question.</p>
            {["valid_at", "known_at"].map((k) => (
              <label key={k}>
                {k === "valid_at" ? "Policy effective on" : "Evidence known by"}
                <input
                  type="date"
                  max={k === "known_at" ? clock : undefined}
                  value={opts[k] || ""}
                  onChange={(e) =>
                    set({ ...opts, [k]: e.target.value || undefined })
                  }
                />
              </label>
            ))}
            <label>
              Tool simulation
              <select
                value={opts.fault}
                onChange={(e) => set({ ...opts, fault: e.target.value })}
              >
                <option value="none">None</option>
                <option value="retry">Transient error and retry</option>
                <option value="pause">Pause at checkpoint</option>
                <option value="repeat">Repeated failure</option>
              </select>
            </label>
            <button className="primary" onClick={() => show(false)}>
              Done
            </button>
          </div>
        </Modal>
      )}
    </div>
  );
}
function Chat({
  messages,
  pending,
  prepareExample,
  send,
  busy,
  resume,
  open,
  select,
  compare,
  showInspector,
  home,
  go,
  workflow,
  setWorkflow,
  draft,
  setDraft,
  kind,
  setChatKind,
  connectModel,
}) {
  const end = useRef(),
    [copied, copy] = useState("");
  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [messages.length, pending]);
  return (
    <div className="chat">
      <div className="scroll">
        <div className="thread">
          {!messages.length && !pending && (
            <div className="welcome">
              <img alt="" src="/mark.svg" />
              <h1>
                {home.account
                  ? "Hello, " + home.name.split(" ")[0] + "."
                  : "What would you like to check?"}
              </h1>
              <p>
                {kind === "research"
                  ? "Explore a policy, verify evidence, or set a preference."
                  : "What would you like to work on today?"}
              </p>
              {kind !== "research" && home.account && !home.provider && (
                <button className="border" onClick={connectModel}>
                  Connect Gemini or OpenAI
                </button>
              )}
              {kind === "research" ? (
                <Suggestions pick={prepareExample} />
              ) : (
                <div
                  className="welcome-actions"
                  role="group"
                  aria-label="Start a conversation"
                >
                  <button
                    type="button"
                    className="starter-card"
                    onClick={() =>
                      prepareExample(
                        "Who approves spending now? Who approved it on February 20?",
                        "general",
                      )
                    }
                  >
                    <ShieldCheck aria-hidden="true" />
                    <span>
                      <b>Verify a change</b>
                      <small>Compare current and past policy</small>
                    </span>
                  </button>
                  <button
                    type="button"
                    className="starter-card"
                    onClick={() => {
                      setDraft("Remember that I prefer Python examples.");
                      requestAnimationFrame(() =>
                        document.getElementById("message")?.focus(),
                      );
                    }}
                  >
                    <Brain aria-hidden="true" />
                    <span>
                      <b>Remember my preferences</b>
                      <small>Personalize future answers</small>
                    </span>
                  </button>
                  <button
                    type="button"
                    className="starter-card"
                    onClick={() => setChatKind("research")}
                  >
                    <Sparkles aria-hidden="true" />
                    <span>
                      <b>Explore research</b>
                      <small>Try evidence-backed questions</small>
                    </span>
                  </button>
                </div>
              )}
            </div>
          )}
          {messages.map((m, i) => {
            const r = m.runs[0];
            return (
              <div className="turn" key={m.id}>
                {m.text && (
                  <div className="question">
                    <div>{m.text}</div>
                  </div>
                )}
                <div className="assistant">
                  <div className="row answer-head">
                    <img alt="" src="/mark.svg" />
                    <b>Recall</b>
                    {r && (
                      <button
                        className="path"
                        onClick={() => {
                          select(r.id);
                          showInspector(true);
                        }}
                      >
                        <GitBranch />
                        {cap(r.path || r.state)}
                      </button>
                    )}
                    {r?.answer?.style && r?.answer?.claims.length > 0 && (
                      <button
                        className="used-style"
                        onClick={() => go("Memory")}
                        title={
                          r.plan.override
                            ? "One-time style. Review saved preferences"
                            : "Review saved preferences"
                        }
                      >
                        <Layers />
                        {r.answer.style}
                        {r.plan.override ? " · once" : ""}
                      </button>
                    )}
                  </div>
                  <div className="reply">
                    {r?.answer ? (
                      <>
                        <Answer a={r.answer} open={open} />
                        <div className="actions row">
                          <Icon
                            title="Copy answer"
                            onClick={async () => {
                              try {
                                await navigator.clipboard.writeText(
                                  r.answer.text,
                                );
                                copy(m.id);
                              } catch {
                                copy("error-" + m.id);
                              }
                              setTimeout(() => copy(""), 1700);
                            }}
                          >
                            {copied === m.id ? <Check /> : <Copy />}
                          </Icon>
                          <Icon
                            title="Run again"
                            disabled={busy}
                            onClick={() =>
                              send({
                                research: true,
                                text: m.text,
                                workflow: r.plan.workflow,
                                known_at: r.plan.known,
                                valid_at:
                                  r.plan.dates.length === 1
                                    ? r.plan.dates[0]
                                    : undefined,
                              })
                            }
                          >
                            <RotateCcw />
                          </Icon>
                          <span className="sep" />
                          <button
                            className="flat"
                            onClick={() => {
                              select(r.id);
                              showInspector(true);
                            }}
                          >
                            <Workflow />
                            View trace
                          </button>
                          <button className="flat" onClick={() => compare(r)}>
                            <Columns2 />
                            Compare
                          </button>
                        </div>
                        {copied === "error-" + m.id && (
                          <small role="alert">
                            Copy unavailable. Select the answer to copy it
                            manually.
                          </small>
                        )}
                      </>
                    ) : r ? (
                      <div className="stack">
                        <p>
                          {r.state === "invalidated"
                            ? "This checkpoint expired when memory changed."
                            : "Run interrupted. Completed steps are saved."}
                        </p>
                        {r.state !== "invalidated" && (
                          <button
                            disabled={busy}
                            className="border"
                            onClick={() => resume(r.id)}
                          >
                            Resume run
                          </button>
                        )}
                      </div>
                    ) : (
                      <>
                        <MessageText text={m.response || ""} />
                        {m.receipt && (
                          <details className="context-receipt">
                            <summary>
                              <Brain />{" "}
                              {m.receipt.route === "workspace"
                                ? "Source receipt"
                                : "Context receipt"}
                            </summary>
                            {m.receipt.route === "workspace" ? (
                              <div className="receipt-links">
                                <p>
                                  Direct lookup in the fictional workspace. No
                                  model inference was used.
                                </p>
                                {m.receipt.source_ids.map((id) => (
                                  <button
                                    className="link"
                                    key={id}
                                    onClick={() => open(id)}
                                  >
                                    {id} <ArrowRight />
                                  </button>
                                ))}
                              </div>
                            ) : (
                              <>
                                <p>
                                  {m.receipt.history} prior turns ·{" "}
                                  {m.receipt.fact_ids.length} saved memories
                                  included · {m.receipt.withheld} withheld
                                </p>
                                {!m.receipt.memory_enabled && (
                                  <p>
                                    Saved memory was off for this answer. Chat
                                    history was still available.
                                  </p>
                                )}
                                {m.receipt.fact_ids.map((id) => (
                                  <div className="receipt-fact" key={id}>
                                    {home.facts?.find((f) => f.id === id)
                                      ?.fact || "Memory removed"}
                                  </div>
                                ))}
                                {m.receipt.styles.map((style) => (
                                  <div
                                    className="receipt-fact"
                                    key={style.scope}
                                  >
                                    {style.scope}: {style.style}
                                  </div>
                                ))}
                                <p>
                                  Records selected context, not hidden
                                  reasoning. General answers are not
                                  evidence-verified.
                                </p>
                                {m.receipt.memory_enabled && (
                                  <button
                                    className="link"
                                    disabled={busy}
                                    onClick={() =>
                                      send({
                                        text: m.text,
                                        workflow: "general",
                                        use_memory: false,
                                        force_general: true,
                                      })
                                    }
                                  >
                                    Ask again without saved memory{" "}
                                    <ArrowRight />
                                  </button>
                                )}
                              </>
                            )}
                          </details>
                        )}
                        <div className="actions row">
                          <Icon
                            title="Copy answer"
                            onClick={async () => {
                              try {
                                await navigator.clipboard.writeText(
                                  m.response || "",
                                );
                                copy(m.id);
                                setTimeout(() => copy(""), 1700);
                              } catch {
                                copy("error-" + m.id);
                              }
                            }}
                          >
                            {copied === m.id ? <Check /> : <Copy />}
                          </Icon>
                          {copied === "error-" + m.id && (
                            <small>Copy unavailable</small>
                          )}
                        </div>
                        {m.response?.includes("style") ||
                        m.response?.includes("Confirm") ? (
                          <button className="link" onClick={() => go("Memory")}>
                            Manage memory <ArrowRight />
                          </button>
                        ) : null}
                      </>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
          {pending && (
            <div className="turn pending-turn">
              <div className="question">
                <div>{pending}</div>
              </div>
              <div className="assistant">
                <div className="row answer-head">
                  <img alt="" src="/mark.svg" />
                  <b>Recall</b>
                </div>
                <div className="reply pending-reply" role="status">
                  <span className="pulse-dot" /> Preparing an answer…
                </div>
              </div>
            </div>
          )}
          <div ref={end} />
        </div>
      </div>
      <Composer
        {...{
          send,
          busy,
          clock: home.clock,
          showSuggestions: messages.length > 0,
          prepareExample,
          draft,
          setDraft,
          workflow,
          setWorkflow,
          kind,
          setChatKind,
          account: home.account,
        }}
      />
    </div>
  );
}

export { Chat };
