// Snapshot of the AGR price board and the four market indices, passed through
// without storage. Live updates then come from the AGR websocket in the browser.

const INSTRUMENTS = "https://trading.agr.vn/datafeed/instruments";
const INDICES = "https://trading.agr.vn/datafeed/indexsnaps/HOSE,30,UPCOM,HNX";
const headers = { "Cache-Control": "no-store" };

export async function GET() {
  try {
    const [upstream, indices] = await Promise.all([
      fetch(INSTRUMENTS, { cache: "no-store", signal: AbortSignal.timeout(15000) }),
      fetch(INDICES, { cache: "no-store", signal: AbortSignal.timeout(15000) })
        .then(async (response) => {
          if (!response.ok) return null;
          const body = await response.json();
          return body.s === "ok" && Array.isArray(body.d) ? body.d : null;
        })
        .catch(() => null),
    ]);
    if (!upstream.ok) throw new Error("AGR unavailable");
    const payload = await upstream.json();
    if (payload.s !== "ok" || !Array.isArray(payload.d) || !payload.d.length) throw new Error("Invalid AGR snapshot");
    return Response.json({ records: payload.d, indices }, { headers });
  } catch {
    return Response.json({ error: "AGR_UNAVAILABLE" }, { status: 502, headers });
  }
}
