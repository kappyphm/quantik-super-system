"use client";
import Link from "next/link";
import { useSession } from "./session";
import s from "../shell.module.css";

export function SessionMenu() {
  const session = useSession();
  if (session.state === "idle" || session.state === "loading") return <span style={{ fontSize: 13, color: "var(--muted)" }}>Đang xác thực…</span>;
  if (session.state !== "ready") return <Link className={s.login} href="/login">Đăng nhập</Link>;
  const name = session.profile?.display_name || "Tài khoản";
  return <details className={s.user}><summary aria-label={name}><span className={s.avatar} aria-hidden="true">{name.trim().charAt(0).toUpperCase()}</span><span>{name}</span></summary>
    <div className={s.userPanel}>{session.profile?.email && !/@example\./.test(session.profile.email) && <p>{session.profile.email}</p>}<Link href="/account">Tài khoản và gói sử dụng</Link></div>
  </details>;
}
