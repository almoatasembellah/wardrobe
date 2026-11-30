"use client";

/* eslint-disable @next/next/no-img-element -- retailer images */

import Link from "next/link";
import { useState } from "react";

import { imgSrc } from "@/lib/api";
import { addToCart, fitBody, fitId } from "@/lib/deviceStore";
import { formatMoney } from "@/lib/format";
import type { Locale } from "@/lib/i18n";
import { site } from "@/lib/siteCopy";

interface Piece {
  slug: string;
  name: string;
  brand: { name: string; name_ar: string | null };
  image_url: string | null;
  outfit_price: string;
  recommended_size: string | null;
  orderable: boolean;
  variant_id: string | null;
  sizes: string[];
}

interface Result {
  items: { slot: string; product: Piece }[];
  alternatives?: Record<string, Piece[]>;
  total: string;
  budget: string;
  ai: boolean;
  missing: string[];
  over_budget?: boolean;
  cheapest?: string;
}

const OCCASIONS = ["casual", "work", "evening", "sport", "summer"] as const;
const STYLES = ["minimal", "street", "classic", "sporty", "boho"] as const;

/** Build My Outfit: budget + occasion + style → a full look from different brands. */
export function OutfitBuilder({ locale }: { locale: Locale }) {
  const c = site(locale).outfit;
  const myFit = fitId.use();
  const [budget, setBudget] = useState("3000");
  const [occasion, setOccasion] = useState<(typeof OCCASIONS)[number]>("casual");
  const [style, setStyle] = useState<(typeof STYLES)[number]>("minimal");
  const [gender, setGender] = useState<"men" | "women" | null>(null);
  const [useFit, setUseFit] = useState(true);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<Result | null>(null);
  const [look, setLook] = useState<Record<string, Piece>>({});
  const [badBudget, setBadBudget] = useState(false);
  const [added, setAdded] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const money = (v: string | number) => formatMoney(locale, Number(v).toFixed(2), "EGP");
  const brandName = (p: Piece) => (locale === "ar" && p.brand.name_ar ? p.brand.name_ar : p.brand.name);
  const total = Object.values(look).reduce((s, p) => s + Number(p.outfit_price), 0);

  async function build(e: React.FormEvent) {
    e.preventDefault();
    const n = Number(budget);
    if (!Number.isFinite(n) || n <= 0) {
      setBadBudget(true);
      document.getElementById("outfit-budget")?.focus();
      return;
    }
    setBadBudget(false);
    setLoading(true);
    setError(null);
    setAdded(false);
    try {
      const r = await fetch("/api/v1/outfits", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          budget: n,
          occasion,
          style,
          gender: gender ?? myFit?.gender ?? null,
          body: useFit && myFit ? fitBody(myFit) : null,
          fit: myFit?.fit ?? "regular",
        }),
      });
      if (!r.ok) throw new Error();
      const data: Result = await r.json();
      setResult(data);
      setLook(Object.fromEntries(data.items.map((i) => [i.slot, i.product])));
    } catch {
      setError(site(locale).checkout.failed);
    } finally {
      setLoading(false);
    }
  }

  const addAll = () => {
    for (const p of Object.values(look)) {
      if (!p.orderable) continue;
      addToCart({
        slug: p.slug,
        variantId: p.variant_id,
        quantity: 1,
        name: p.name,
        brand: brandName(p),
        size: p.recommended_size,
        color: null,
        price: p.outfit_price,
        image: p.image_url,
      });
    }
    setAdded(true);
  };

  const chip = (on: boolean) => `chip min-h-11 px-4 ${on ? "is-on" : ""}`;

  return (
    <div className="pb-12 pt-10">
      <h1 className="font-display text-4xl md:text-5xl">✦ {c.title}</h1>
      <p className="mt-3 max-w-2xl text-lg text-ink-soft">{c.intro}</p>

      <form onSubmit={build} noValidate className="mt-8 grid gap-6 rounded-[2rem] border border-line bg-card p-5 sm:p-7 lg:grid-cols-2">
        <label className="flex flex-col gap-2">
          <span className="text-sm font-medium">{c.budget}</span>
          <input
            id="outfit-budget"
            inputMode="numeric"
            value={budget}
            onChange={(e) => setBudget(e.target.value)}
            dir="ltr"
            className={`field !text-lg ${badBudget ? "!border-sale ring-2 ring-sale/15" : ""}`}
          />
        </label>
        <div className="space-y-2">
          <p className="text-sm font-medium">{c.gender}</p>
          <div className="flex flex-wrap gap-2">
            {([null, "women", "men"] as const).map((g) => (
              <button key={String(g)} type="button" onClick={() => setGender(g)} className={chip(gender === g)}>
                {g === null ? c.any : site(locale).fit[g]}
              </button>
            ))}
          </div>
        </div>
        <div className="space-y-2">
          <p className="text-sm font-medium">{c.occasion}</p>
          <div className="flex flex-wrap gap-2">
            {OCCASIONS.map((o) => (
              <button key={o} type="button" onClick={() => setOccasion(o)} className={chip(occasion === o)}>{c.occasions[o]}</button>
            ))}
          </div>
        </div>
        <div className="space-y-2">
          <p className="text-sm font-medium">{c.style}</p>
          <div className="flex flex-wrap gap-2">
            {STYLES.map((s) => (
              <button key={s} type="button" onClick={() => setStyle(s)} className={chip(style === s)}>{c.styles[s]}</button>
            ))}
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-4 lg:col-span-2">
          {myFit ? (
            <label className="flex items-center gap-3 text-[15px]">
              <input type="checkbox" checked={useFit} onChange={(e) => setUseFit(e.target.checked)} className="size-5 accent-[var(--accent)]" />
              📏 {c.useFit}
            </label>
          ) : (
            <Link href={`/${locale}/fit-id?back=/${locale}/outfit`} className="text-sm text-ink-muted underline">📏 {c.noFit}</Link>
          )}
          <button type="submit" disabled={loading} className="photo-cta inline-flex min-h-14 items-center gap-2 rounded-full px-8 text-base font-semibold">
            {loading ? c.building : `✦ ${c.build}`}
          </button>
        </div>
      </form>

      {error && <p role="alert" className="mt-6 rounded-xl bg-red-50 px-4 py-3 text-sale">{error}</p>}

      {result && result.items.length === 0 && (
        <p className="mt-8 rounded-2xl bg-surface p-6 text-center">
          {result.over_budget && result.cheapest ? c.overBudget(Number(result.cheapest).toLocaleString(locale === "ar" ? "ar-EG" : "en")) : c.missing}
        </p>
      )}

      {result && result.items.length > 0 && (
        <section className="mt-10">
          <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-sm text-ink-muted">{c.total}</p>
              <p className="text-3xl font-semibold tabular-nums">
                {money(total)} <span className="text-base font-normal text-ink-muted">{c.of} {money(result.budget)}</span>
              </p>
              {result.ai && <p className="mt-1 text-sm text-ink-muted">✦ {c.ai}</p>}
              {result.missing.length > 0 && (
                <p className="mt-1 text-sm text-warn">{c.missingSlots(result.missing.map((m) => c.slot[m] ?? m).join(locale === "ar" ? " و" : " or "))}</p>
              )}
            </div>
            {Object.values(look).some((p) => p.orderable) && (
              <div className="flex flex-wrap items-center gap-3">
                {added && <Link href={`/${locale}/cart`} className="text-sm underline">{site(locale).cart.title} →</Link>}
                <button type="button" onClick={addAll} className="btn btn-primary !min-h-12 px-6">
                  {added ? `✓ ${c.added}` : c.addAll}
                </button>
              </div>
            )}
          </div>

          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {result.items.map(({ slot }) => {
              const p = look[slot];
              const alts = (result.alternatives?.[slot] ?? []).filter((a) => a.slug !== p.slug);
              return (
                <article key={slot} className="flex flex-col overflow-hidden rounded-[1.5rem] border border-line bg-card">
                  <Link href={`/${locale}/products/${p.slug}`} className="lift zoom-frame relative block aspect-[3/4] bg-surface">
                    {p.image_url && <img src={imgSrc(p.image_url, 600)!} alt="" className="absolute inset-0 size-full object-cover" />}
                    <span className="absolute start-3 top-3 rounded-full bg-white/85 px-3 py-1 text-xs font-semibold backdrop-blur">{c.slot[slot] ?? slot}</span>
                  </Link>
                  <div className="flex flex-1 flex-col gap-1 p-4">
                    <p className="text-[11px] uppercase tracking-[0.18em] text-ink-muted">{brandName(p)}</p>
                    <p className="line-clamp-2 font-medium leading-snug">{p.name}</p>
                    <p className="text-sm">{money(p.outfit_price)}{p.recommended_size ? ` · ${c.size(p.recommended_size)}` : ""}</p>
                    {!p.orderable && <p className="text-xs text-ink-muted">{c.viewOnly}</p>}
                    {alts.length > 0 && (
                      <div className="mt-auto pt-3">
                        <p className="mb-2 text-xs text-ink-muted">{c.swap}</p>
                        <div className="flex gap-2 overflow-x-auto pb-1">
                          {alts.map((a) => (
                            <button
                              key={a.slug}
                              type="button"
                              onClick={() => {
                                setLook((l) => ({ ...l, [slot]: a }));
                                setAdded(false);
                              }}
                              className="size-14 shrink-0 overflow-hidden rounded-xl bg-surface ring-1 ring-line transition hover:ring-ink"
                              title={`${a.name} · ${money(a.outfit_price)}`}
                              aria-label={`${c.swap}: ${a.name}`}
                            >
                              {a.image_url && <img src={imgSrc(a.image_url, 200)!} alt="" className="size-full object-cover" />}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
