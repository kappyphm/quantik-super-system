"use client";

import { useCallback, useSyncExternalStore } from "react";

// Symbols the user follows on the price board, kept in this browser only.
const KEY = "quantik_watchlist";
const EVENT = "quantik-watchlist-change";
const EMPTY: string[] = [];
let cache: { raw: string | null; list: string[] } = { raw: null, list: EMPTY };

function read(): string[] {
  const raw = window.localStorage.getItem(KEY);
  if (raw === cache.raw) return cache.list;
  let list = EMPTY;
  try {
    const parsed: unknown = raw ? JSON.parse(raw) : [];
    if (Array.isArray(parsed)) list = parsed.filter((s): s is string => typeof s === "string");
  } catch {
    list = EMPTY;
  }
  cache = { raw, list };
  return list;
}

function subscribe(onChange: () => void) {
  window.addEventListener("storage", onChange);
  window.addEventListener(EVENT, onChange);
  return () => {
    window.removeEventListener("storage", onChange);
    window.removeEventListener(EVENT, onChange);
  };
}

export function useWatchlist() {
  const watchlist = useSyncExternalStore(subscribe, read, () => EMPTY);
  const toggleWatch = useCallback((symbol: string) => {
    const current = read();
    const next = current.includes(symbol) ? current.filter((s) => s !== symbol) : [...current, symbol];
    window.localStorage.setItem(KEY, JSON.stringify(next));
    window.dispatchEvent(new Event(EVENT));
  }, []);
  return { watchlist, toggleWatch };
}
