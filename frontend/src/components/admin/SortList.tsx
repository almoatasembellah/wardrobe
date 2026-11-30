"use client";

import { useState, type ReactNode } from "react";

export const move = <T,>(list: T[], from: number, to: number): T[] => {
  if (to < 0 || to >= list.length || from === to) return list;
  const next = [...list];
  const [item] = next.splice(from, 1);
  next.splice(to, 0, item);
  return next;
};

/** A list you can reorder by dragging (desktop) or with the arrow buttons (phones, keyboard). */
export function SortList<T>({
  items,
  keyOf,
  onChange,
  render,
  disabled,
}: {
  items: T[];
  keyOf: (t: T) => string;
  onChange: (next: T[]) => void;
  render: (t: T, i: number) => ReactNode;
  disabled?: boolean;
}) {
  const [drag, setDrag] = useState<number | null>(null);
  const [over, setOver] = useState<number | null>(null);
  return (
    <ol className="space-y-2">
      {items.map((t, i) => (
        <li
          key={keyOf(t)}
          draggable={!disabled}
          onDragStart={(e) => {
            setDrag(i);
            e.dataTransfer.effectAllowed = "move";
          }}
          onDragOver={(e) => {
            if (drag === null) return;
            e.preventDefault();
            setOver(i);
          }}
          onDrop={(e) => {
            e.preventDefault();
            if (drag !== null) onChange(move(items, drag, i));
            setDrag(null);
            setOver(null);
          }}
          onDragEnd={() => {
            setDrag(null);
            setOver(null);
          }}
          className={`flex flex-wrap items-center gap-3 rounded-2xl border bg-card px-3 py-2.5 transition ${
            over === i && drag !== i ? "border-[var(--accent)] ring-2 ring-[var(--accent)]/20" : "border-line"
          } ${drag === i ? "opacity-50" : ""}`}
        >
          {!disabled && (
            <span className="cursor-grab select-none text-ink-muted" aria-hidden title="Drag to reorder">
              ⠿
            </span>
          )}
          <span className="w-6 text-center text-sm font-semibold tabular-nums text-ink-muted">{i + 1}</span>
          <div className="min-w-0 flex-1">{render(t, i)}</div>
          {!disabled && (
            <span className="ms-auto flex gap-1">
              <button type="button" onClick={() => onChange(move(items, i, i - 1))} disabled={i === 0} className="grid size-10 place-items-center rounded-full border border-line disabled:opacity-30" aria-label="Move up">
                ↑
              </button>
              <button type="button" onClick={() => onChange(move(items, i, i + 1))} disabled={i === items.length - 1} className="grid size-10 place-items-center rounded-full border border-line disabled:opacity-30" aria-label="Move down">
                ↓
              </button>
            </span>
          )}
        </li>
      ))}
    </ol>
  );
}
