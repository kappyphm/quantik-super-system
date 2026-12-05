"use client";
import { accountStyles } from "@/components/account/styles";
import { cloneElement, isValidElement, useCallback, useEffect, useId, useRef, useState, type ReactElement, type ReactNode } from "react";
import { ApiError } from "@/lib/api/client";
import type { Page } from "@/lib/api/types";

/** Tải một tài nguyên; đổi `deps` thì tải lại, `reload` buộc tải lại. */
export function useResource<T>(load: (signal: AbortSignal) => Promise<T>, deps: readonly unknown[] = []) {
    const [value, setValue] = useState<{ data?: T; error?: Error; loading: boolean }>({ loading: true });
    const [version, setVersion] = useState(0);
    const loader = useRef(load);
    loader.current = load;
    const reload = useCallback(() => setVersion(v => v + 1), []);
    useEffect(() => {
        const controller = new AbortController();
        setValue(old => ({ ...old, loading: true }));
        loader.current(controller.signal)
            .then(data => setValue({ data, loading: false }))
            .catch(error => { if (!controller.signal.aborted) setValue(old => ({ ...old, error, loading: false })); });
        return () => controller.abort();
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [version, ...deps]);
    return { ...value, reload };
}
export function ErrorNotice({ error }: { error?: Error | null }) {
    return error ? <div className="account-notice negative [padding:16px] [border-width:1px] [border-style:solid] [border-color:var(--border)] [border-left-width:3px] [border-left-style:solid] [border-left-color:var(--accent)] [border-radius:4px] [line-height:1.7] [margin:16px_0] [overflow-wrap:anywhere] [&_small]:block [&_small]:[font-size:11px] [.terminal_&]:[color:var(--negative)]" role="alert">{error.message}{error instanceof ApiError && <small>Mã lỗi: {error.code}</small>}</div> : null;
}
export function ResourceState({ loading, data, error, retry }: { loading: boolean; data?: unknown; error?: Error; retry: () => void }) {
    return <>{loading && !data && <p role="status">Đang tải…</p>}<ErrorNotice error={error}/>{error && <button className={accountStyles.buttonSecondary} onClick={retry}>Tải lại</button>}</>;
}
export function Field({ label, children }: { label: string; children: ReactNode }) {
    const id = useId();
    return <label className="account-field grid [gap:8px] [font-size:12px] [margin:10px_0] min-w-0 [&_input:not([type=checkbox])]:box-border [&_input:not([type=checkbox])]:w-full [&_input:not([type=checkbox])]:[min-height:44px] [&_input:not([type=checkbox])]:[border-width:1px] [&_input:not([type=checkbox])]:[border-style:solid] [&_input:not([type=checkbox])]:[border-color:var(--border)] [&_input:not([type=checkbox])]:[background:var(--surface)] [&_input:not([type=checkbox])]:[color:inherit] [&_input:not([type=checkbox])]:[padding:12px] [&_input:not([type=checkbox])]:[border-radius:4px] [&_input:not([type=checkbox])]:[font:inherit] [&_select]:box-border [&_select]:w-full [&_select]:[min-height:44px] [&_select]:[border-width:1px] [&_select]:[border-style:solid] [&_select]:[border-color:var(--border)] [&_select]:[background:var(--surface)] [&_select]:[color:inherit] [&_select]:[padding:12px] [&_select]:[border-radius:4px] [&_select]:[font:inherit] [&_:focus-visible]:[outline:2px_solid_var(--accent)] [&_:focus-visible]:[outline-offset:2px]"><span id={id}>{label}</span>{isValidElement(children) ? cloneElement(children as ReactElement<{ "aria-labelledby"?: string }>, { "aria-labelledby": id }) : children}</label>;
}
export function Confirm({ title, children, busy, onCancel, onConfirm }: { title: string; children: ReactNode; busy: boolean; onCancel: () => void; onConfirm: () => void }) {
    return <section tabIndex={-1} className="account-confirm [border-width:1px] [border-style:solid] [border-color:var(--accent)] [background:var(--surface)] [padding:22px] [margin:22px_0] [border-radius:4px] [overflow-wrap:anywhere] [&_p]:[line-height:1.7] [&_p]:[font-size:13px]" aria-label={title}><h3>{title}</h3>{children}<div className={accountStyles.actions}><button type="button" className={accountStyles.buttonSecondary} disabled={busy} onClick={onCancel}>Quay lại</button><button type="button" className={accountStyles.buttonPrimary} disabled={busy} onClick={onConfirm}>{busy ? "Đang xử lý…" : "Xác nhận"}</button></div></section>;
}
export type Column<T> = { key: string; label: string; render: (row: T) => ReactNode };
export function DataTable<T>({ items, columns }: { items: T[]; columns: Column<T>[] }) {
    if (!items.length)
        return <p className="muted [.terminal_&]:[color:var(--muted)]">Chưa có dữ liệu.</p>;
    return <div className={accountStyles.table} tabIndex={0} role="region" aria-label="Bảng dữ liệu; cuộn ngang để xem"><table><thead><tr>{columns.map(col => <th key={col.key}>{col.label}</th>)}</tr></thead><tbody>{items.map((row, i) => <tr key={i}>{columns.map(col => <td key={col.key}>{col.render(row)}</td>)}</tr>)}</tbody></table></div>;
}
/** Bảng phân trang theo cursor. */
export function PagedTable<T>({ fetchPage, columns, filter }: { fetchPage: (cursor: string | undefined, signal: AbortSignal) => Promise<Page<T>>; columns: Column<T>[]; filter?: (row: T) => boolean }) {
    const [cursors, setCursors] = useState<string[]>([]);
    const cursor = cursors.at(-1);
    const result = useResource(signal => fetchPage(cursor, signal), [cursor]);
    const items = result.data ? (filter ? result.data.items.filter(filter) : result.data.items) : [];
    return <><ResourceState {...result} retry={result.reload}/>{result.data && <DataTable items={items} columns={columns}/>}<div className={accountStyles.actions}><button className={accountStyles.buttonSecondary} disabled={result.loading} onClick={result.reload}>Cập nhật</button><button className={accountStyles.buttonSecondary} disabled={!cursors.length || result.loading} onClick={() => setCursors(v => v.slice(0, -1))}>Trang trước</button><button className={accountStyles.buttonSecondary} disabled={!result.data?.next_cursor || result.loading || !!result.error} onClick={() => setCursors(v => [...v, result.data!.next_cursor!])}>Trang sau</button></div></>;
}
