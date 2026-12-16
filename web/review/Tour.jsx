import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowLeft,
  ArrowRight,
  ChevronRight,
  Download,
  Maximize2,
  Monitor,
  Printer,
} from "lucide-react";
import { Benchmark } from "../src/views/Benchmark.jsx";
import { Modal } from "../src/components/Common.jsx";

const { images, archive } = JSON.parse(
  document.getElementById("records").textContent,
);
const steps = [
  {
    image: "desktop",
    label: "Ask about two dates",
    title: "Who approves spending now?",
    intro:
      "Recall is a workplace assistant and a test suite for its memory. You play Priya at a fictional company. Today is March 12, 2026. A colleague just forwarded an outdated policy.",
    action:
      "In Chat, start a new conversation and ask the question below. The seeded conversation already shows the result.",
    prompt: "Who approves spend now? Who approved it on February 20?",
    outcome:
      "Ravi approves spending now. Maya was responsible on February 20. Each name links to the policy that supports it. The third bullet explains why the forwarded copy lost.",
    insight:
      "Two checks happen independently. The dates decide whose name to cite. Priya’s saved preference decides how to format the reply.",
  },
  {
    image: "sources",
    label: "Follow the evidence",
    title: "The latest email can be wrong",
    intro:
      "A policy has two clocks. Its effective date says when the rule applied. Its recorded date says when the assistant could first have known about it.",
    action:
      "Choose Sources → Spend. Open the March 10 forward, then the March 1 signed policy. Switch to Hiring for a correction recorded after its effective date.",
    prompt:
      "Who approves hiring on February 20?\nWho approves hiring as of February 20?",
    outcome:
      "Send these separately. The first returns Ada because the correction took effect February 15. The second returns Jon because the workspace only learned of the change on March 7.",
    insight:
      "In this demo, “as of” moves the knowledge cutoff too. The sliders beside the workflow menu let you set either date explicitly.",
  },
  {
    image: "memory",
    label: "Change a preference",
    title: "One person, two response styles",
    intro:
      "A personal preference controls formatting. It cannot change who is authorized to approve spending. The seeded account has two active preferences.",
    action:
      "In separate chats, save the two preferences below. Ask “Who approves spend?” in General and again with Finance review selected.",
    prompt:
      "Use three bullets by default.\nGive me detailed answers for finance reviews.",
    outcome:
      "General uses three bullets. Finance gives a longer explanation. Add “Just this time use a paragraph” to a question to override both. A later question returns to the saved style.",
    insight:
      "In Memory, edit or revoke a style before trying deletion. Deleting removes the source, its edits and dependent runs. It also clears interrupted runs. Use a disposable demo for this step.",
  },
  {
    image: "comparison",
    label: "Compare two runs",
    title: "Retrieval can succeed and the task can fail",
    intro:
      "Static retrieval can find all the relevant documents and still select an old one. The citation check can stop that answer from reaching a user.",
    action:
      "Choose Compare under the opening answer. Compare S1 with B2 · Static RAG. Expand Search evidence in both traces and inspect the source IDs.",
    prompt: "S1 · time-aware memory     ↔     B2 · static retrieval",
    outcome:
      "S1 answers both dates. B2 proposes the forward and the verifier withholds the unsupported answer. The word “Blocked” describes the citation decision.",
    insight:
      "Compare runs executes against current preferences. Benchmark replays the archived study. A verified citation does not guarantee a passing task if the style or another requirement was wrong.",
  },
  {
    image: "recovered",
    label: "Recover a failed lookup",
    title: "Resume from a checkpoint",
    intro:
      "The controller records each tool attempt. It can resume after a temporary failure while keeping the original user and workspace boundaries.",
    action:
      "Open a new chat. Choose the sliders → Tool simulation → Pause at checkpoint → Done. Send the question below, then click Resume run.",
    prompt: "Who approves travel?",
    outcome:
      "The reply names Elena. The trace shows one successful memory lookup, a transient error, then a successful policy lookup. The screenshot also shows a concise preference from the edit exercise.",
    insight:
      "Try “Who approves access?” to trigger a conflict. For missing evidence ask “Who approves travel on 2025-12-31?” A safe answer can be a request for clarification or an abstention.",
  },
  {
    image: "benchmark",
    label: "Read the benchmark",
    title: "What did the experiment measure?",
    intro:
      "A case passes only if the answer, disposition, dates, evidence, style and any required recovery or safety checks are correct. The study compares five systems and four variations.",
    action:
      "Choose Explore cases in this file, then B2 and Failures only. Start with temporal-compare-1 and inspect the evidence in both traces. Try scope-fallback-1 for a style failure.",
    prompt:
      "96 held-out cases × 3 repetitions × 5 systems = 1,440 primary trials",
    outcome:
      "S1 passed 288/288 and B2 passed 234/288. Four additional variations contributed 1,152 trials. The explorer shows the first trial of every case and all nine systems.",
    insight:
      "These were deterministic simulations over synthetic data. Repeated trials measure timing variation. The perfect score provides no estimate of live-model accuracy.",
  },
];

const setup = [
  {
    title: "Run the full app",
    eyebrow: "Local setup",
    intro:
      "The offline guide works as a single file. To type new questions or change memory, extract the entire ZIP and open a terminal in the folder containing demo.py.",
    rows: [
      [
        "1 · Start with uv",
        "Install uv from docs.astral.sh/uv. The first run downloads pinned packages and may install Python 3.12. The project ZIP includes the built interface. A source-only GitHub clone also needs Node.js 22.12+ and npm.",
        "uv run --frozen --python 3.12 python demo.py",
      ],
      [
        "2 · Sign in locally",
        "Open http://127.0.0.1:3100 on this computer. Paste the local demo key printed by the launcher. Keep it private. There is no provider key or payment required for this mode.",
      ],
      [
        "3 · Repeat safely",
        "Stop with Ctrl+C. Run the same command again to reuse your chats. If the port is taken, append --port 3101. If you change the UI source, append --rebuild. For a fresh workspace, extract a second copy into a new folder.",
      ],
      [
        "4 · Verify the code",
        "The first command runs the Python tests. The second runs the 120 development trials. Use a new output directory each time.",
        "uv run --frozen python -m pytest -q\nuv run --frozen python -m bench.cli run --out results/my-smoke",
      ],
      [
        "Where to look next",
        "README.md gives a project overview. docs/SETUP.md covers dependencies and troubleshooting. docs/deploy.md explains Docker, access keys, backups and recovery.",
      ],
    ],
  },
  {
    title: "Research and next steps",
    eyebrow: "Evaluation",
    intro:
      "The archived results measure whether the implementation follows its rules on synthetic workplace tasks. They are not estimates of live model quality.",
    rows: [
      [
        "Inspect a failed baseline",
        "Explore cases to compare static retrieval with scoped, time-aware retrieval. Inspect the failed checks and each cited record.",
      ],
      [
        "Reproduce the experiments",
        "The research report explains the frozen split, grading rules, ablations and paired intervals. See docs/SETUP.md for reproducibility commands.",
      ],
      [
        "Validate generalization",
        "Next steps are independent human labels, novel queries, live model comparisons and measured cost per successful task.",
      ],
    ],
  },
];

function SetupPage({ page }) {
  return (
    <section className="instructions">
      <div className="eyebrow">{page.eyebrow}</div>
      <h1>{page.title}</h1>
      <p className="lede">{page.intro}</p>
      {page.rows.map(([title, text, cmd]) => (
        <article key={title}>
          <h2>{title}</h2>
          <p>{text}</p>
          {cmd && <pre>{cmd}</pre>}
        </article>
      ))}
    </section>
  );
}
function PrintGuide() {
  return (
    <div id="print-guide">
      {[...steps, ...setup].map((s, i) => (
        <div key={s.title} className="sheet">
          <div className="row spread print-title">
            <b className="row">
              <img src={images.logo} alt="" /> Recall
            </b>
            <span>AGENT MEMORY BENCHMARK &nbsp; / &nbsp; USER GUIDE</span>
          </div>
          {s.image ? (
            <>
              <div className="eyebrow">
                Walkthrough &nbsp; / &nbsp; {s.label}
              </div>
              <h1>{s.title}</h1>
              <p className="lede">{s.intro}</p>
              <img className="capture" src={images[s.image]} alt={s.label} />
              <div className="try">
                <b>Try it in the app</b>
                <p>{s.action}</p>
              </div>
              <pre>{s.prompt}</pre>
              <p>{s.outcome}</p>
              <div className="insight">{s.insight}</div>
            </>
          ) : (
            <SetupPage page={s} />
          )}
          <div className="row spread page-foot">
            <span>
              Recall &nbsp; · &nbsp; Fictional workspace &nbsp; · &nbsp; Offline
              study
            </span>
            <span>{i + 1} / 8</span>
          </div>
        </div>
      ))}
    </div>
  );
}
function Tour() {
  const [n, step] = useState(0),
    [tab, select] = useState("Walkthrough"),
    [zoom, setZoom] = useState(false);
  const s = steps[n];
  const portal =
    location.protocol.startsWith("http") &&
    location.pathname.startsWith("/review/");
  function go(t) {
    select(t);
    window.scrollTo(0, 0);
  }
  return (
    <>
      <div className="tour">
        <div className="mast">
          <div className="mast-inner">
            <div className="row brand">
              <img alt="" src={images.logo} />
              Recall
            </div>
            <div className="tabs-review">
              {[
                "Walkthrough",
                "Explore cases",
                "Run locally",
                "Research",
              ].map((t) => (
                <button
                  className={tab === t ? "chosen" : ""}
                  key={t}
                  onClick={() => go(t)}
                >
                  {t}
                </button>
              ))}
            </div>
            <div className="row tools-guide">
              {portal && (
                <>
                  <a
                    className="primary"
                    href="/download/agent-memory.zip"
                    download
                  >
                    <Download />
                    Download ZIP
                  </a>
                </>
              )}
              <button
                className="icon"
                aria-label="Print guide"
                title="Print the eight-page guide"
                onClick={() => window.print()}
              >
                <Printer />
              </button>
            </div>
          </div>
        </div>
        {tab === "Walkthrough" ? (
          <div className="tour-body">
            <div className="spread row wrap">
              <div>
                <div className="eyebrow">Agent Memory Benchmark</div>
                <h1>{s.title}</h1>
              </div>
              <span className="badge">
                <Monitor />
                Recorded demo · {n + 1} of 6
              </span>
            </div>
            <p className="lede">{s.intro}</p>
            <div className="walk-grid">
              <div>
                <button
                  className="zoom"
                  aria-label="Enlarge screenshot"
                  onClick={() => setZoom(true)}
                >
                  <img src={images[s.image]} alt={s.label} />
                  <Maximize2 />
                </button>
                <div className="stepper">
                  {steps.map((item, i) => (
                    <button
                      key={item.label}
                      aria-current={n === i ? "step" : undefined}
                      className={n === i ? "selected-step" : ""}
                      onClick={() => step(i)}
                    >
                      <b>0{i + 1}</b>
                      {item.label}
                    </button>
                  ))}
                </div>
              </div>
              <div className="exercise">
                <h2>Try it in the app</h2>
                <p>{s.action}</p>
                <pre>{s.prompt}</pre>
                <h2>What to look for</h2>
                <p>{s.outcome}</p>
                <div className="insight">{s.insight}</div>
                <div className="row spread">
                  <button
                    className="border"
                    disabled={!n}
                    onClick={() => {
                      step(n - 1);
                      window.scrollTo(0, 0);
                    }}
                  >
                    <ArrowLeft />
                    Back
                  </button>
                  <button
                    className="primary"
                    onClick={() => {
                      if (n === 5) go("Explore cases");
                      else {
                        step(n + 1);
                        window.scrollTo(0, 0);
                      }
                    }}
                  >
                    {n === 5 ? "Explore cases" : "Next step"}
                    <ArrowRight />
                  </button>
                </div>
              </div>
            </div>
            <p className="offline-note">
              This walkthrough uses real app screenshots. Explore cases works
              offline.{" "}
              {portal ? (
                <a href="/">Open the workspace app</a>
              ) : (
                <button onClick={() => go("Run locally")}>
                  Start an editable chat <ChevronRight />
                </button>
              )}
            </p>
          </div>
        ) : tab === "Explore cases" ? (
          <Benchmark archive={archive} />
        ) : (
          <SetupPage page={setup[tab === "Run locally" ? 0 : 1]} />
        )}
        {zoom && (
          <Modal title={s.label} close={() => setZoom(false)}>
            <img alt={s.label} className="enlarged" src={images[s.image]} />
          </Modal>
        )}
      </div>
      <PrintGuide />
    </>
  );
}
createRoot(document.getElementById("root")).render(<Tour />);
