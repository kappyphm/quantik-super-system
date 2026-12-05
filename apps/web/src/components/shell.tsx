"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { ArrowUpRight, ChevronRight, Menu, Moon, ScanSearch, Search, Sparkles, Sun, UserRound, Waves, X, CreditCard } from "lucide-react";
import { api } from "@/lib/api/client";
import { useSampleMode, usePreferences } from "./preferences";
import { SessionMenu } from "./account/session-menu";
import s from "./shell.module.css";

const navigation = [
  { href: "/screener", label: "Quét toàn sàn", icon: ScanSearch },
  { href: "/analysis", label: "Phân tích Quant", icon: Sparkles },
  { href: "/phai-sinh", label: "Phái sinh", icon: Waves, pro: true },
  { href: "/plans", label: "Gói phân tích", icon: CreditCard },
  { href: "/account", label: "Tài khoản", icon: UserRound },
];
export function Shell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const sample = useSampleMode();
  const { theme, toggleTheme } = usePreferences();
  const [mobile, setMobile] = useState(false);
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");
  const [symbols, setSymbols] = useState<{ symbol: string; exchange: string }[]>([]);
  const search = useRef<HTMLInputElement>(null);
  const mobileButton = useRef<HTMLButtonElement>(null);
  const active = (href: string) => pathname === href || pathname.startsWith(`${href}/`) || (href === "/plans" && pathname.startsWith("/orders"));
  const current = navigation.find(item => active(item.href))?.label ?? "QuanTik";
  useEffect(() => {
    let live = true;
    api.analysisOptions().then(result => { if (live) setSymbols(result.items); }).catch(() => { });
    return () => { live = false; };
  }, []);
  useEffect(() => {
    const key = (event: KeyboardEvent) => {
      if (document.querySelector("dialog[open]")) return;
      if (event.key === "/" && !(event.target instanceof HTMLElement && (event.target.matches("input,textarea,select") || event.target.isContentEditable))) { event.preventDefault(); search.current?.focus(); }
      if (event.key === "Escape") { setQuery(""); setMobile(false); }
    };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, []);
  const open = (symbol: string) => { setQuery(""); setError(""); router.push(`/analysis?symbol=${encodeURIComponent(symbol)}`); };
  const matches = symbols.filter(x => x.symbol.includes(query)).slice(0, 5);
  return <div className={`terminal ${s.root}`} data-theme={theme}>
    <a className={s.skip} href="#workspace">Đến nội dung</a>
    {mobile && <button className={s.scrim} onClick={() => { setMobile(false); mobileButton.current?.focus(); }} aria-label="Đóng menu"/>}
    <aside className={s.sidebar} data-open={mobile} id="terminal-navigation">
      <Link className={s.brand} href="/" aria-label="QuanTik — Trang chủ"><img src="/quantik-logo.jpg" width="38" height="38" alt=""/><span>Quan<b>Tik</b></span></Link>
      <nav className={s.nav} aria-label="Điều hướng chính">
        {navigation.map(({ href, label, icon: Icon, pro }) => <Link key={href} href={href} aria-current={active(href) ? "page" : undefined} onClick={() => setMobile(false)}>
          <Icon size={20}/><span>{label}</span>{pro && <span className={s.pro}>PRO</span>}</Link>)}
      </nav>
      <div className={s.foot}><Link href="/">Trang chủ <ArrowUpRight size={15}/></Link><span>© 2026 QuanTik</span></div>
    </aside>
    <div className={s.workspace}>
      <header className={s.topbar}>
        <button ref={mobileButton} className={`${s.icon} ${s.menuBtn}`} onClick={() => setMobile(v => !v)} aria-label={mobile ? "Đóng menu" : "Mở menu"} aria-expanded={mobile} aria-controls="terminal-navigation">{mobile ? <X size={20}/> : <Menu size={20}/>}</button>
        <div className={s.crumb}>QuanTik <ChevronRight size={14}/> <b>{current}</b></div>
        <form className={s.search} role="search" onSubmit={event => { event.preventDefault(); const hit = symbols.find(x => x.symbol === query.trim().toUpperCase()); if (hit) open(hit.symbol); else setError("Chưa tìm thấy mã cổ phiếu này."); }}>
          <Search size={18}/>
          <label className="sr-only" htmlFor="global-search" style={{ position: "absolute", width: 1, height: 1, overflow: "hidden", clip: "rect(0,0,0,0)" }}>Tra cứu mã cổ phiếu</label>
          <input id="global-search" ref={search} value={query} onChange={event => { setQuery(event.target.value.toUpperCase()); setError(""); }} placeholder="Tìm mã cổ phiếu" autoComplete="off"/>
          <kbd>/</kbd>
          {query && <div className={s.results}>
            {matches.map(x => <button type="button" key={x.symbol} onClick={() => open(x.symbol)}><b>{x.symbol}</b><span>{x.exchange}</span><ArrowUpRight size={16}/></button>)}
            {!matches.length && <p>Chưa tìm thấy mã phù hợp.</p>}
          </div>}
        </form>
        <div className={s.actions}>
          {sample && <span className={s.sample}>Dữ liệu mẫu</span>}
          <SessionMenu/>
          <button className={s.icon} onClick={toggleTheme} aria-label={theme === "dark" ? "Chuyển chế độ sáng" : "Chuyển chế độ tối"}>{theme === "dark" ? <Sun size={20}/> : <Moon size={20}/>}</button>
        </div>
      </header>
      <main className={s.content} id="workspace">
        {error && <p className={s.error} role="alert">{error}</p>}
        {children}
      </main>
    </div>
  </div>;
}
