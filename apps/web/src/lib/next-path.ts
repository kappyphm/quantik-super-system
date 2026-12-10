// Where to send the user after signing in. Only same-site paths are accepted.

const NEXT_KEY = "quantik_login_next";
const DEFAULT_NEXT = "/account";

/** Returns a safe in-app path, or null when the value could leave the site or loop back to login. */
export function safeNext(raw: string | null | undefined): string | null {
  if (!raw) return null;
  if (!raw.startsWith("/") || raw.startsWith("//") || raw.startsWith("/\\")) return null;
  if (raw === "/login" || raw.startsWith("/login/") || raw.startsWith("/login?")) return null;
  try {
    const url = new URL(raw, "https://quantik.invalid");
    if (url.origin !== "https://quantik.invalid") return null;
    return `${url.pathname}${url.search}`;
  } catch {
    return null;
  }
}

export function loginHref(next: string | null | undefined): string {
  const safe = safeNext(next);
  return safe ? `/login?next=${encodeURIComponent(safe)}` : "/login";
}

/** Login URL that brings the user back to the page they are on now. */
export function loginHrefForCurrentPage(): string {
  if (typeof window === "undefined") return "/login";
  return loginHref(`${window.location.pathname}${window.location.search}`);
}

/** Keeps the destination across the Google redirect, which cannot carry it. */
export function rememberNext(next: string): void {
  try {
    window.sessionStorage.setItem(NEXT_KEY, next);
  } catch {
    // Storage unavailable: the user lands on the default page.
  }
}

export function takeNext(): string {
  try {
    const value = safeNext(window.sessionStorage.getItem(NEXT_KEY));
    window.sessionStorage.removeItem(NEXT_KEY);
    return value ?? DEFAULT_NEXT;
  } catch {
    return DEFAULT_NEXT;
  }
}

export function nextOrDefault(raw: string | null | undefined): string {
  return safeNext(raw) ?? DEFAULT_NEXT;
}
