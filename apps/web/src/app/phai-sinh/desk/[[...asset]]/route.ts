import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import type { NextRequest } from "next/server";

const IDENTITY_URL = process.env.IDENTITY_INTERNAL_URL ?? "http://identity:8000";
const PRO_PLAN_CODES = new Set(["pro"]);
const MIME: Record<string, string> = {
  html: "text/html; charset=utf-8",
  js: "text/javascript; charset=utf-8",
  css: "text/css; charset=utf-8",
  jpg: "image/jpeg",
};
const HEADERS = { "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff" };

// Literal URLs so the build ships every desk file with the server output. Stylesheets are stored
// as .css.txt: the bundler would otherwise compile .css references instead of copying the file.
const ASSETS: Record<string, URL> = {
  "app.js": new URL("../../../../../private/derivatives/app.js", import.meta.url),
  "futures.js": new URL("../../../../../private/derivatives/futures.js", import.meta.url),
  "live-futures.js": new URL("../../../../../private/derivatives/live-futures.js", import.meta.url),
  "index.html": new URL("../../../../../private/derivatives/index.html", import.meta.url),
  "market-session.js": new URL("../../../../../private/derivatives/market-session.js", import.meta.url),
  "mo-hinh.html": new URL("../../../../../private/derivatives/mo-hinh.html", import.meta.url),
  "navigation.js": new URL("../../../../../private/derivatives/navigation.js", import.meta.url),
  "nghien-cuu-viet-nam.html": new URL("../../../../../private/derivatives/nghien-cuu-viet-nam.html", import.meta.url),
  "option-hedge.js": new URL("../../../../../private/derivatives/option-hedge.js", import.meta.url),
  "option-plays.js": new URL("../../../../../private/derivatives/option-plays.js", import.meta.url),
  "option-pricing.css": new URL("../../../../../private/derivatives/option-pricing.css.txt", import.meta.url),
  "option-pricing.js": new URL("../../../../../private/derivatives/option-pricing.js", import.meta.url),
  "options-scenarios.css": new URL("../../../../../private/derivatives/options-scenarios.css.txt", import.meta.url),
  "options-scenarios.js": new URL("../../../../../private/derivatives/options-scenarios.js", import.meta.url),
  "paper-ticket.js": new URL("../../../../../private/derivatives/paper-ticket.js", import.meta.url),
  "plotly.min.js": new URL("../../../../../private/derivatives/plotly.min.js", import.meta.url),
  "portfolio-hedge.js": new URL("../../../../../private/derivatives/portfolio-hedge.js", import.meta.url),
  "quantik-logo.jpg": new URL("../../../../../private/derivatives/quantik-logo.jpg", import.meta.url),
  "replay-worker.js": new URL("../../../../../private/derivatives/replay-worker.js", import.meta.url),
  "research-notebook.css": new URL("../../../../../private/derivatives/research-notebook.css.txt", import.meta.url),
  "research-notebook.js": new URL("../../../../../private/derivatives/research-notebook.js", import.meta.url),
  "strategy-engine.js": new URL("../../../../../private/derivatives/strategy-engine.js", import.meta.url),
  "strategy.css": new URL("../../../../../private/derivatives/strategy.css.txt", import.meta.url),
  "strategy.js": new URL("../../../../../private/derivatives/strategy.js", import.meta.url),
  "strategy-cards.js": new URL("../../../../../private/derivatives/strategy-cards.js", import.meta.url),
  "strategy-library.js": new URL("../../../../../private/derivatives/strategy-library.js", import.meta.url),
  "workspace.css": new URL("../../../../../private/derivatives/workspace.css.txt", import.meta.url),
};

function page(status: number, title: string, body: string, link?: { href: string; label: string }) {
  const action = link ? `<a style="color:#5ce2d4" href="${link.href}">${link.label}</a>` : "";
  return new Response(
    `<!doctype html><meta charset="utf-8"><title>${title}</title><body style="background:#101917;color:white;font:18px system-ui;padding:2rem"><h1>${title}</h1><p>${body}</p>${action}`,
    { status, headers: { ...HEADERS, "Content-Type": MIME.html } },
  );
}

// One desk load requests ~25 files; the plan answer is reused for a minute per
// token (keyed by hash, never the token itself) instead of asking identity each time.
const PLAN_TTL_MS = 60_000;
const planCache = new Map<string, { plan: string | null | "unauthorized"; until: number }>();

async function planOf(token: string): Promise<string | null | "unauthorized"> {
  const key = createHash("sha256").update(token).digest("hex");
  const now = Date.now();
  const hit = planCache.get(key);
  if (hit && hit.until > now) return hit.plan;
  const plan = await fetchPlan(token);
  for (const [k, v] of planCache) if (v.until <= now) planCache.delete(k);
  planCache.set(key, { plan, until: now + PLAN_TTL_MS });
  return plan;
}

async function fetchPlan(token: string): Promise<string | null | "unauthorized"> {
  const response = await fetch(`${IDENTITY_URL}/api/v1/me`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  });
  if (response.status === 401) return "unauthorized";
  if (!response.ok) throw new Error(`identity ${response.status}`);
  const body = (await response.json()) as { plan?: { code?: string } };
  return body.plan?.code ?? null;
}

export async function GET(request: NextRequest, context: { params: Promise<{ asset?: string[] }> }) {
  const login = { href: "/phai-sinh", label: "Mở lại Phòng phái sinh" };
  const token = request.cookies.get("quantik_desk")?.value;
  if (!token) return page(401, "Phòng phái sinh", "Cần đăng nhập để mở Phòng phái sinh.", login);
  let plan: string | null | "unauthorized";
  try {
    plan = await planOf(token);
  } catch {
    return page(503, "Phòng phái sinh", "Tạm thời chưa kiểm tra được gói. Vui lòng thử lại sau.", login);
  }
  if (plan === "unauthorized") return page(401, "Phòng phái sinh", "Phiên đăng nhập đã hết hạn.", login);
  if (!plan || !PRO_PLAN_CODES.has(plan)) {
    return page(403, "Phòng phái sinh", "Tính năng dành cho tài khoản QuanTik Pro còn hiệu lực.", {
      href: "/plans",
      label: "Xem gói Pro",
    });
  }
  const { asset } = await context.params;
  if (!asset?.length) {
    return new Response(null, { status: 307, headers: { ...HEADERS, Location: "/phai-sinh/desk/index.html" } });
  }
  const file = asset.length === 1 ? asset[0] : "";
  const url = Object.hasOwn(ASSETS, file) ? ASSETS[file] : undefined;
  if (!url) return new Response(null, { status: 404, headers: HEADERS });
  const bytes = await readFile(fileURLToPath(url));
  const ext = file.slice(file.lastIndexOf(".") + 1);
  return new Response(new Uint8Array(bytes), { headers: { ...HEADERS, "Content-Type": MIME[ext] } });
}
