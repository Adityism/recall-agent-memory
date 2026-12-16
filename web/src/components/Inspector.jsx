import React from "react";
import {
  Columns2,
  ChevronRight,
  ChevronDown,
  ArrowUpRight,
  Workflow,
  ShieldCheck,
  BookOpen,
  GitBranch,
} from "lucide-react";
import { configs, cap, tools } from "../lib/format.js";
import { Status } from "./Common.jsx";

function Inspector({ r, open, compare, compact = false }) {
  if (!r)
    return (
      <div className="empty">
        <Workflow />
        <h3>No run selected</h3>
        <p>Ask a policy question to see the tool calls and sources here.</p>
      </div>
    );
  const usage = r.usage;
  return (
    <div className="inspector">
      {compact && r.answer?.citations.length > 0 && (
        <div className="citation-links row wrap">
          {[
            ...new Set(
              r.answer.citations.map((c) => (typeof c === "string" ? c : c.id)),
            ),
          ].map((id) => (
            <button key={id} className="badge" onClick={() => open(id)}>
              {id}
              <ArrowUpRight />
            </button>
          ))}
        </div>
      )}
      <div className="spread row">
        <b className="row">
          <GitBranch />
          {cap(r.path || r.state)} path
        </b>
        <Status run={r} />
      </div>
      <div className="stats">
        <div>
          <small>Latency</small>
          <b>
            {Math.round(r.elapsed_ms || 0)} <small>ms</small>
          </b>
        </div>
        <div>
          <small>{usage?.estimated ? "Est. tokens" : "Tokens"}</small>
          <b>{usage ? usage.input + usage.output : "—"}</b>
        </div>
        <div>
          <small>Tool calls</small>
          <b>
            {r.events?.length || 0}
            <small> / 4</small>
          </b>
        </div>
      </div>
      <hr />
      <div className="subhead">Execution trace</div>
      <div className="trace">
        {r.events?.map((e, i) => {
          const [Glyph, title] = tools[e.tool];
          const sub =
            e.status !== "ok"
              ? cap(e.status) + " error"
              : e.step === 1
                ? r.preference?.style || "No saved style"
                : e.tool === "search_evidence"
                  ? e.ids.length + " sources found"
                  : e.tool === "lookup_policy_at_time"
                    ? e.ids.length + " versions found"
                    : e.ids[0] || "No match";
          return (
            <details key={i}>
              <summary>
                <span className={"node " + (e.status !== "ok" ? "warn" : "")}>
                  <Glyph />
                </span>
                <div>
                  <b>{title}</b>
                  <small>{sub}</small>
                </div>
                <ChevronRight />
              </summary>
              <div className="detail">
                <code>{e.tool}</code>
                <p>
                  {e.ms} ms · MCP · {e.status}
                </p>
                {Object.entries(e.args).map(([k, v]) => (
                  <p key={k}>
                    {cap(k)} · {[v].flat().join(", ")}
                  </p>
                ))}
                {e.ids.map((id) => (
                  <button className="link" key={id} onClick={() => open(id)}>
                    {id}
                    <ArrowUpRight />
                  </button>
                ))}
              </div>
            </details>
          );
        })}
        {r.answer && (
          <div className="trace-end">
            <span className={"node " + (r.check === "verified" ? "done" : "")}>
              <ShieldCheck />
            </span>
            <div>
              <b>Validate citations</b>
              <small>
                {r.rejected?.length
                  ? "Unsupported citations blocked"
                  : r.answer.citations.length === 0
                    ? "No factual claim released"
                    : r.answer.citations.length === 1
                      ? "1 citation verified"
                      : r.answer.citations.length + " citations verified"}
              </small>
            </div>
          </div>
        )}
      </div>
      {r.skill && (
        <>
          <hr />
          <div className="subhead">Active skill</div>
          <div className="skill row">
            <BookOpen />
            {r.skill.split("@")[0]} <small>v{r.skill.split("@")[1]}</small>
          </div>
        </>
      )}
      <details className="extra">
        <summary>
          Run details <ChevronDown />
        </summary>
        <p>
          {r.config} · {configs[r.config]}
        </p>
        <p>{r.model}</p>
        <p>
          {r.plan?.dates.join(" / ")}
          <br />
          Known by {r.plan?.known}
        </p>
        <p>
          {usage?.input ?? "—"} input · {usage?.output ?? "—"} output
        </p>
        <code>{r.id}</code>
      </details>
      {!compact && r.answer && (
        <button className="border wide" onClick={compare}>
          <Columns2 />
          Compare runs
        </button>
      )}
    </div>
  );
}

export { Inspector };
