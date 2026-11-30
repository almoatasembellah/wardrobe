"use client";

/* eslint-disable @next/next/no-img-element -- retailer images */

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { imgSrc } from "@/lib/api";
import { cart, cartCount, type CartLine } from "@/lib/deviceStore";
import { formatMoney } from "@/lib/format";
import type { Locale } from "@/lib/i18n";
import { site } from "@/lib/siteCopy";

type Field = "name" | "phone" | "email" | "city" | "address";
const PHONE = /^\+?[0-9 ]{8,20}$/;
const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

interface Config {
  methods: ("card" | "cod")[];
  shipping_fee: string;
}

/** One Order: items from several brands, one payment; each brand ships its part. */
export function CartPage({ locale }: { locale: Locale }) {
  const c = site(locale);
  const router = useRouter();
  const lines = cart.use();
  const [config, setConfig] = useState<Config | null>(null);
  const [form, setForm] = useState({ name: "", phone: "", email: "", city: "", address: "", notes: "" });
  const [method, setMethod] = useState<"card" | "cod">("cod");
  const [bad, setBad] = useState<Set<Field>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const refs = useRef<Partial<Record<Field, HTMLInputElement | null>>>({});

  // Payment methods and the shipping fee come from the first product's checkout info.
  const firstSlug = lines[0]?.slug;
  useEffect(() => {
    if (!firstSlug) return;
    let live = true;
    fetch(`/api/v1/checkout/${encodeURIComponent(firstSlug)}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (!live || !d) return;
        setConfig({ methods: d.methods, shipping_fee: d.shipping_fee });
        if (!d.methods.includes("cod") && d.methods.includes("card")) setMethod("card");
      })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, [firstSlug]);

  const money = (n: number) => formatMoney(locale, n.toFixed(2), "EGP");
  const groups = lines.reduce<Record<string, CartLine[]>>((acc, l) => {
    (acc[l.brand] ??= []).push(l);
    return acc;
  }, {});
  const brandCount = Object.keys(groups).length;
  const shippingEach = Number(config?.shipping_fee ?? 0);
  const subtotal = lines.reduce((s, l) => s + Number(l.price ?? 0) * l.quantity, 0);
  const total = subtotal + shippingEach * brandCount;

  const setQty = (i: number, q: number) =>
    cart.update((ls) => (q <= 0 ? ls.filter((_, k) => k !== i) : ls.map((l, k) => (k === i ? { ...l, quantity: Math.min(20, q) } : l))));
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => {
    setForm((f) => ({ ...f, [k]: e.target.value }));
    setBad((b) => {
      const n = new Set(b);
      n.delete(k as Field);
      return n;
    });
  };

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const m = new Set<Field>();
    if (form.name.trim().length < 2) m.add("name");
    if (!PHONE.test(form.phone.trim())) m.add("phone");
    if (form.email.trim() && !EMAIL.test(form.email.trim())) m.add("email");
    if (form.city.trim().length < 2) m.add("city");
    if (form.address.trim().length < 5) m.add("address");
    setBad(m);
    if (m.size) {
      setError(c.checkout.missing);
      const first = (["name", "phone", "email", "city", "address"] as Field[]).find((f) => m.has(f));
      if (first) refs.current[first]?.focus();
      return;
    }
    setSending(true);
    setError(null);
    try {
      const r = await fetch("/api/v1/orders/cart", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          items: lines.map((l) => ({ product_slug: l.slug, variant_id: l.variantId, quantity: l.quantity })),
          payment_method: method,
          locale,
          customer: { ...form, email: form.email.trim() || null, notes: form.notes.trim() || null },
        }),
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : c.checkout.failed);
      cart.set([]);
      if (data.redirect_url) {
        window.location.assign(data.redirect_url); // Paymob's hosted payment page
        return;
      }
      router.push(`/${locale}/checkout/result?order=${encodeURIComponent(data.order)}&token=${encodeURIComponent(data.token)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : c.checkout.failed);
      setSending(false);
    }
  }

  if (lines.length === 0) {
    return (
      <div className="mx-auto max-w-xl py-24 text-center">
        <h1 className="font-display text-4xl">{c.cart.title}</h1>
        <p className="mt-4 text-ink-muted">{c.cart.empty}</p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <Link href={`/${locale}/search/image`} className="photo-cta inline-flex min-h-12 items-center gap-2 rounded-full px-6 font-semibold">📷 {c.hero.photoBig}</Link>
          <Link href={`/${locale}/products`} className="btn btn-ghost !min-h-12">{c.hero.browse}</Link>
        </div>
      </div>
    );
  }

  const field = (k: Field) => `field !text-base ${bad.has(k) ? "!border-sale ring-2 ring-sale/15" : ""}`;
  const label = "text-xs font-medium uppercase tracking-[0.025em] text-ink-muted";

  return (
    <div className="pb-10 pt-8 lg:pt-12">
      <h1 className="font-display text-4xl md:text-5xl">
        {c.cart.title} <span className="text-2xl text-ink-muted">· {cartCount(lines)} · {c.cart.brands(brandCount)}</span>
      </h1>
      <p className="mt-2 text-sm text-ink-muted">🚚 {c.cart.shippingEach}</p>

      <form onSubmit={submit} noValidate className="mt-8 grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,24rem)] lg:gap-12">
        <div className="min-w-0 space-y-6">
          {Object.entries(groups).map(([brand, items]) => (
            <section key={brand} className="rounded-[1.5rem] border border-line bg-card p-4 sm:p-5">
              <div className="mb-3 flex items-center justify-between gap-3">
                <h2 className="font-semibold">{c.cart.shipsFrom(brand)}</h2>
                <span className="text-sm text-ink-muted">{c.checkout.shipping}: {money(shippingEach)}</span>
              </div>
              <ul className="divide-y divide-line">
                {items.map((l) => {
                  const i = lines.indexOf(l);
                  return (
                    <li key={`${l.slug}-${l.variantId}`} className="flex flex-wrap items-center gap-4 py-3">
                      <div className="aspect-[3/4] w-16 shrink-0 overflow-hidden rounded-xl bg-surface">
                        {l.image && <img src={imgSrc(l.image, 200)!} alt="" className="size-full object-cover" />}
                      </div>
                      <div className="min-w-0 flex-1">
                        <Link href={`/${locale}/products/${l.slug}`} className="font-medium hover:underline">{l.name}</Link>
                        <p className="text-sm text-ink-muted">{[l.size, l.color].filter(Boolean).join(" · ")}</p>
                        <p className="text-sm">{l.price ? money(Number(l.price)) : "—"}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        <button type="button" onClick={() => setQty(i, l.quantity - 1)} className="chip size-10 justify-center !px-0" aria-label="−">−</button>
                        <span className="w-6 text-center tabular-nums">{l.quantity}</span>
                        <button type="button" onClick={() => setQty(i, l.quantity + 1)} className="chip size-10 justify-center !px-0" aria-label="+">+</button>
                      </div>
                      <button type="button" onClick={() => setQty(i, 0)} className="text-sm text-ink-muted underline">{c.cart.remove}</button>
                    </li>
                  );
                })}
              </ul>
            </section>
          ))}

          <section className="space-y-4">
            <h2 className="text-lg font-semibold">{c.checkout.details}</h2>
            <div className="grid gap-4 sm:grid-cols-2">
              {(["name", "phone", "email", "city"] as const).map((k) => (
                <label key={k} className="flex flex-col gap-1.5">
                  <span className={label}>{c.checkout[k]}</span>
                  <input
                    ref={(el) => {
                      refs.current[k] = el;
                    }}
                    value={form[k]}
                    onChange={set(k)}
                    inputMode={k === "phone" ? "tel" : undefined}
                    type={k === "email" ? "email" : "text"}
                    dir={k === "phone" || k === "email" ? "ltr" : undefined}
                    className={field(k)}
                  />
                </label>
              ))}
            </div>
            <label className="flex flex-col gap-1.5">
              <span className={label}>{c.checkout.address}</span>
              <input ref={(el) => { refs.current.address = el; }} value={form.address} onChange={set("address")} className={field("address")} />
            </label>
            <label className="flex flex-col gap-1.5">
              <span className={label}>{c.checkout.notes}</span>
              <input value={form.notes} onChange={set("notes")} className="field !text-base" />
            </label>
          </section>
        </div>

        <aside className="h-fit space-y-4 rounded-[1.5rem] border border-line bg-card p-5 lg:sticky lg:top-24">
          <h2 className="text-lg font-semibold">{c.checkout.payment}</h2>
          {config && config.methods.length === 0 && <p className="text-sm text-sale">{c.checkout.unavailable}</p>}
          <div className="grid gap-2">
            {(config?.methods ?? []).map((m) => (
              <label key={m} className={`flex cursor-pointer items-start gap-3 rounded-2xl border p-3 ${method === m ? "border-ink" : "border-line"}`}>
                <input type="radio" checked={method === m} onChange={() => setMethod(m)} className="mt-1 accent-[var(--accent)]" />
                <span>
                  <span className="block font-medium">{m === "card" ? c.checkout.card : c.checkout.cod}</span>
                  <span className="block text-sm text-ink-muted">{m === "card" ? c.checkout.cardHint : c.checkout.codHint}</span>
                </span>
              </label>
            ))}
          </div>
          <dl className="space-y-2 border-t border-line pt-4 text-sm">
            <div className="flex justify-between"><dt className="text-ink-muted">{c.checkout.subtotal}</dt><dd>{money(subtotal)}</dd></div>
            <div className="flex justify-between">
              <dt className="text-ink-muted">{c.checkout.shipping} ({c.cart.brands(brandCount)})</dt>
              <dd>{money(shippingEach * brandCount)}</dd>
            </div>
            <div className="flex justify-between border-t border-line pt-2 text-base font-semibold"><dt>{c.checkout.total}</dt><dd>{money(total)}</dd></div>
          </dl>
          {error && <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-sale">{error}</p>}
          <button type="submit" disabled={sending || !config || config.methods.length === 0} className="btn btn-primary w-full !min-h-14 text-base">
            {sending ? c.checkout.placing : method === "card" ? c.checkout.payNow : c.checkout.place}
          </button>
        </aside>
      </form>
    </div>
  );
}
