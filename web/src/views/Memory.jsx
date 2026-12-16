import React from "react";
import { useState } from "react";
import {
  Layers,
  Globe2,
  BriefcaseBusiness,
  Trash2,
  Pencil,
  Power,
} from "lucide-react";
import { date, cap, styles, workflows } from "../lib/format.js";
import { Modal } from "../components/Common.jsx";

function Memory({ home, update, busy }) {
  const [edit, set] = useState(null);
  const [style, pick] = useState(styles[0]);
  const mem = home.memories.filter((m) => m.status !== "confirmed");
  return (
    <div className="page">
      <h1>Memory</h1>
      <p>Review the response styles Recall carries across chats.</p>
      {!mem.length && (
        <div className="empty">
          <Layers />
          <h3>No memories yet</h3>
          <p>Try “Use three bullets by default” in a new chat.</p>
        </div>
      )}
      {mem.map((m) => (
        <div className="card memory" key={m.id}>
          <div className="row">
            <div className="tile">
              {m.scope === "global" ? <Globe2 /> : <BriefcaseBusiness />}
            </div>
            <div className="grow">
              <small>
                {m.scope === "global" ? "Global default" : workflows[m.scope]}
              </small>
              <h3>{m.style}</h3>
            </div>
            <span className={"badge " + (m.status === "active" ? "green" : "")}>
              {cap(m.status)}
            </span>
          </div>
          <p>
            {m.start
              ? "Effective " + date(m.start)
              : "Suggested " + date(m.recorded)}
            {m.stop ? " – " + date(m.stop) : ""} · Source message{" "}
            <code>{m.source.slice(0, 8)}</code>
          </p>
          <div className="row wrap">
            {m.status === "pending" && (
              <button
                className="primary"
                onClick={() => update(m.id, "confirm")}
              >
                Confirm
              </button>
            )}
            {m.status === "active" && (
              <button
                className="border"
                onClick={() => {
                  pick(m.style);
                  set({ ...m, action: "edit" });
                }}
              >
                <Pencil />
                Edit
              </button>
            )}
            {["active", "pending"].includes(m.status) && (
              <button className="border" onClick={() => update(m.id, "revoke")}>
                <Power />
                Revoke
              </button>
            )}
            <button
              className="flat danger"
              onClick={() => set({ ...m, action: "delete" })}
            >
              <Trash2 />
              Delete
            </button>
          </div>
        </div>
      ))}
      {edit && (
        <Modal
          title={edit.action === "edit" ? "Edit style" : "Delete preference?"}
          close={() => set(null)}
        >
          <div className="stack">
            {edit.action === "edit" ? (
              <label>
                Response style
                <select value={style} onChange={(e) => pick(e.target.value)}>
                  {styles.map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </select>
              </label>
            ) : (
              <p>
                This removes the source message and all edits to this
                preference. To prevent replay, it also clears affected
                questions, answers, comparisons and interrupted runs. Other
                preferences stay in place.
              </p>
            )}
            <button
              disabled={busy}
              className={"primary " + (edit.action === "delete" ? "red" : "")}
              onClick={async () => {
                await update(edit.id, edit.action, style);
                set(null);
              }}
            >
              {edit.action === "edit" ? "Save changes" : "Delete preference"}
            </button>
          </div>
        </Modal>
      )}
    </div>
  );
}

export { Memory };
