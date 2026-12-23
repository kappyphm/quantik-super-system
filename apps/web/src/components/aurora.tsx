"use client";

import { useLayoutEffect, useRef } from "react";

/** Moving colour field behind a `.terminal` screen. Styles live in public/aurora.css, shared with the derivatives desk. */
export function Aurora() {
  const ref = useRef<HTMLDivElement>(null);

  // Each screen mounts its own shell. Pinning the animations to the document
  // timeline keeps the field moving smoothly across navigation instead of restarting.
  useLayoutEffect(() => {
    for (const animation of ref.current?.getAnimations({ subtree: true }) ?? []) {
      animation.startTime = 0;
    }
  }, []);

  return (
    <div ref={ref} className="aurora" aria-hidden="true">
      <i />
      <i />
      <i />
      <i />
      <i />
    </div>
  );
}
