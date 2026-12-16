import React from "react";
import { ArrowUpRight, FileText } from "lucide-react";
import { date } from "../lib/format.js";

function SourceCard({ d, open }) {
  return (
    <button className="source-card row" onClick={() => open(d.id)}>
      <span className="tile">
        <FileText />
      </span>
      <span>
        <b>
          {d.label} · {d.version}
        </b>
        <small>Effective {date(d.start).replace(", 2026", "")}</small>
      </span>
      <ArrowUpRight />
    </button>
  );
}
function Answer({ a, open }) {
  const docs = a.citations.filter(
    (d, i, arr) => arr.findIndex((s) => s.id === d.id) === i,
  );
  const paragraph = !a.text.startsWith("• ") && !a.text.includes("\n\n");
  const line = (text, i) => {
    const refs = paragraph ? docs : a.citations.slice(i, i + 1);
    const strong = a.claims[i]?.person;
    return (
      <div key={i} className="line">
        {strong && text.startsWith(strong) ? (
          <>
            <strong>{strong}</strong>
            {text.slice(strong.length)}
          </>
        ) : (
          text
        )}
        {refs.map((cite) => (
          <button
            key={cite.id}
            className="cite"
            aria-label={
              "Citation " + (docs.findIndex((d) => d.id === cite.id) + 1)
            }
            onClick={() => open(cite.id)}
          >
            {docs.findIndex((d) => d.id === cite.id) + 1}
          </button>
        ))}
      </div>
    );
  };
  return (
    <>
      {a.text.startsWith("• ") ? (
        <ul>
          {a.text.split("\n").map((t, i) => (
            <li key={i}>{line(t.slice(2), i)}</li>
          ))}
        </ul>
      ) : (
        a.text.split("\n\n").map(line)
      )}
      {docs.length > 0 && (
        <>
          <div className="small-title">
            Sources <span>{docs.length}</span>
          </div>
          <div className="source-cards">
            {docs.map((d) => (
              <SourceCard key={d.id} d={d} open={open} />
            ))}
          </div>
        </>
      )}
    </>
  );
}

export { Answer };
