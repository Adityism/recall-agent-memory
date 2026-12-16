let providerKey = "";
let providerName = "openai";
function setProviderKey(key, provider = "openai") {
  providerKey = key;
  providerName = provider;
}

async function api(path, data, method = data ? "POST" : "GET") {
  const r = await fetch("/api/" + path, {
    method,
    headers: {
      "Content-Type": "application/json",
      "X-Recall": "1",
      ...(providerKey &&
      method === "POST" &&
      (/^sessions\/[^/]+\/messages$/.test(path) ||
        /^runs\/[^/]+\/(compare|resume)$/.test(path))
        ? {
            "X-Recall-Provider-Key": providerKey,
            "X-Recall-Provider": providerName,
          }
        : {}),
    },
    body: data ? JSON.stringify(data) : undefined,
    signal: AbortSignal.timeout(25000),
  });
  if (!r.ok) {
    let msg = await r.json().catch(() => ({}));
    throw Object.assign(
      new Error(msg.detail || "Request failed. Please try again."),
      { status: r.status },
    );
  }
  return r.json();
}

export { api, setProviderKey };
