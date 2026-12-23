"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef } from "react";
import { setSession } from "@/lib/api";
import { takeNext } from "@/lib/next-path";
import { Aurora } from "@/components/aurora";
import { useT } from "@/lib/i18n";

export default function LoginCallbackPage() {
  const router = useRouter();
  const handledRef = useRef(false);
  const t = useT();

  useEffect(() => {
    if (handledRef.current) return;
    handledRef.current = true;
    const params = new URLSearchParams(window.location.hash.replace(/^#/, ""));
    const accessToken = params.get("access_token");
    const refreshToken = params.get("refresh_token");
    const accountId = params.get("account_id");
    if (!accessToken) {
      router.replace("/login?error=GOOGLE_CALLBACK_INVALID");
      return;
    }
    setSession(accessToken, accountId, refreshToken);
    window.history.replaceState(null, "", window.location.pathname);
    router.replace(takeNext());
  }, [router]);

  return (
    <div className="terminal flex min-h-screen items-center justify-center p-4" data-theme="dark">
      <Aurora />
      <section className="panel shadow-[0_24px_80px_#0007] w-[min(100%,460px)] p-9">
        <div className="mb-[26px] flex items-center gap-3 text-2xl font-semibold tracking-[-1px]">
          <span>
            Quan<span className="text-[var(--accent)]">Tik</span>
          </span>
        </div>
        <p role="status" className="leading-7">
          {t("dang_hoan_tat_dang_nhap")}
        </p>
      </section>
    </div>
  );
}
