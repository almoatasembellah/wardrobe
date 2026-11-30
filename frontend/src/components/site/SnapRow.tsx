"use client";

import { Children, useEffect, useRef, type ReactNode } from "react";

/**
 * Phones/tablets: a swipe row that snaps each card to the centre; the centred card is full
 * size and its neighbours shrink and fade a little. Desktop: a normal 4-column grid.
 */
export function SnapRow({ children }: { children: ReactNode }) {
  const row = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = row.current!;
    const phone = window.matchMedia("(max-width: 1023px)");
    let frame = 0;
    const update = () => {
      frame = 0;
      const items = el.querySelectorAll<HTMLElement>(".snap-item");
      if (!phone.matches) {
        items.forEach((it) => it.style.removeProperty("--s"));
        return;
      }
      const box = el.getBoundingClientRect();
      const centre = box.left + box.width / 2;
      items.forEach((it) => {
        const r = it.getBoundingClientRect();
        const d = Math.min(1, Math.abs(r.left + r.width / 2 - centre) / (box.width * 0.6));
        it.style.setProperty("--s", (1 - d * 0.1).toFixed(3));
        it.style.setProperty("--o", (1 - d * 0.35).toFixed(3));
      });
    };
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(update);
    };
    update();
    el.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      el.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (frame) cancelAnimationFrame(frame);
    };
  }, []);

  return (
    <div ref={row} className="snap-row lg:grid lg:grid-cols-4 lg:gap-x-6 lg:gap-y-10">
      {Children.map(children, (child) => (
        <div className="snap-item">{child}</div>
      ))}
    </div>
  );
}
