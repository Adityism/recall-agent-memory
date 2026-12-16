import React from "react";
import { useState } from "react";
import { ArrowUpRight, FileText, ArrowRight } from "lucide-react";
import { date, cap } from "../lib/format.js";
import { Modal } from "../components/Common.jsx";

function Sources({ docs, open }) {
  const [topic, filter] = useState("spend");
  return (
    <div className="page">
      <h1>Sources</h1>
      <p>Follow a policy through updates, corrections and forwarded copies.</p>
      <div className="row wrap tabs">
        {[...new Set(["spend", ...docs.map((d) => d.topic)])].map((k) => (
          <button
            key={k}
            aria-pressed={topic === k}
            onClick={() => filter(k)}
            className={k === topic ? "active" : ""}
          >
            {cap(k)}
          </button>
        ))}
      </div>
      {docs
        .filter((d) => d.topic === topic)
        .map((d) => (
          <div key={d.id} className="timeline">
            <small>{date(d.recorded)}</small>
            <button className="card" onClick={() => open(d.id)}>
              <div className="row">
                <FileText />
                <h3>
                  {d.label} · {d.version}
                </h3>
                <ArrowUpRight />
              </div>
              <p>{d.excerpt}</p>
              <span className={d.authority === 0 ? "badge amber" : "badge"}>
                {d.authority === 2
                  ? "Signed policy"
                  : !d.authority
                    ? "Forwarded copy"
                    : "Record"}
              </span>{" "}
              <small>Effective {date(d.start)}</small>
            </button>
          </div>
        ))}
      {!docs.length && <p>No sources available.</p>}
    </div>
  );
}
function SourceModal({ doc: d, close, open }) {
  return (
    <Modal title={d.label + " · " + d.version} close={close}>
      <div className="stack">
        <div className="row">
          <span className={"badge " + (d.authority === 2 ? "green" : "amber")}>
            {d.authority === 2
              ? "Signed policy"
              : d.authority
                ? "Record"
                : "Forwarded copy"}
          </span>
          <small>{d.actor}</small>
        </div>
        <blockquote>{d.excerpt}</blockquote>
        <dl>
          {[
            ["Effective from", date(d.start)],
            ["Recorded", date(d.recorded)],
            ["Source ID", d.id],
          ].map(([k, v]) => (
            <div key={k}>
              <dt>{k}</dt>
              <dd>{v}</dd>
            </div>
          ))}
        </dl>
        {d.replaces && (
          <button className="link" onClick={() => open(d.replaces)}>
            Replaces {d.replaces}
            <ArrowRight />
          </button>
        )}
        {!d.authority && (
          <p>A forwarding date does not change when a policy took effect.</p>
        )}
      </div>
    </Modal>
  );
}

export { Sources, SourceModal };
