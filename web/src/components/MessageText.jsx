import React from "react";

function inline(text) {
  return text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**"))
      return <strong key={i}>{part.slice(2, -2)}</strong>;
    if (part.startsWith("`") && part.endsWith("`"))
      return <code key={i}>{part.slice(1, -1)}</code>;
    return part;
  });
}

function prose(text, prefix) {
  const lines = text.split("\n");
  const result = [];
  let i = 0;
  while (i < lines.length) {
    if (!lines[i].trim()) {
      i++;
      continue;
    }
    const key = prefix + "-" + i;
    const heading = lines[i].match(/^#{1,6}\s+(.+)$/);
    if (heading) {
      result.push(
        <div className="model-heading" key={key}>
          {inline(heading[1])}
        </div>,
      );
      i++;
      continue;
    }
    const listType = /^\s*[-*]\s+/.test(lines[i])
      ? "ul"
      : /^\s*\d+\.\s+/.test(lines[i])
        ? "ol"
        : "";
    if (listType) {
      const pattern = listType === "ul" ? /^\s*[-*]\s+/ : /^\s*\d+\.\s+/;
      const items = [];
      while (i < lines.length && pattern.test(lines[i])) {
        items.push(<li key={i}>{inline(lines[i].replace(pattern, ""))}</li>);
        i++;
      }
      result.push(
        listType === "ul" ? (
          <ul key={key}>{items}</ul>
        ) : (
          <ol key={key}>{items}</ol>
        ),
      );
      continue;
    }
    const parts = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !/^\s*(?:[-*]\s+|\d+\.\s+|#{1,6}\s+)/.test(lines[i])
    ) {
      parts.push(lines[i++]);
    }
    if (!parts.length) parts.push(lines[i++]);
    result.push(
      <p className="plain-response" key={key}>
        {inline(parts.join("\n"))}
      </p>,
    );
  }
  return result;
}

export function MessageText({ text = "" }) {
  return (
    <div className="model-copy">
      {text.split(/(```[\s\S]*?```)/g).map((part, i) => {
        if (!part.startsWith("```")) return prose(part, i);
        const content = part.slice(3, -3);
        const newline = content.indexOf("\n");
        const lang = newline >= 0 ? content.slice(0, newline) : "";
        const code = newline >= 0 ? content.slice(newline + 1) : content;
        return (
          <div className="code-block" key={i}>
            <small>{lang || "Code"}</small>
            <pre>
              <code>{code}</code>
            </pre>
          </div>
        );
      })}
    </div>
  );
}
