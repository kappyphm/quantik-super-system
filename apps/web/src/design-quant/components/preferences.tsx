"use client";

import { useSyncExternalStore } from "react";

function readTheme(): "dark" | "light" {
  if (typeof document === "undefined") return "dark";
  const el = document.querySelector("[data-theme]");
  return el?.getAttribute("data-theme") === "light" ? "light" : "dark";
}

function subscribe(onChange: () => void) {
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, { subtree: true, attributes: true, attributeFilter: ["data-theme"] });
  return () => observer.disconnect();
}

/** Theme of the surrounding workspace shell, for term popovers. */
export function usePreferences() {
  const theme = useSyncExternalStore(subscribe, readTheme, () => "dark" as const);
  return { theme };
}
