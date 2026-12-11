"use client";

import { useEffect, useState } from "react";
import { AGR_INDEX_DEFINITIONS, connectAgrPriceboard, expandAgrIndexRecord, expandAgrRecord, mergeAgrRecord, toAgrIndices, toAgrStock, type AgrRecord, type Stock } from "./agr-priceboard";
import type { DictionaryKey } from "./dictionary";

export function useAgrPriceboard() {
  const [items, setItems] = useState<Stock[]>([]);
  const [status, setStatus] = useState<DictionaryKey>("agr_dang_ket_noi");
  const [tradingDate, setTradingDate] = useState("");
  const [indices, setIndices] = useState(() => toAgrIndices(new Map()));
  const [indexStatus, setIndexStatus] = useState<DictionaryKey>("agr_dang_tai_chi_so");
  useEffect(() => {
    let disposed = false, ready = false, synced = false, attempts = 0;
    let records = new Map<string, AgrRecord>();
    const indexRecords = new Map<string, AgrRecord>();
    let retry: ReturnType<typeof setTimeout> | undefined;
    let snapshotRetry: ReturnType<typeof setTimeout> | undefined;
    let flush: ReturnType<typeof setTimeout> | undefined;
    let stopSocket: (() => void) | undefined;
    let request: AbortController | undefined;
    const publish = () => {
      if (disposed || flush) return;
      flush = setTimeout(() => {
        flush = undefined;
        if (disposed) return;
        const rows = [...records.values()].map((row) => toAgrStock(row)).filter((row): row is Stock => row !== null);
        setItems(rows);
        setIndices(toAgrIndices(indexRecords));
        setTradingDate(String([...records.values()].find((row) => row.tradingdate)?.tradingdate ?? ""));
      }, 200);
    };
    const mergeIndices = (rows: AgrRecord[]) => {
      for (const raw of rows) {
        const row = expandAgrIndexRecord(raw), code = String(row.marketCode ?? "");
        if (AGR_INDEX_DEFINITIONS.some(item => item.code === code)) indexRecords.set(code, mergeAgrRecord(indexRecords.get(code), row));
      }
      publish();
    };
    const merge = (rows: AgrRecord[]) => {
      for (const raw of rows) {
        const row = expandAgrRecord(raw), symbol = String(row.symbol ?? "");
        if (symbol) records.set(symbol, mergeAgrRecord(records.get(symbol), row));
      }
      publish();
    };
    const snapshot = async (reset = false) => {
      request?.abort();
      const controller = new AbortController(); request = controller;
      clearTimeout(snapshotRetry);
      synced = false;
      // Keep updates received while the snapshot is in flight, including on a new session.
      const buffered: AgrRecord[] = [];
      const bufferedIndices: AgrRecord[] = [];
      pending = buffered;
      pendingIndices = bufferedIndices;
      setIndexStatus("agr_dang_cap_nhat_chi_so");
      if (ready) setStatus("agr_dang_dong_bo");
      try {
        const response = await fetch("/api/market/agr", { signal: controller.signal, cache: "no-store" });
        if (!response.ok) throw new Error("snapshot");
        const body = await response.json();
        if (!Array.isArray(body.records) || !body.records.length) throw new Error("snapshot");
        if (disposed || controller.signal.aborted) return;
        if (reset) records = new Map();
        merge(body.records); merge(buffered); pending = null;
        const receivedIndices = new Map<string, AgrRecord>((Array.isArray(body.indices) ? body.indices : []).map((raw: AgrRecord) => {
          const row = expandAgrIndexRecord(raw);
          return [String(row.marketCode), row];
        }));
        if (Array.isArray(body.indices)) {
          mergeIndices([...receivedIndices.values()]); mergeIndices(bufferedIndices);
        }
        pendingIndices = null;
        const complete = toAgrIndices(receivedIndices).every(row => row.value !== null && row.change !== null);
        setIndexStatus(complete ? "chi_so_thi_truong" : "agr_chua_cap_nhat_chi_so");
        if (!complete) snapshotRetry = setTimeout(() => { void snapshot(); }, 10000);
        synced = true;
        setStatus(ready ? "agr_da_ket_noi" : "agr_mat_ket_noi");
      } catch {
        if (disposed || controller.signal.aborted) return;
        pending = null;
        pendingIndices = null;
        setIndexStatus("agr_chua_cap_nhat_chi_so");
        setStatus("agr_chua_dong_bo");
        snapshotRetry = setTimeout(() => { void snapshot(reset); }, 10000);
      }
    };
    let pending: AgrRecord[] | null = null;
    let pendingIndices: AgrRecord[] | null = null;
    const connect = () => {
      if (disposed) return;
      setStatus("agr_dang_ket_noi");
      stopSocket = connectAgrPriceboard({
        onReady: () => { ready = true; attempts = 0; void snapshot(true); },
        onRecords: (rows) => { if (pending) pending.push(...rows); merge(rows); },
        onIndices: (rows) => { if (pendingIndices) pendingIndices.push(...rows); mergeIndices(rows); },
        onReset: () => { void snapshot(true); },
        onDisconnect: () => {
          if (disposed) return;
          ready = false;
          setIndexStatus("agr_gian_doan");
          setStatus(synced ? "agr_mat_ket_noi" : "agr_chua_co_ket_noi");
          retry = setTimeout(connect, Math.min(30000, 1000 * 2 ** attempts++) + Math.random() * 500);
        },
      });
    };
    void snapshot(); connect();
    const resume = () => { if (document.visibilityState === "visible") void snapshot(true); };
    document.addEventListener("visibilitychange", resume);
    return () => {
      disposed = true; request?.abort(); stopSocket?.();
      clearTimeout(retry); clearTimeout(snapshotRetry); clearTimeout(flush);
      document.removeEventListener("visibilitychange", resume);
    };
  }, []);
  return { items, status, tradingDate, indices, indexStatus };
}
