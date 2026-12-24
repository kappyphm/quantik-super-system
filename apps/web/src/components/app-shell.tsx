"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from "react";
import {
  ArrowUpRight,
  ChevronRight,
  LayoutDashboard,
  Menu,
  Moon,
  Search,
  SlidersHorizontal,
  Sparkles,
  Sun,
  X,
} from "lucide-react";
import {
  AUTH_CHANGED_EVENT,
  clearSession,
  getMe,
  getToken,
  isAuthError,
  logoutSession,
  type MeResponse,
} from "@/lib/api";
import { useDocumentLang, useT, type Translate } from "@/lib/i18n";
import { Aurora } from "@/components/aurora";
import { LocaleToggle } from "@/components/locale-toggle";
import { loginHrefForCurrentPage } from "@/lib/next-path";

function navItems(t: Translate) {
  return [
    { href: "/dashboard", label: t("dashboard"), icon: LayoutDashboard },
    { href: "/screener", label: t("quet_toan_san"), icon: SlidersHorizontal },
    { href: "/analysis", label: t("phan_tich_quant"), icon: Sparkles },
    { href: "/portfolio", label: "Portfolio Intelligence", icon: Sparkles },
    { href: "/phai-sinh", label: t("phong_phai_sinh_pro"), icon: SlidersHorizontal },
    { href: "/plans", label: t("goi_phan_tich_2"), icon: SlidersHorizontal },
    { href: "/account", label: t("tai_khoan"), icon: LayoutDashboard },
  ];
}

const THEME_KEY = "quantik_theme";
const THEME_EVENT = "quantik-theme-change";

function readTheme(): "dark" | "light" {
  return window.localStorage.getItem(THEME_KEY) === "light" ? "light" : "dark";
}

function subscribeTheme(onChange: () => void) {
  window.addEventListener("storage", onChange);
  window.addEventListener(THEME_EVENT, onChange);
  return () => {
    window.removeEventListener("storage", onChange);
    window.removeEventListener(THEME_EVENT, onChange);
  };
}

function subscribeAuth(callback: () => void): () => void {
  window.addEventListener("storage", callback);
  window.addEventListener(AUTH_CHANGED_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(AUTH_CHANGED_EVENT, callback);
  };
}

function getAuthSnapshot(): boolean {
  return Boolean(getToken());
}

function getServerAuthSnapshot(): boolean {
  return false;
}

export function useLoggedIn(): boolean {
  return useSyncExternalStore(subscribeAuth, getAuthSnapshot, getServerAuthSnapshot);
}

export function useRequireAuth(): boolean {
  return useLoggedIn();
}

export function redirectIfAuthError(
  error: unknown,
  router: { replace: (href: string) => void },
): boolean {
  if (!isAuthError(error)) return false;
  clearSession();
  router.replace(loginHrefForCurrentPage());
  return true;
}

function subscribeLocation(onChange: () => void) {
  window.addEventListener("popstate", onChange);
  return () => window.removeEventListener("popstate", onChange);
}

/** Login link that returns to the current page after signing in. */
export function useLoginHref(): string {
  usePathname();
  return useSyncExternalStore(subscribeLocation, loginHrefForCurrentPage, () => "/login");
}

export function ErrorNotice({ message }: { message: string }) {
  return (
    <div role="alert" className="notice negative">
      {message}
    </div>
  );
}

export function LoginRequired() {
  const t = useT();
  const href = useLoginHref();
  return (
    <section className="panel p-6 max-[640px]:p-[18px]">
      <h2 className="my-3.5 text-[clamp(24px,4vw,36px)] font-normal">
        {t("can_dang_nhap")}
      </h2>
      <p className="my-3 leading-[1.7]">
        {t("dang_nhap_de_tiep_tuc_quay_lai_trang_nay")}
      </p>
      <Link href={href} className="btn-primary">
        {t("dang_nhap")}
      </Link>
    </section>
  );
}

export function PageHeading({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children?: ReactNode;
}) {
  return (
    <div className="mb-7 flex items-center justify-between gap-6 max-[900px]:items-start max-[900px]:gap-4 max-[700px]:mb-[22px] max-[700px]:flex-wrap">
      <div>
        <h1 className="mb-[9px] text-[32px] leading-[1.2] font-semibold tracking-[-1.1px] max-[900px]:text-[30px]">
          {title}
        </h1>
        {description ? (
          <p className="m-0 text-base text-[var(--muted)] max-[900px]:text-[15px] max-[700px]:leading-[1.65]">
            {description}
          </p>
        ) : null}
      </div>
      {children ? (
        <div className="flex shrink-0 items-center gap-2.5 max-[700px]:gap-2">{children}</div>
      ) : null}
    </div>
  );
}

export function Panel({
  title,
  action,
  children,
  className = "",
}: {
  title: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`panel ${className}`}>
      <div className="aurora-card aurora-strip flex items-center justify-between gap-3 border-b border-[var(--border)] px-[22px] py-[19px]">
        <h2 className="m-0 text-lg leading-[1.4] font-semibold tracking-[-0.35px]">
          {title}
        </h2>
        {action}
      </div>
      {children}
    </section>
  );
}

function currentLabel(pathname: string, t: Translate): string {
  if (pathname.startsWith("/account") || pathname.startsWith("/orders")) {
    return t("tai_khoan");
  }
  return navItems(t).find((item) => item.href === pathname)?.label ?? "QuanTik";
}

function contextLabel(pathname: string, t: Translate): string | null {
  if (pathname === "/dashboard") return null;
  if (pathname === "/portfolio") return t("danh_muc");
  if (pathname === "/screener") return t("ket_qua_dinh_ky");
  if (pathname === "/analysis") return t("yeu_cau_phan_tich");
  return t("tai_khoan");
}

export function AppShell({
  title,
  eyebrow,
  description,
  actions,
  children,
}: {
  title: string;
  eyebrow?: string;
  description?: string;
  actions?: ReactNode;
  children: ReactNode;
}) {
  const pathname = usePathname() ?? "";
  const router = useRouter();
  const loggedIn = useLoggedIn();
  const loginHref = useLoginHref();
  const t = useT();
  useDocumentLang();
  const theme = useSyncExternalStore(subscribeTheme, readTheme, () => "dark" as const);
  const [mobile, setMobile] = useState(false);
  const [query, setQuery] = useState("");
  const [fetchedMe, setMe] = useState<MeResponse | null>(null);
  const me = loggedIn ? fetchedMe : null;
  const searchRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (
        event.key === "/" &&
        !(event.target instanceof HTMLElement &&
          (event.target.matches("input,textarea,select") ||
            event.target.isContentEditable))
      ) {
        event.preventDefault();
        searchRef.current?.focus();
      }
      if (event.key === "Escape") setMobile(false);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (!loggedIn) return;
    let cancelled = false;
    getMe()
      .then((response) => {
        if (!cancelled) setMe(response);
      })
      .catch((err: unknown) => {
        if (!cancelled && isAuthError(err)) {
          clearSession();
          router.replace(loginHrefForCurrentPage());
        }
      });
    return () => {
      cancelled = true;
    };
  }, [loggedIn, router]);

  function toggleTheme() {
    const next = theme === "dark" ? "light" : "dark";
    window.localStorage.setItem(THEME_KEY, next);
    window.dispatchEvent(new Event(THEME_EVENT));
  }

  async function onLogout() {
    await logoutSession();
    router.push("/login");
  }

  function onSearch(event: React.FormEvent) {
    event.preventDefault();
    const symbol = query.trim().toUpperCase();
    if (!/^[A-Z0-9]{2,16}$/.test(symbol)) return;
    setQuery("");
    router.push(`/analysis?symbol=${encodeURIComponent(symbol)}`);
  }

  const current = currentLabel(pathname, t);
  const context = contextLabel(pathname, t);

  return (
    <div className="terminal min-h-screen" data-theme={theme}>
      <Aurora />
      {mobile ? (
        <button
          type="button"
          aria-label={t("dong_menu")}
          onClick={() => setMobile(false)}
          className="fixed inset-0 z-[39] border-0 bg-black/60 min-[701px]:hidden"
        />
      ) : null}
      <aside
        id="terminal-navigation"
        className={`fixed inset-y-0 left-0 z-40 flex w-[216px] flex-col border-r border-[var(--hairline)] bg-[var(--glass)] px-4 pt-[29px] pb-6 max-[900px]:w-[192px] max-[900px]:px-3 max-[700px]:w-[250px] max-[700px]:bg-[var(--surface)] max-[700px]:transition-transform max-[700px]:duration-[220ms] ${
          mobile ? "max-[700px]:translate-x-0" : "max-[700px]:-translate-x-full"
        }`}
      >
        <Link
          href="/"
          aria-label={t("quantik_trang_chu")}
          className="flex items-center gap-[11px] px-3 text-[25px] font-semibold tracking-[-1px] max-[900px]:gap-2 max-[900px]:px-2 max-[900px]:text-[22px] max-[700px]:text-[25px]"
        >
          <Image
            src="/quantik-logo.jpg"
            width={38}
            height={38}
            alt=""
            className="rounded object-cover max-[900px]:h-8 max-[900px]:w-8 max-[700px]:h-[38px] max-[700px]:w-[38px]"
            priority
          />
          <span>
            Quan<span className="text-[var(--accent)]">Tik</span>
          </span>
        </Link>
        <nav aria-label={t("dieu_huong_chinh")} className="mt-12 grid gap-[7px] max-[700px]:mt-[34px]">
          {navItems(t).map(({ href, label, icon: Icon }) => {
            const active =
              pathname === href ||
              (href === "/account" &&
                (pathname.startsWith("/account") || pathname.startsWith("/orders")));
            return (
              <Link
                key={href}
                href={href}
                aria-current={active ? "page" : undefined}
                onClick={() => setMobile(false)}
                className={`flex items-center gap-3 rounded-md px-3 py-[13px] text-[15px] font-medium max-[900px]:gap-[9px] max-[900px]:px-[9px] max-[900px]:py-3 max-[900px]:text-sm max-[700px]:px-3 max-[700px]:py-3.5 max-[700px]:text-base ${
                  active
                    ? "aurora-card aurora-card-warm border border-[var(--accent)] text-[var(--accent)]"
                    : "border border-transparent text-[var(--muted)] hover:bg-[var(--raised)] hover:text-[var(--text)]"
                }`}
              >
                <Icon size={20} className="shrink-0" />
                <span>{label}</span>
                {active ? <ChevronRight size={16} className="ml-auto" /> : null}
              </Link>
            );
          })}
        </nav>
        <div className="mt-auto grid gap-6 px-3 pt-6 text-sm text-[var(--muted)]">
          <Link href="/" className="flex items-center gap-2.5">
            {t("trang_chu")} <ArrowUpRight size={17} />
          </Link>
          <span>© 2026 QuanTik</span>
        </div>
      </aside>
      <div className="ml-[216px] min-w-0 max-[900px]:ml-[192px] max-[700px]:ml-0">
        <header className="flex h-20 items-center justify-between gap-6 border-b border-[var(--hairline)] bg-[var(--glass)] px-8 max-[1250px]:gap-4 max-[1250px]:px-6 max-[900px]:px-5 max-[700px]:h-auto max-[700px]:min-h-[74px] max-[700px]:flex-wrap max-[700px]:gap-3 max-[700px]:px-[18px] max-[700px]:py-[15px]">
          <div className="flex items-center gap-3 max-[1150px]:hidden max-[700px]:flex">
            <button
              type="button"
              aria-label={mobile ? t("dong_menu") : t("mo_menu")}
              aria-expanded={mobile}
              aria-controls="terminal-navigation"
              onClick={() => setMobile((value) => !value)}
              className="hidden h-10 w-10 shrink-0 items-center justify-center rounded-md border border-[var(--border)] bg-[var(--surface)] text-[var(--muted)] hover:bg-[var(--raised)] hover:text-[var(--text)] max-[700px]:flex"
            >
              {mobile ? <X size={20} /> : <Menu size={20} />}
            </button>
            <span className="flex items-center gap-3 text-sm whitespace-nowrap text-[var(--muted)] max-[700px]:hidden">
              QuanTik <ChevronRight size={15} />{" "}
              <b className="font-medium text-[var(--text)]">{current}</b>
            </span>
          </div>
          <form
            role="search"
            onSubmit={onSearch}
            className="flex w-[min(320px,30vw)] min-w-[150px] items-center gap-2.5 rounded-md border border-[var(--border)] bg-[var(--surface)] px-3 py-[9px] text-[var(--muted)] focus-within:border-[var(--accent)] max-[900px]:w-[260px] max-[700px]:order-3 max-[700px]:w-full"
          >
            <Search size={18} />
            <label className="sr-only" htmlFor="global-search">
              {t("tra_cuu_ma_co_phieu")}
            </label>
            <input
              id="global-search"
              ref={searchRef}
              value={query}
              onChange={(event) => setQuery(event.target.value.toUpperCase())}
              placeholder={t("tim_ma_co_phieu")}
              autoComplete="off"
              className="min-w-0 flex-1 border-0 bg-transparent text-sm text-[var(--text)] outline-none"
            />
            <kbd className="rounded-[3px] border border-[var(--border)] px-[5px] font-mono text-[13px]">
              /
            </kbd>
          </form>
          <div className="flex shrink-0 items-center gap-3.5 max-[700px]:ml-auto max-[700px]:gap-2.5">
            {context ? (
              <span className="flex items-center gap-2 text-sm whitespace-nowrap text-[var(--muted)] max-[900px]:hidden">
                <span className="h-1.5 w-1.5 rounded-full bg-[var(--accent)]" />
                {context}
              </span>
            ) : null}
            {loggedIn ? (
              <span className="flex items-center gap-3 text-sm">
                <Link href="/account" className="max-w-40 truncate hover:underline max-[700px]:max-w-24">
                  {me?.account.display_name || me?.account.email || t("tai_khoan")}
                </Link>
                <button type="button" onClick={onLogout} className="whitespace-nowrap hover:underline">
                  {t("dang_xuat")}
                </button>
              </span>
            ) : (
              <Link href={loginHref} className="text-sm text-[var(--accent)]">
                {t("dang_nhap")}
              </Link>
            )}
            <LocaleToggle />
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={theme === "dark" ? t("chuyen_che_do_sang") : t("chuyen_che_do_toi")}
              className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-md border border-[var(--border)] bg-[var(--surface)] text-[var(--muted)] hover:bg-[var(--raised)] hover:text-[var(--text)]"
            >
              {theme === "dark" ? <Sun size={20} /> : <Moon size={20} />}
            </button>
          </div>
        </header>
        <main
          id="workspace"
          className="mx-auto max-w-[1660px] p-8 max-[1250px]:px-6 max-[1250px]:py-7 max-[900px]:px-5 max-[900px]:py-[26px] max-[700px]:px-[18px] max-[700px]:pt-6 max-[700px]:pb-8"
        >
          <div className="motion-enter">
            {eyebrow ? <p className="eyebrow">{eyebrow}</p> : null}
            <PageHeading title={title} description={description}>
              {actions}
            </PageHeading>
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}

