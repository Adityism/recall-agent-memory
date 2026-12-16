import { Layers, FileText, Search, History } from "lucide-react";

const configs = {
  S1: "Time-aware memory",
  B0: "Recent session",
  B1: "Full history",
  B2: "Static RAG",
  B3: "Agentic RAG",
  "no-time": "No temporal ranking",
  "no-scope": "No scoping",
  "no-skills": "No skills",
  "no-fast": "Always deliberate",
};
const date = (d) =>
  d
    ? new Date(d.slice(0, 10) + "T12:00:00").toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
      })
    : "—";
const cap = (s) => s?.charAt(0).toUpperCase() + s?.slice(1);
const styles = ["Three bullets", "Detailed", "Concise", "Paragraph"];
const workflows = {
  general: "General",
  finance: "Finance review",
  engineering: "Engineering review",
  legal: "Legal review",
};
const qDemo = "Who approves spend now? Who approved it on February 20?";
const tools = {
  get_effective_preference: [Layers, "Retrieve memory"],
  search_evidence: [Search, "Search evidence"],
  lookup_policy_at_time: [History, "Resolve policy versions"],
  read_evidence: [FileText, "Inspect source"],
};

export { configs, date, cap, styles, workflows, qDemo, tools };
