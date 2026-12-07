"use client";

import { useCallback, useEffect, useSyncExternalStore } from "react";

import { DICTIONARY, type DictionaryKey } from "./dictionary";

export type { DictionaryKey } from "./dictionary";

export type Locale = "vi" | "en";

const LOCALE_KEY = "quantik_locale";
const LOCALE_EVENT = "quantik-locale-change";

function readLocale(): Locale {
  return window.localStorage.getItem(LOCALE_KEY) === "en" ? "en" : "vi";
}

function readServerLocale(): Locale {
  return "vi";
}

function subscribeLocale(onChange: () => void) {
  window.addEventListener("storage", onChange);
  window.addEventListener(LOCALE_EVENT, onChange);
  return () => {
    window.removeEventListener("storage", onChange);
    window.removeEventListener(LOCALE_EVENT, onChange);
  };
}

export function setLocale(locale: Locale) {
  window.localStorage.setItem(LOCALE_KEY, locale);
  window.dispatchEvent(new Event(LOCALE_EVENT));
}

export function useLocale(): Locale {
  return useSyncExternalStore(subscribeLocale, readLocale, readServerLocale);
}

export type Translate = (
  key: DictionaryKey,
  vars?: Record<string, string | number>,
) => string;

export function useT(): Translate {
  const locale = useLocale();
  return useCallback(
    (key: DictionaryKey, vars?: Record<string, string | number>) => {
      let text: string = DICTIONARY[key][locale];
      if (vars) {
        for (const [name, value] of Object.entries(vars)) {
          text = text.replaceAll(`{${name}}`, String(value));
        }
      }
      return text;
    },
    [locale],
  );
}

export function useDocumentLang() {
  const locale = useLocale();
  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);
}

export function numberLocale(locale: Locale): string {
  return locale === "en" ? "en-US" : "vi-VN";
}

export function currentLocale(): Locale {
  return typeof window === "undefined" ? "vi" : readLocale();
}
