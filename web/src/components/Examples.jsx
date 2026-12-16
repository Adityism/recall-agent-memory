import React from "react";
import {
  ArrowUpLeft,
  CalendarRange,
  GitFork,
  History,
  Plane,
  BriefcaseBusiness,
  Layers,
} from "lucide-react";
import { Modal } from "./Common.jsx";
import { qDemo } from "../lib/format.js";

const examples = [
  { title: "Compare dates", text: qDemo, icon: CalendarRange },
  { title: "Check a conflict", text: "Who approves access?", icon: GitFork },
  {
    title: "Find a correction",
    text: "Who approves hiring on February 20?",
    icon: History,
  },
  { title: "Check travel", text: "Who approves travel?", icon: Plane },
  {
    title: "Try finance",
    text: "Who approves spend?",
    icon: BriefcaseBusiness,
    workflow: "finance",
  },
  {
    title: "Save a preference",
    text: "Use three bullets by default.",
    icon: Layers,
    workflow: "general",
  },
];

function Suggestions({ pick, compact = false }) {
  const items = compact ? examples.slice(1, 4) : examples;
  return (
    <div
      className={compact ? "suggestions" : "examples"}
      role="group"
      aria-label="Example questions"
    >
      {items.map(({ title, text, icon: Glyph, workflow }) => (
        <button
          type="button"
          key={title}
          title={text}
          onClick={() => pick(text, workflow)}
        >
          <Glyph />
          {compact ? (
            title
          ) : (
            <span>
              <b>{title}</b>
              <small>{text}</small>
            </span>
          )}
          {!compact && <ArrowUpLeft />}
        </button>
      ))}
    </div>
  );
}

function Guide({ close, pick, live }) {
  return (
    <Modal title="Using Recall" close={close}>
      <p>
        Ask who approves a request at Northstar Labs, a fictional company. Open
        a numbered citation to check which policy applied on that date.
      </p>
      <div className="guide-steps">
        <p>
          <b>Memory</b> saves your answer style across chats. Choose a workflow
          to try a different style.
        </p>
        <p>
          <b>Compare</b> runs the same question with a second system.{" "}
          <b>Benchmark</b> shows recorded trials and failed checks.
        </p>
      </div>
      <h3>Try an example</h3>
      <p className="sample-note">
        Select a draft, then send it when ready.{" "}
        {live
          ? "Sending to the live model may incur charges."
          : "The offline demo uses fixed rules."}
      </p>
      <Suggestions pick={pick} />
    </Modal>
  );
}
export { Suggestions, Guide };
