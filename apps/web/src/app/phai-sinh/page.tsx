"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  AppShell,
  ErrorNotice,
  LoginRequired,
  Panel,
  redirectIfAuthError,
  useRequireAuth,
} from "@/components/app-shell";
import { errorMessage, getMe, getToken } from "@/lib/api";

const PRO_PLAN_CODES = new Set(["pro"]);
const DESK_URL = "/phai-sinh/desk/index.html";

function tokenLifetimeSeconds(token: string): number {
  try {
    const payload = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
    const left = Math.floor(Number(payload.exp) - Date.now() / 1000);
    return Number.isFinite(left) && left > 0 ? left : 0;
  } catch {
    return 0;
  }
}

// The desk files are served only to Pro accounts; the route reads this cookie to check the plan.
function openDesk(token: string): boolean {
  const age = tokenLifetimeSeconds(token);
  if (!age) return false;
  const secure = window.location.protocol === "https:" ? "; Secure" : "";
  document.cookie = `quantik_desk=${encodeURIComponent(token)}; Path=/phai-sinh/desk; SameSite=Strict; Max-Age=${age}${secure}`;
  // The desk is a route handler serving static files, not a Next.js page: it needs a full navigation.
  // eslint-disable-next-line @next/next/no-location-assign-relative-destination
  window.location.assign(DESK_URL);
  return true;
}

export default function DerivativesPage() {
  const router = useRouter();
  const ready = useRequireAuth();
  const [state, setState] = useState<"checking" | "opening" | "not-pro">("checking");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!ready) return;
    let cancelled = false;
    getMe()
      .then((me) => {
        if (cancelled) return;
        if (!PRO_PLAN_CODES.has(me.plan.code)) {
          setState("not-pro");
          return;
        }
        const token = getToken();
        if (token && openDesk(token)) setState("opening");
        else router.replace("/login");
      })
      .catch((err: unknown) => {
        if (!cancelled && !redirectIfAuthError(err, router)) setError(errorMessage(err));
      });
    return () => {
      cancelled = true;
    };
  }, [ready, router]);

  if (!ready) {
    return (
      <AppShell title="Phòng phái sinh">
        <LoginRequired />
      </AppShell>
    );
  }

  return (
    <AppShell
      title="Phòng phái sinh"
      description="Hợp đồng tương lai chỉ số VN30 và VN100."
    >
      {error ? <ErrorNotice message={error} /> : null}
      {!error && state === "not-pro" ? (
        <Panel title="Dành cho QuanTik Pro">
          <div className="grid justify-items-start gap-4 p-6 max-[640px]:p-4">
            <p className="max-w-[70ch] leading-7">
              Phòng phái sinh VN30, VN100 gồm bảng giá và biểu đồ, lịch đáo hạn bốn kỳ hạn, kịch bản vị thế sau chi phí, mô hình và kiểm định, nạp CSV và viết code riêng. Các quy tắc chỉ để tham chiếu, chưa kiểm định.
            </p>
            <Link href="/plans" className="btn-primary">
              Xem gói Pro
            </Link>
          </div>
        </Panel>
      ) : null}
      {!error && state !== "not-pro" ? (
        <p className="leading-7">
          {state === "opening" ? "Đang mở Phòng phái sinh…" : "Đang kiểm tra gói của bạn…"}
        </p>
      ) : null}
    </AppShell>
  );
}
