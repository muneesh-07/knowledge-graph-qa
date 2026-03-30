const BASE = "";

async function req(method, path, body) {
  const opts = { method, headers: { "Content-Type": "application/json" } };
  if (body) opts.body = JSON.stringify(body);
  const res = await fetch(BASE + path, opts);
  if (!res.ok) {
    const e = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(e.detail || "Request failed");
  }
  return res.json();
}

export const api = {
  query:     (question)  => req("POST", "/query",      { question }),
  stats:     ()          => req("GET",  "/stats"),
  health:    ()          => req("GET",  "/health"),
  graphData: (limit=80)  => req("GET",  `/graph/data?limit=${limit}`),
  cacheStats:()          => req("GET",  "/cache/stats"),
};