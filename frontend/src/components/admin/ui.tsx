"use client";

import { useEffect, useState, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes } from "react";

export function Button({
  variant = "primary",
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "danger" | "accent" }) {
  const styles = {
    primary: "bg-ink text-white hover:bg-ink/85 shadow-sm",
    accent: "bg-[var(--accent)] text-white hover:brightness-110 shadow-sm",
    secondary: "border border-line bg-card hover:border-ink/40",
    danger: "border border-sale/40 bg-card text-sale hover:bg-sale hover:text-white",
  }[variant];
  return (
    <button
      {...props}
      className={`inline-flex min-h-10 items-center justify-center gap-2 rounded-full px-4 py-2 text-sm font-medium transition active:scale-[0.97] disabled:cursor-not-allowed disabled:opacity-50 disabled:active:scale-100 ${styles} ${className}`}
    />
  );
}

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <label className="block space-y-1 text-sm">
      <span className="text-xs font-medium uppercase tracking-wider text-ink-muted">{label}</span>
      {children}
      {hint && <span className="block text-xs text-ink-muted">{hint}</span>}
    </label>
  );
}

export const inputClass =
  "w-full min-h-11 rounded-xl border border-line bg-card px-3 py-2 outline-none transition focus:border-[var(--accent)] focus:ring-4 focus:ring-[var(--accent-soft)]";

export function Input(props: InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} className={`${inputClass} ${props.className ?? ""}`} />;
}

export function Select({
  options,
  ...props
}: SelectHTMLAttributes<HTMLSelectElement> & { options: (string | [string, string])[] }) {
  return (
    <select {...props} className={`${inputClass} ${props.className ?? ""}`}>
      {options.map((o) => {
        const [value, label] = Array.isArray(o) ? o : [o, o];
        return (
          <option key={value} value={value}>
            {label}
          </option>
        );
      })}
    </select>
  );
}

const BADGE: Record<string, string> = {
  active: "bg-green-100 text-green-900",
  verified: "bg-blue-100 text-blue-900",
  available: "bg-green-100 text-green-900",
  succeeded: "bg-green-100 text-green-900",
  resolved: "bg-green-100 text-green-900",
  reviewed: "bg-blue-100 text-blue-900",
  brand_verified: "bg-blue-100 text-blue-900",
  pending: "bg-amber-100 text-amber-900",
  review: "bg-amber-100 text-amber-900",
  open: "bg-amber-100 text-amber-900",
  extracted: "bg-amber-100 text-amber-900",
  unknown: "bg-neutral-100 text-neutral-700",
  inactive: "bg-neutral-200 text-neutral-700",
  unavailable: "bg-neutral-200 text-neutral-700",
  removed: "bg-red-100 text-red-900",
  failed: "bg-red-100 text-red-900",
  denied: "bg-red-100 text-red-900",
  high: "bg-red-100 text-red-900",
  critical: "bg-red-200 text-red-900",
};

export function Badge({ value }: { value: string | null | undefined }) {
  if (!value) return <span className="text-ink-muted">—</span>;
  return (
    <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium ${BADGE[value] ?? "bg-surface text-ink"}`}>
      {value.replace(/_/g, " ")}
    </span>
  );
}

export function PageHeader({ title, actions, subtitle }: { title: string; actions?: ReactNode; subtitle?: ReactNode }) {
  return (
    <div className="admin-enter mb-7 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-1 max-w-3xl text-ink-muted">{subtitle}</p>}
      </div>
      <div className="flex flex-wrap items-center gap-2">{actions}</div>
    </div>
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`admin-card p-5 ${className}`}>{children}</div>;
}

/**
 * Centered confirmation dialog with a dimmed backdrop, a clear title and obvious
 * primary / cancel actions. `confirmText` makes the person type a word (e.g. the
 * brand name) before the primary button unlocks.
 */
export function ConfirmDialog({
  title,
  children,
  confirmLabel,
  tone = "danger",
  confirmText,
  busy = false,
  onCancel,
  onConfirm,
}: {
  title: string;
  children: ReactNode;
  confirmLabel: string;
  tone?: "danger" | "primary";
  confirmText?: string;
  busy?: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  const [typed, setTyped] = useState("");
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && !busy && onCancel();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onCancel, busy]);
  const unlocked = !confirmText || typed.trim().toLowerCase() === confirmText.trim().toLowerCase();
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-title"
      className="fixed inset-0 z-50 grid place-items-center bg-ink/45 p-4 backdrop-blur-sm"
      onClick={() => !busy && onCancel()}
    >
      <div className="admin-pop w-full max-w-lg rounded-3xl bg-card p-6 shadow-2xl sm:p-7" onClick={(e) => e.stopPropagation()}>
        <h2 id="confirm-title" className="text-xl font-semibold tracking-tight">
          {title}
        </h2>
        <div className="mt-3 space-y-3 text-[15px] text-ink-soft">{children}</div>
        {confirmText && (
          <label className="mt-5 block space-y-1.5 text-sm">
            <span className="text-ink-muted">
              Type <b className="text-ink">{confirmText}</b> to confirm
            </span>
            <input autoFocus value={typed} onChange={(e) => setTyped(e.target.value)} className={inputClass} />
          </label>
        )}
        <div className="mt-6 flex flex-wrap justify-end gap-2">
          <Button variant="secondary" onClick={onCancel} disabled={busy} autoFocus={!confirmText}>
            Cancel
          </Button>
          <Button variant={tone === "danger" ? "danger" : "primary"} onClick={onConfirm} disabled={!unlocked || busy} className={tone === "danger" ? "!bg-sale !text-white" : ""}>
            {busy ? "Working…" : confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}

export function ErrorNote({ error }: { error: string | null }) {
  return error ? (
    <p role="alert" className="my-3 rounded-xl border border-sale/30 bg-red-50 px-4 py-3 text-sm text-sale">
      {error}
    </p>
  ) : null;
}

export function Pager({
  page,
  total,
  pageSize,
  onPage,
}: {
  page: number;
  total: number;
  pageSize: number;
  onPage: (p: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className="mt-4 flex items-center justify-between text-sm text-ink-muted">
      <span>{total} total</span>
      <div className="flex items-center gap-2">
        <Button variant="secondary" disabled={page <= 1} onClick={() => onPage(page - 1)}>
          ‹ Prev
        </Button>
        <span>
          {page} / {pages}
        </span>
        <Button variant="secondary" disabled={page >= pages} onClick={() => onPage(page + 1)}>
          Next ›
        </Button>
      </div>
    </div>
  );
}

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });
}

export function Table({ head, children }: { head: string[]; children: ReactNode }) {
  return (
    <div className="admin-card admin-enter overflow-x-auto" tabIndex={0} role="region" aria-label="Table">
      <table className="w-full text-[14.5px] [&_td]:py-3 [&_tr]:transition-colors [&_tbody_tr:hover]:bg-bg/70">
        <thead className="border-b border-line text-left text-xs uppercase tracking-wider text-ink-muted">
          <tr>
            {head.map((h, i) => (
              // Index key: headers are static and several columns have an empty title.
              <th key={i} className="px-3 py-3 font-medium">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">{children}</tbody>
      </table>
    </div>
  );
}
