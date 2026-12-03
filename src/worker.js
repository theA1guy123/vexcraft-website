// GET /api/status -> { state: "online" | "offline" | "unknown", players, max, checkedAt }
// Asks the game server for its server-list info the way an Eaglercraft client
// does, then caches the answer so visitors never hit the server directly.
// Only counts are exposed, never player names.

const GAME_URL = "https://play.vexcraft.win/"; // opened as a WebSocket
const CACHE_KEY = "https://vexcraft.win/api/status";
const CACHE_SECONDS = 30;
const RETRY_SECONDS = 10; // recheck sooner when the result was unclear
const TIMEOUT_MS = 5000;

// What Cloudflare answers when the tunnel or the game server is down
const isDown = (status) => status === 530 || (status >= 502 && status <= 504) || (status >= 520 && status <= 527);

const count = (v) => (Number.isInteger(v) && v >= 0 && v <= 100000 ? v : null);
const result = (state, players = null, max = null) => ({ state, players, max });

export function parseReply(text) {
  if (typeof text !== "string" || text.length > 65536) return null;
  try {
    const msg = JSON.parse(text);
    if (msg?.type !== "motd") return null;
    return result("online", count(msg.data?.online), count(msg.data?.max));
  } catch {
    return null;
  }
}

export async function queryServer(timeoutMs = TIMEOUT_MS) {
  const abort = new AbortController();
  let timer = setTimeout(() => abort.abort(), timeoutMs);
  let res;
  try {
    res = await fetch(GAME_URL, {
      headers: { Upgrade: "websocket", Origin: "https://vexcraft.win" },
      signal: abort.signal,
    });
  } catch (err) {
    console.error(JSON.stringify({ message: "status connect failed", error: String(err) }));
    // Nothing answered in time = offline; any other failure is our side
    return result(abort.signal.aborted ? "offline" : "unknown");
  } finally {
    clearTimeout(timer);
  }

  const ws = res.webSocket;
  if (!ws) {
    await res.body?.cancel();
    console.error(JSON.stringify({ message: "status no websocket", status: res.status }));
    return result(isDown(res.status) ? "offline" : "unknown");
  }

  // The WebSocket opened, so the game server is up even if it won't give a count
  return new Promise((resolve) => {
    const finish = (value) => {
      clearTimeout(timer);
      try { ws.close(1000); } catch { /* already closed */ }
      resolve(value);
    };
    timer = setTimeout(() => finish(result("online")), timeoutMs);
    ws.addEventListener("message", (e) => finish(parseReply(e.data) ?? result("online")));
    ws.addEventListener("close", () => finish(result("online")));
    ws.addEventListener("error", () => finish(result("online")));
    ws.accept();
    ws.send("Accept: motd");
  });
}

export default {
  async fetch(request, env, ctx) {
    if (new URL(request.url).pathname !== "/api/status") {
      return Response.json({ error: "not found" }, { status: 404 });
    }
    if (request.method !== "GET") {
      return Response.json({ error: "method not allowed" }, { status: 405, headers: { Allow: "GET" } });
    }

    // Fixed key, so ?random=strings can't skip the cache
    const cache = caches.default;
    const cached = await cache.match(CACHE_KEY);
    const status = cached ? await cached.json() : { ...(await queryServer()), checkedAt: Date.now() };

    if (!cached) {
      const ttl = status.state === "unknown" ? RETRY_SECONDS : CACHE_SECONDS;
      ctx.waitUntil(cache.put(CACHE_KEY, Response.json(status, {
        headers: { "Cache-Control": `public, max-age=${ttl}` },
      })));
    }
    return Response.json(status, { headers: { "Cache-Control": "no-store" } });
  },
};
