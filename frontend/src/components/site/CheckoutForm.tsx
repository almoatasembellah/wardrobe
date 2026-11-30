"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useRef, useState } from "react";

/* eslint-disable @next/next/no-img-element -- retailer images */

import { imgSrc, type CheckoutInfo } from "@/lib/api";
import { formatMoney, localized } from "@/lib/format";
import type { Locale } from "@/lib/i18n";
import { site } from "@/lib/siteCopy";


type Field = "variant" | "name" | "phone" | "email" | "city" | "address";

const PHONE = /^\+?[0-9 ]{8,20}$/;
const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export function CheckoutForm({ locale, info }: { locale: Locale; info: CheckoutInfo }) {
  const c = site(locale).checkout;
  const router = useRouter();
  const variants = info.product.variants;
  const [variantId, setVariantId] = useState<string>(variants.length === 1 ? variants[0].id : "");
  const [qty, setQty] = useState(1);
  const [method, setMethod] = useState<"card" | "cod">(info.methods.includes("cod") ? "cod" : "card");
  const [form, setForm] = useState({ name: "", phone: "", email: "", city: "", address: "", notes: "" });
  const [bad, setBad] = useState<Set<Field>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const refs = useRef<Partial<Record<Field, HTMLElement | null>>>({});

  const variant = variants.find((v) => v.id === variantId) ?? null;
  const unit = Number(variant?.price ?? variants[0]?.price ?? 0);
  const shipping = Number(info.shipping_fee || 0);
  const totals = useMemo(() => ({ sub: unit * qty, total: unit * qty + shipping }), [unit, qty, shipping]);
  const money = (n: number) => formatMoney(locale, n.toFixed(2), info.currency);
  const brand = localized(locale, info.product.brand.name, info.product.brand.name_ar);

  if (!info.orderable || info.methods.length === 0) {
    return (
      <div className="mx-auto max-w-xl py-20 text-center">
        <p className="text-lg">{c.unavailable}</p>
        <Link href={`/${locale}/products/${info.product.slug}`} className="link-draw mt-6 inline-block">
          {c.backToProduct}
        </Link>
      </div>
    );
  }

  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    setForm((f) => ({ ...f, [k]: e.target.value }));
    setBad((b) => {
      const n = new Set(b);
      n.delete(k as Field);
      return n;
    });
  };

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    // Never a silently disabled button: mark what's missing and focus the first one.
    const missing = new Set<Field>();
    if (!variant) missing.add("variant");
    if (form.name.trim().length < 2) missing.add("name");
    if (!PHONE.test(form.phone.trim())) missing.add("phone");
    if (form.email.trim() && !EMAIL.test(form.email.trim())) missing.add("email");
    if (form.city.trim().length < 2) missing.add("city");
    if (form.address.trim().length < 5) missing.add("address");
    setBad(missing);
    if (missing.size) {
      setError(c.missing);
      const first = (["variant", "name", "phone", "email", "city", "address"] as Field[]).find((f) => missing.has(f));
      if (first) refs.current[first]?.focus();
      return;
    }
    setSending(true);
    setError(null);
    try {
      const r = await fetch("/api/v1/orders", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          product_slug: info.product.slug,
          variant_id: variant!.id,
          quantity: qty,
          payment_method: method,
          locale,
          customer: { ...form, email: form.email.trim() || null, notes: form.notes.trim() || null },
        }),
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : c.failed);
      if (data.redirect_url) {
        window.location.href = data.redirect_url; // Paymob's hosted payment page
        return;
      }
      router.push(`/${locale}/checkout/result?order=${encodeURIComponent(data.order)}&token=${encodeURIComponent(data.token)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : c.failed);
      setSending(false);
    }
  }

  const field = (k: Field) =>
    `field !text-base ${bad.has(k) ? "!border-sale ring-2 ring-sale/15" : ""}`;
  const label = "text-xs font-medium uppercase tracking-[0.025em] text-ink-muted";

  return (
    <div className="pb-10 pt-8 lg:pt-12">
      <h1 className="font-display text-4xl md:text-5xl">{c.title}</h1>
      <form onSubmit={submit} noValidate className="mt-8 grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,24rem)] lg:gap-12">
        <div className="min-w-0 space-y-8">
          <section className="space-y-4">
            <h2 className="text-lg font-semibold">{c.details}</h2>
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="flex flex-col gap-1.5">
                <span className={label}>{c.name}</span>
                <input ref={(el) => { refs.current.name = el; }} value={form.name} onChange={set("name")} autoComplete="name" className={field("name")} />
              </label>
              <label className="flex flex-col gap-1.5">
                <span className={label}>{c.phone}</span>
                <input ref={(el) => { refs.current.phone = el; }} value={form.phone} onChange={set("phone")} inputMode="tel" autoComplete="tel" dir="ltr" className={field("phone")} />
              </label>
              <label className="flex flex-col gap-1.5">
                <span className={label}>{c.email}</span>
                <input ref={(el) => { refs.current.email = el; }} value={form.email} onChange={set("email")} type="email" autoComplete="email" dir="ltr" className={field("email")} />
              </label>
              <label className="flex flex-col gap-1.5">
                <span className={label}>{c.city}</span>
                <input ref={(el) => { refs.current.city = el; }} value={form.city} onChange={set("city")} autoComplete="address-level2" className={field("city")} />
              </label>
            </div>
            <label className="flex flex-col gap-1.5">
              <span className={label}>{c.address}</span>
              <input ref={(el) => { refs.current.address = el; }} value={form.address} onChange={set("address")} autoComplete="street-address" className={field("address")} />
            </label>
            <label className="flex flex-col gap-1.5">
              <span className={label}>{c.notes}</span>
              <textarea value={form.notes} onChange={set("notes")} rows={2} className="field resize-none !text-base" />
            </label>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold">{c.payment}</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              {info.methods.map((m) => (
                <label
                  key={m}
                  className={`flex cursor-pointer items-start gap-3 rounded-2xl border p-4 transition ${
                    method === m ? "border-ink bg-card shadow-sm" : "border-line hover:border-ink/40"
                  }`}
                >
                  <input type="radio" name="method" checked={method === m} onChange={() => setMethod(m)} className="mt-1 accent-[var(--accent)]" />
                  <span>
                    <span className="block font-medium">{m === "card" ? c.card : c.cod}</span>
                    <span className="mt-0.5 block text-sm text-ink-muted">{m === "card" ? c.cardHint : c.codHint}</span>
                  </span>
                </label>
              ))}
            </div>
          </section>
        </div>

        <aside className="h-fit space-y-5 rounded-[1.5rem] border border-line bg-card p-5 lg:sticky lg:top-24">
          <div className="flex gap-4">
            <div className="aspect-[3/4] w-20 shrink-0 overflow-hidden rounded-xl bg-surface">
              {info.product.image && <img src={imgSrc(info.product.image, 300)!} alt="" className="size-full object-cover" />}
            </div>
            <div className="min-w-0">
              <p className="text-xs uppercase tracking-[0.18em] text-ink-muted">{brand}</p>
              <p className="mt-1 font-medium leading-snug">{info.product.name}</p>
              {variant?.price && <p className="mt-1 text-sm">{money(Number(variant.price))}</p>}
            </div>
          </div>

          {variants.length > 1 && (
            <div ref={(el) => { refs.current.variant = el; }} tabIndex={-1} className="space-y-2 outline-none">
              <p className={label}>{c.size}</p>
              <div className={`flex flex-wrap gap-2 rounded-xl ${bad.has("variant") ? "p-1 ring-2 ring-sale/30" : ""}`}>
                {variants.map((v) => (
                  <button
                    key={v.id}
                    type="button"
                    disabled={!v.available}
                    aria-pressed={variantId === v.id}
                    onClick={() => {
                      setVariantId(v.id);
                      setBad((b) => { const n = new Set(b); n.delete("variant"); return n; });
                    }}
                    className="chip min-h-11 disabled:cursor-not-allowed disabled:opacity-40 disabled:line-through"
                  >
                    {[v.size, v.color].filter(Boolean).join(" · ") || "—"}
                    {!v.available && <span className="sr-only"> ({c.soldOut})</span>}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="flex items-center justify-between">
            <span className={label}>{c.quantity}</span>
            <div className="flex items-center gap-2">
              <button type="button" onClick={() => setQty((q) => Math.max(1, q - 1))} className="chip size-11 justify-center !px-0" aria-label="−">−</button>
              <span className="w-8 text-center tabular-nums" aria-live="polite">{qty}</span>
              <button type="button" onClick={() => setQty((q) => Math.min(20, q + 1))} className="chip size-11 justify-center !px-0" aria-label="+">+</button>
            </div>
          </div>

          <dl className="space-y-2 border-t border-line pt-4 text-sm">
            <div className="flex justify-between"><dt className="text-ink-muted">{c.subtotal}</dt><dd>{money(totals.sub)}</dd></div>
            <div className="flex justify-between"><dt className="text-ink-muted">{c.shipping}</dt><dd>{money(shipping)}</dd></div>
            <div className="flex justify-between border-t border-line pt-2 text-base font-semibold"><dt>{c.total}</dt><dd>{money(totals.total)}</dd></div>
          </dl>

          {error && <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-sale">{error}</p>}
          <button type="submit" className="btn btn-primary w-full !min-h-14 text-base" aria-busy={sending} disabled={sending}>
            {sending ? c.placing : method === "card" ? c.payNow : c.place}
          </button>
        </aside>
      </form>
    </div>
  );
}
