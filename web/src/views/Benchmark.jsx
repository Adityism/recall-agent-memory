import React from "react";
import { useState, useEffect } from "react";
import { TriangleAlert, LoaderCircle } from "lucide-react";
import { configs } from "../lib/format.js";
import { Inspector } from "../components/Inspector.jsx";
import { SourceModal } from "./Sources.jsx";

function Benchmark({ archive = null, initialCase = "temporal-compare-1" }) {
  const [summary, setSummary] = useState(null),
    [key, select] = useState(initialCase),
    [other, setOther] = useState("B2"),
    [data, setData] = useState(null),
    [doc, inspect] = useState(null),
    [error, warn] = useState(false),
    [failOnly, toggle] = useState(false);
  useEffect(() => {
    if (archive) {
      setSummary(archive.index);
      setData(archive[key]);
      return;
    }
    let active = true;
    setData(null);
    warn(false);
    Promise.all([
      fetch("/study/index.json").then((r) => r.json()),
      fetch("/study/" + key + ".json").then((r) => r.json()),
    ])
      .then(([s, c]) => {
        if (active) {
          setSummary(s);
          setData(c);
        }
      })
      .catch(() => {
        if (active) warn(true);
      });
    return () => {
      active = false;
    };
  }, [key, archive]);
  if (error)
    return (
      <div className="empty">
        <TriangleAlert />
        <p>Could not load the published offline traces.</p>
      </div>
    );
  if (!summary)
    return (
      <div className="empty">
        <LoaderCircle className="spin" />
      </div>
    );
  const systems = summary.summary;
  const cases = Object.keys(summary.cases).sort();
  const ids = (name, failed) =>
    cases.filter((id) => !failed || summary.cases[id][name].length > 0);
  function change(name, failed) {
    setOther(name);
    toggle(failed);
    const filtered = ids(name, failed);
    if (filtered.length && !filtered.includes(key)) select(filtered[0]);
  }
  const options = ids(other, failOnly);
  return (
    <div className="page compare benchmark">
      <div className="spread row wrap">
        <h1>Agent Memory Benchmark</h1>
        <span className="badge">Offline results</span>
      </div>
      <p>96 held-out cases · 3 trials per system · Deterministic simulation</p>
      <div className="card chart">
        <div className="spread row">
          <h3>Grounded task success</h3>
          <small>Passed / 288</small>
        </div>
        {["S1", "B0", "B1", "B2", "B3"].map((id) => {
          const row = systems.find((r) => r.config === id);
          return (
            <div className="bar" key={id}>
              <span>
                <b>{id}</b> {configs[id]}
              </span>
              <progress aria-label={configs[id]} max={288} value={row.passed} />
              <strong>{((100 * row.passed) / 288).toFixed(1)}%</strong>
              <small>{row.passed} / 288</small>
            </div>
          );
        })}
      </div>
      <div className="row spread wrap">
        <h2>Explore trial 1</h2>
        <small>
          {options.length} of {cases.length} cases
        </small>
      </div>
      <div className="row wrap controls">
        <label>
          Compare S1 with
          <select
            value={other}
            onChange={(e) => change(e.target.value, failOnly)}
          >
            {Object.entries(configs)
              .filter(([k]) => k !== "S1")
              .map(([k, v]) => (
                <option key={k} value={k}>
                  {k} · {v}
                </option>
              ))}
          </select>
        </label>
        <label>
          Case
          <select value={key} onChange={(e) => select(e.target.value)}>
            {options.map((id) => (
              <option key={id}>{id}</option>
            ))}
          </select>
        </label>
        <label className="row">
          <input
            type="checkbox"
            checked={failOnly}
            onChange={(e) => change(other, e.target.checked)}
          />
          Failures only
        </label>
      </div>
      {!options.length ? (
        <p>This system passed all first trials.</p>
      ) : !data ? (
        <div className="empty">
          <LoaderCircle className="spin" />
        </div>
      ) : (
        <>
          <p className="question-title">{data.question}</p>
          <div className="duo">
            {["S1", other].map((id) => {
              const r = data.runs[id];
              return (
                <div className="card" key={id}>
                  <div className="spread row">
                    <h3>
                      {id} · {configs[id]}
                    </h3>
                    <span
                      className={
                        "badge " + (r.failed.length ? "amber" : "green")
                      }
                    >
                      {r.failed.length ? "Failed" : "Passed"}
                    </span>
                  </div>
                  <p className="result">{r.answer.text}</p>
                  {!!r.failed.length && (
                    <p className="notice">
                      Failed checks · {r.failed.join(", ")}
                    </p>
                  )}
                  <Inspector r={r} open={inspect} compact />
                </div>
              );
            })}
          </div>
        </>
      )}
      {doc && data?.docs[doc] && (
        <SourceModal
          doc={data.docs[doc]}
          close={() => inspect(null)}
          open={inspect}
        />
      )}
    </div>
  );
}

export { Benchmark };
