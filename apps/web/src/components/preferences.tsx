"use client";
import { createContext, useContext, useEffect, useState, useSyncExternalStore, type ReactNode } from "react";

const Context = createContext<{ theme: string; toggleTheme: () => void }>({ theme: "dark", toggleTheme: () => {} });
export function Preferences({ children }: { children: ReactNode }) {
  const [theme, setTheme] = useState("dark");
  const [loaded, setLoaded] = useState(false);
  useEffect(() => {
    try { if (localStorage.getItem("quantik.design.theme") === "light") setTheme("light"); }
    catch { /* Storage có thể bị tắt ở chế độ riêng tư. */ }
    setLoaded(true);
  }, []);
  useEffect(() => {
    if (!loaded) return;
    try { localStorage.setItem("quantik.design.theme", theme); } catch { /* bỏ qua */ }
  }, [theme, loaded]);
  return <Context.Provider value={{ theme, toggleTheme: () => setTheme(value => (value === "dark" ? "light" : "dark")) }}>{children}</Context.Provider>;
}
export const usePreferences = () => useContext(Context);

let sample = false;
const sampleListeners = new Set<() => void>();
/** true khi gateway chạy bằng dữ liệu mẫu; giá trị do layout (server) công bố qua SampleFlag. */
export function useSampleMode() {
  return useSyncExternalStore(fn => { sampleListeners.add(fn); return () => { sampleListeners.delete(fn); }; }, () => sample, () => false);
}
export function SampleFlag({ value }: { value: boolean }) {
  useEffect(() => { sample = value; sampleListeners.forEach(fn => fn()); }, [value]);
  return null;
}
