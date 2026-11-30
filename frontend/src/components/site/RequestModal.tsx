"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";

import type { Locale } from "@/lib/i18n";
import { openRequest, startScroll, stopScroll, type RequestTopic } from "@/lib/scroll";
import { site } from "@/lib/siteCopy";

import { PillInner } from "./Kit";
import { LogoMark, XIcon } from "./Marks";

/** Any button that opens the request modal. */
export function RequestButton({
  topic = "other",
  children,
  variant = "dark",
  arrow,
  className,
}: {
  topic?: RequestTopic;
  children: ReactNode;
  variant?: "dark" | "light" | "outline";
  arrow?: "right" | "up-right";
  className?: string;
}) {
  if (className) {
    return (
      <button type="button" className={className} onClick={() => openRequest(topic)}>
        {children}
      </button>
    );
  }
  return (
    <button type="button" className="pill-root" onClick={() => openRequest(topic)}>
      <PillInner variant={variant} arrow={arrow}>
        {children}
      </PillInner>
    </button>
  );
}

type Phase = "closed" | "open" | "closing";

/** Contact / brand listing form. Saved through POST /api/v1/contact and read in the admin. */
export function RequestModal({ locale }: { locale: Locale }) {
  const c = site(locale).request;
  const [phase, setPhase] = useState<Phase>("closed");
  const [shown, setShown] = useState(false);
  const [topic, setTopic] = useState<RequestTopic>("other");
  const [state, setState] = useState<"form" | "sending" | "done">("form");
  const [error, setError] = useState<string | null>(null);
  const opener = useRef<HTMLElement | null>(null);
  const form = useRef<HTMLFormElement>(null);

  useEffect(() => {
    const onOpen = (e: Event) => {
      opener.current = document.activeElement as HTMLElement | null;
      setTopic((e as CustomEvent<{ topic: RequestTopic }>).detail?.topic ?? "other");
      setPhase("open");
      setTimeout(() => setShown(true), 20);
    };
    window.addEventListener("dolaba:request", onOpen);
    return () => window.removeEventListener("dolaba:request", onOpen);
  }, []);

  const close = useCallback(() => {
    setPhase("closing");
    setShown(false);
    setTimeout(() => {
      setPhase("closed");
      setState("form");
      setError(null);
      form.current?.reset();
      opener.current?.focus?.();
    }, 350);
  }, []);

  useEffect(() => {
    if (phase !== "open") return;
    stopScroll();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && close();
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      startScroll();
    };
  }, [phase, close]);

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>;
    setState("sending");
    setError(null);
    try {
      const r = await fetch("/api/v1/contact", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...data, locale, brand_name: data.brand_name || null, website: data.website || null }),
      });
      if (r.status === 429) throw new Error(c.tooMany);
      if (!r.ok) throw new Error(c.failed);
      setState("done");
    } catch (err) {
      setError(err instanceof Error && err.message !== "Failed to fetch" ? err.message : c.failed);
      setState("form");
    }
  }

  if (phase === "closed") return null;
  const label = "text-xs font-medium uppercase tracking-[0.025em] text-[rgb(17_17_17/0.5)]";

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="request-title"
      data-lenis-prevent
      onClick={close}
      className={`fixed inset-0 z-[110] flex items-end justify-center overflow-y-auto bg-[rgb(17_17_17/0.3)] p-4 backdrop-blur-[16px] sm:items-center ${
        shown ? "is-open" : ""
      } ${phase === "closing" ? "is-closing" : ""}`}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="modal-panel relative w-full max-w-lg overflow-hidden rounded-[2rem] bg-white p-6 text-[#111] shadow-2xl ring-1 ring-[#e6e5e2] sm:p-8"
      >
        <button
          type="button"
          onClick={close}
          aria-label={site(locale).close}
          className="absolute end-4 top-4 grid size-9 place-items-center rounded-full bg-[#f1f0ee] text-[rgb(17_17_17/0.6)] transition-colors hover:bg-[#e3e2df] hover:text-[#111]"
        >
          <XIcon />
        </button>

        {state === "done" ? (
          <div className="flex flex-col items-center gap-4 py-8 text-center">
            <span className="grid size-14 place-items-center rounded-full bg-[#0a0a0a] text-2xl text-[#cf8047]">
              <LogoMark />
            </span>
            <h2 id="request-title" className="text-2xl font-semibold">
              {c.doneTitle}
            </h2>
            <p className="max-w-[32ch] text-sm text-[rgb(17_17_17/0.6)]">{c.doneText}</p>
            <button type="button" className="pill-root" onClick={close} autoFocus>
              <PillInner variant="dark">{site(locale).close}</PillInner>
            </button>
          </div>
        ) : (
          <>
            <div className="mb-6 flex flex-col gap-1.5 pe-10">
              <p className="inline-flex items-center gap-2 text-sm font-medium text-[rgb(17_17_17/0.6)]">
                <span className="size-1.5 rounded-full bg-[var(--accent)]" /> {c.eyebrow}
              </p>
              <h2 id="request-title" className="text-2xl font-semibold tracking-[-0.01em] sm:text-3xl">
                {c.title}
              </h2>
            </div>
            <form ref={form} onSubmit={submit} className="flex flex-col gap-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="flex flex-col gap-1.5">
                  <span className={label}>{c.name}</span>
                  <input name="name" required maxLength={120} autoFocus placeholder={c.namePh} className="field" />
                </label>
                <label className="flex flex-col gap-1.5">
                  <span className={label}>{c.email}</span>
                  <input name="email" type="email" required maxLength={254} placeholder={c.emailPh} className="field" dir="ltr" />
                </label>
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="flex flex-col gap-1.5">
                  <span className={label}>{c.topic}</span>
                  <select name="topic" value={topic} onChange={(e) => setTopic(e.target.value as RequestTopic)} className="field">
                    {(Object.keys(c.topics) as RequestTopic[]).map((k) => (
                      <option key={k} value={k}>
                        {c.topics[k]}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="flex flex-col gap-1.5">
                  <span className={label}>{c.brand}</span>
                  <input name="brand_name" maxLength={160} placeholder={c.brandPh} className="field" />
                </label>
              </div>
              <label className="flex flex-col gap-1.5">
                <span className={label}>{c.message}</span>
                <textarea name="message" rows={4} required maxLength={4000} placeholder={c.messagePh} className="field resize-none" />
              </label>
              {/* Honeypot: hidden from people and screen readers; bots fill it. */}
              <input name="website" tabIndex={-1} autoComplete="off" aria-hidden className="absolute -start-[9999px] size-px opacity-0" />
              {error && (
                <p role="alert" className="text-sm text-sale">
                  {error}
                </p>
              )}
              <div className="mt-2 flex flex-wrap items-center justify-between gap-4">
                <p className="text-xs text-[rgb(17_17_17/0.45)]">{c.note}</p>
                <button type="submit" className="pill-root" disabled={state === "sending"}>
                  <PillInner variant="dark" arrow="up-right">
                    {state === "sending" ? c.sending : c.send}
                  </PillInner>
                </button>
              </div>
            </form>
          </>
        )}
      </div>
    </div>
  );
}
