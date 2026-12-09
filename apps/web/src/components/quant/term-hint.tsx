"use client";

import { CircleHelp } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";

/** Small "?" button that explains a term on hover, focus or tap. */
export function TermHint({
  label,
  children,
  placement = "top",
}: {
  label: string;
  children: string;
  placement?: "top" | "bottom";
}) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const ref = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    const onPointer = (event: PointerEvent) => {
      if (!ref.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("pointerdown", onPointer);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("pointerdown", onPointer);
    };
  }, [open]);

  return (
    <span
      ref={ref}
      className="relative inline-flex align-middle"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        type="button"
        aria-label={label}
        aria-expanded={open}
        aria-describedby={open ? id : undefined}
        onClick={() => setOpen(true)}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        className="inline-flex h-5 w-5 items-center justify-center rounded-full text-[var(--muted)] hover:text-[var(--accent)]"
      >
        <CircleHelp size={14} aria-hidden="true" />
      </button>
      {open ? (
        <span
          id={id}
          role="tooltip"
          className={`motion-pop absolute ${
            placement === "top" ? "bottom-[calc(100%+8px)]" : "top-[calc(100%+8px)]"
          } left-1/2 z-30 w-[min(280px,80vw)] -translate-x-1/2 rounded border border-[var(--border)] bg-[var(--surface)] p-3 text-left text-[13px] leading-[1.6] font-sans font-normal tracking-normal whitespace-normal normal-case text-[var(--text)] shadow-[0_16px_40px_#0006]`}
        >
          {children}
        </span>
      ) : null}
    </span>
  );
}
