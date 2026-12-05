"use client";
import { useEffect, useId, useRef, type ReactNode } from "react";
import { X } from "lucide-react";
import s from "./kit/kit.module.css";
import m from "./kit/modal.module.css";
import { Card } from "./kit/kit";

export function PageHeading({ title, description, children }: { title: string; description?: string; children?: ReactNode }) {
  return <div className={s.pageHead}><div><h1>{title}</h1>{description && <p>{description}</p>}</div>{children && <div className={s.pageActions}>{children}</div>}</div>;
}
export function Panel({ title, action, children, className = "" }: { title: string; action?: ReactNode; children: ReactNode; className?: string }) {
  return <Card title={title} action={action} className={className}>{children}</Card>;
}
export function Modal({ title, onClose, children, className = "" }: { title: ReactNode; onClose: () => void; children: ReactNode; className?: string; draggable?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const previous = document.activeElement;
    if (!el.open) el.showModal();
    return () => { if (el.open) el.close(); if (previous instanceof HTMLElement && previous.isConnected) previous.focus(); };
  }, []);
  return <dialog ref={ref} className={`${m.dialog} ${className}`} aria-labelledby={titleId} onCancel={e => { e.preventDefault(); onClose(); }}
    onClick={e => { if (e.target === e.currentTarget) { const b = e.currentTarget.getBoundingClientRect(); if (e.clientX < b.left || e.clientX > b.right || e.clientY < b.top || e.clientY > b.bottom) onClose(); } }}>
    <header className={m.head}><h2 id={titleId}>{title}</h2><button autoFocus className={m.close} onClick={onClose} aria-label="Đóng"><X size={20}/></button></header>
    {children}
  </dialog>;
}
export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return <div style={{ padding: "40px 16px", textAlign: "center" }}><h3 style={{ margin: 0, fontSize: 18 }}>{title}</h3>{children && <p style={{ color: "var(--muted)" }}>{children}</p>}</div>;
}
