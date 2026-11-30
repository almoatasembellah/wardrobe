"use client";

import { useRef, useState } from "react";

import type { Locale } from "@/lib/i18n";
import { forBrands } from "@/lib/legalCopy";

type Key = "brand" | "store" | "name" | "email";
const REQUIRED: Key[] = ["brand", "store", "name", "email"];
const field =
  "w-full min-h-12 min-w-0 rounded-[var(--radius-s)] border bg-card px-4 text-[16px] text-ink outline-none transition-colors focus:border-ink";

/** Brand listing request → the same inbox as the contact form (Admin → Requests). The send
 *  button is never silently disabled: missing fields are marked and the first one focused. */
export function BrandSignupForm({ locale }: { locale: Locale }) {
  const c = forBrands(locale).form;
  const formRef = useRef<HTMLFormElement>(null);
  const [errors, setErrors] = useState<Partial<Record<Key, string>>>({});
  const [state, setState] = useState<"idle" | "sending" | "sent">("idle");
  const [fail, setFail] = useState<string | null>(null);

  const submit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (state === "sending") return;
    const data = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>;
    const next: Partial<Record<Key, string>> = {};
    for (const k of REQUIRED) if (!(data[k] ?? "").trim()) next[k] = c.required;
    if (!next.email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(data.email.trim())) next.email = c.invalidEmail;
    setErrors(next);
    const first = REQUIRED.find((k) => next[k]);
    if (first) {
      formRef.current?.querySelector<HTMLInputElement>(`[name="${first}"]`)?.focus();
      return;
    }
    setState("sending");
    setFail(null);
    const message = [
      `Store: ${data.store.trim()}`,
      data.phone?.trim() ? `Phone: ${data.phone.trim()}` : "",
      data.message?.trim() ?? "",
    ]
      .filter(Boolean)
      .join("\n");
    try {
      const r = await fetch("/api/v1/contact", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: data.name.trim(),
          email: data.email.trim(),
          brand_name: data.brand.trim(),
          topic: "brand_listing",
          message,
          locale,
          website: data.website || null, // honeypot
        }),
      });
      if (r.status === 429) throw new Error(c.tooMany);
      if (!r.ok) throw new Error(`${c.failed} (${r.status})`);
      setState("sent");
      formRef.current?.reset();
    } catch (err) {
      setFail(err instanceof Error && err.message !== "Failed to fetch" ? err.message : c.failed);
      setState("idle");
    }
  };

  if (state === "sent") {
    return (
      <p role="status" className="rounded-[var(--radius-m)] bg-card p-6 text-lg text-ink ring-1 ring-line">
        ✓ {c.sent}
      </p>
    );
  }

  const input = (name: Key | "phone", label: string, props: React.InputHTMLAttributes<HTMLInputElement> = {}) => {
    const err = name in errors ? errors[name as Key] : undefined;
    return (
      <label className="flex min-w-0 flex-col gap-1.5">
        <span className="text-sm font-medium text-ink">{label}</span>
        <input
          name={name}
          aria-invalid={!!err}
          aria-describedby={err ? `bf-${name}-err` : undefined}
          className={`${field} ${err ? "border-[#b42318]" : "border-line"}`}
          {...props}
        />
        {err && (
          <span id={`bf-${name}-err`} className="text-sm text-[#b42318]">
            {err}
          </span>
        )}
      </label>
    );
  };

  return (
    <form ref={formRef} onSubmit={submit} noValidate className="grid gap-5 rounded-[var(--radius-l)] bg-card p-6 ring-1 ring-line sm:p-8">
      <h2 className="text-2xl font-semibold">{c.title}</h2>
      <div className="grid gap-5 sm:grid-cols-2">
        {input("brand", c.brand, { maxLength: 160, autoComplete: "organization" })}
        {input("store", c.store, { maxLength: 300, dir: "ltr", inputMode: "url", placeholder: "https://" })}
        {input("name", c.name, { maxLength: 120, autoComplete: "name" })}
        {input("email", c.email, { type: "email", maxLength: 254, dir: "ltr", autoComplete: "email" })}
        {input("phone", c.phone, { type: "tel", maxLength: 30, dir: "ltr", autoComplete: "tel" })}
      </div>
      <label className="flex flex-col gap-1.5">
        <span className="text-sm font-medium text-ink">{c.message}</span>
        <textarea name="message" rows={4} maxLength={3000} className={`${field} border-line resize-y py-3`} />
      </label>
      {/* Honeypot: hidden from people, bots fill it. */}
      <input name="website" tabIndex={-1} autoComplete="off" aria-hidden className="absolute -start-[9999px] size-px opacity-0" />
      {fail && (
        <p role="alert" className="text-sm text-[#b42318]">
          {fail}
        </p>
      )}
      <div>
        <button type="submit" className="btn btn-primary min-h-12 px-8 text-[16px]" aria-busy={state === "sending"}>
          {state === "sending" ? c.sending : c.send}
        </button>
      </div>
    </form>
  );
}
