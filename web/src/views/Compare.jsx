import React from "react";
import { useState } from "react";
import { Columns2, LoaderCircle } from "lucide-react";
import { configs } from "../lib/format.js";
import { Inspector } from "../components/Inspector.jsx";

function Compare({ runs, current, choose, compare, baseline, busy, open }) {
  const [config, set] = useState("B2");
  if (busy && !current)
    return (
      <div className="empty" role="status">
        <LoaderCircle className="spin" />
        <p>Loading the selected run…</p>
      </div>
    );
  if (!runs.length || !current)
    return (
      <div className="empty">
        <Columns2 />
        <h3>No runs to compare</h3>
        <p>Ask a policy question in Chat first.</p>
      </div>
    );
  return (
    <div className="page compare">
      <h1>Compare runs</h1>
      <p>Compare the original run with a new run using current memory.</p>
      <label>
        Question
        <select
          disabled={busy}
          value={current.id}
          onChange={(e) => choose(e.target.value)}
        >
          {runs.map((r) => (
            <option key={r.id} value={r.id}>
              {r.text}
            </option>
          ))}
        </select>
      </label>
      <div className="row choose">
        <select
          disabled={busy}
          aria-label="Comparison system"
          value={config}
          onChange={(e) => {
            set(e.target.value);
          }}
        >
          {Object.entries(configs).map(([id, name]) => (
            <option key={id} value={id}>
              {id} · {name}
            </option>
          ))}
        </select>
        <button
          disabled={busy}
          className="primary"
          onClick={() => compare(config)}
        >
          {busy ? <LoaderCircle className="spin" /> : <Columns2 />}Compare
        </button>
      </div>
      <div className="duo">
        {[current, baseline].map((r, i) =>
          r && (i === 0 || r.config === config) ? (
            <div className="card" key={i}>
              <div className="subhead">
                {i ? "Comparison" : "Original"} · {r.mode}
              </div>
              <h2>
                {r.config} · {configs[r.config]}
              </h2>
              <p className="result">{r.answer?.text}</p>
              {r.rejected?.length > 0 && (
                <p className="notice">
                  Rejected {[...new Set(r.rejected)].join(", ")}
                </p>
              )}
              <Inspector {...{ r, open }} compact />
            </div>
          ) : (
            <div key={i} className="card empty">
              <Columns2 />
              <h3>{busy ? "Running…" : "Choose a system"}</h3>
              <p>Compare the same question and dates.</p>
            </div>
          ),
        )}
      </div>
    </div>
  );
}

export { Compare };
