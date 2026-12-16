import React from "react";

function inline(text) {
  return text.split(/(\*\*[^*]+\*\*|`[^`]+\`)/g).map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**"))
      return <strong key={i}>{part.slice(2, -2)}</strong>;
    if (part.startsWith("`") && part.endsWith("`"))
      return <code key={i}>{part.slice(1, -1)}</code>;
    return part;
  });
}

export function MessageText({ text = "" }) {
  const blocks = text.split(/(```[\s\S]*?```)/g);
  return (
    <div className="model-copy">
      {blocks.map((part, i) => {
        if (part.startsWith("```")) {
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
        }
        return part
          .split(/\n\n+/)
          .filter(Boolean)
          .map((block, j) => {
            const lines = block.split("\n");
            if (lines.every((l) => /^[-*]\s/.test(l)))
              return (
                <ul key={i + "-" + j}>
                  {lines.map((l, k) => (
                    <li key={k}>{inline(l.slice(2))}</li>
                  ))}
                </ul>
              );
            if (/^#{1,6}\s/.test(block))
              return (
                <div className="model-heading" key={i + "-" + j}>
                  {inline(block.replace(/^#{1,6}\s/, ""))}
                </div>
              );
            return (
              <p className="plain-response" key={i + "-" + j}>
                {inline(block)}
              </p>
            );
          });
      })}
    </div>
  );
}
