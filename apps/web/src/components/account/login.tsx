"use client";
import { accountStyles } from "@/components/account/styles";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { useSession } from "./session";
import { ErrorNotice } from "./common";

export function Login() {
    const router = useRouter(), query = useSearchParams();
    const session = useSession();
    const [busy, setBusy] = useState(false), [error, setError] = useState<Error | null>(null);
    useEffect(() => { if (session.state === "ready") router.replace("/screener"); }, [session.state, router]);
    async function submit() {
        if (busy) return;
        setBusy(true);
        setError(null);
        try {
            const result = await api.request<{ authorization_url: string }>("/auth/google/start");
            const url = new URL(result.authorization_url);
            if (url.origin !== "https://accounts.google.com") throw new Error("Địa chỉ đăng nhập không hợp lệ.");
            location.assign(url.href);
        }
        catch (err) { setError(err as Error); }
        finally { setBusy(false); }
    }
    if (session.state === "ready") return <p role="status">Đang mở không gian làm việc…</p>;
    return <section className="panel account-card account-login [padding:24px] min-w-0 [&_>_p]:[line-height:1.7] [&_>_p]:[margin:12px_0] [&_h1]:[font-size:clamp(24px,4vw,36px)] [&_h1]:[margin:14px_0] [max-width:560px] [margin:36px_auto] [.auth-stage_&]:[width:min(100%,_460px)] [.auth-stage_&]:[margin:0] [.auth-stage_&]:[padding:36px] [.auth-stage_&_h1]:[font-size:26px] [.auth-stage_&_>_p]:[color:var(--muted)] [.auth-stage_&_>_p]:[font-size:13px] max-[640px]:[.auth-stage_&]:[padding:26px_22px] [background:var(--surface)] [border-width:1px] [border-style:solid] [border-color:var(--border)] [border-radius:4px] overflow-hidden"><div className="auth-brand flex [gap:12px] items-center [margin-bottom:26px] [font-size:24px] [font-weight:600] [&_img]:[border-radius:4px] [&_>_span_>_span]:[color:var(--accent)]"><img src="/quantik-logo.jpg" width="38" height="38" alt=""/><span>Quan<span>Tik</span></span></div><h1>Đăng nhập hệ thống</h1><p>Một tài khoản để truy cập thị trường và phân tích Quant.</p>
    {query.has("error") && <p role="alert" className="account-notice negative [padding:16px] [border-width:1px] [border-style:solid] [border-color:var(--border)] [border-left-width:3px] [border-left-style:solid] [border-left-color:var(--accent)] [border-radius:4px] [line-height:1.7] [margin:16px_0] [.terminal_&]:[color:var(--negative)]">{query.get("error") === "backend" ? "Chưa kết nối được máy chủ đăng nhập." : "Đăng nhập Google chưa hoàn tất hoặc đã hết hạn. Vui lòng thử lại."}</p>}
    <ErrorNotice error={error}/>
    <form className="account-form grid [gap:18px] [margin:22px_0]" onSubmit={e => { e.preventDefault(); void submit(); }}>
      <button className={accountStyles.buttonPrimary} disabled={busy}>{busy ? "Đang kết nối…" : "Tiếp tục với Google"}</button>
    </form>
    <Link className="text-link [.auth-stage_.account-login_&]:[font-size:12px] [.auth-stage_.account-login_&]:[color:var(--muted)]" href="/">← Về trang chủ</Link>
  </section>;
}
