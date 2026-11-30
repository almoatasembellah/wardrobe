"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { ArrowIcon } from "@/components/Icons";
import { addToCart, fitBody, fitId } from "@/lib/deviceStore";
import type { Locale } from "@/lib/i18n";
import { site } from "@/lib/siteCopy";

export interface BuyVariant {
  id: string | null;
  size: string | null;
  raw_color: string | null;
  availability: string;
  price: { amount: string | null } | null;
}

interface Advice {
  has_chart: boolean;
  size: string | null;
  in_stock: boolean;
  best_overall: string | null;
  notes: { measure: string; fit: string }[];
  needs: string[];
}

/**
 * Sizes (sold-out ones crossed out), Fit ID size advice, Add to cart / Buy now when the
 * product can be bought on Wardrobe, and the store link.
 */
export function BuyBox({
  locale,
  slug,
  name,
  brand,
  image,
  variants,
  orderable,
  storeHref,
  storeLabel,
  leavingNote,
}: {
  locale: Locale;
  slug: string;
  name: string;
  brand: string;
  image: string | null;
  variants: BuyVariant[];
  orderable: boolean;
  storeHref: string | null;
  storeLabel: string;
  leavingNote: string;
}) {
  const c = site(locale);
  const router = useRouter();
  const myFit = fitId.use();
  const [advice, setAdvice] = useState<Advice | null>(null);
  const [picked, setPicked] = useState<string | null>(null);
  const [added, setAdded] = useState(false);
  const [needSize, setNeedSize] = useState(false);

  // One entry per size (or per colour when there are no sizes).
  const options = useMemo(() => {
    const map = new Map<string, { label: string; variants: BuyVariant[] }>();
    for (const v of variants) {
      const label = v.size ?? v.raw_color ?? "";
      if (!label) continue;
      const entry = map.get(label) ?? { label, variants: [] };
      entry.variants.push(v);
      map.set(label, entry);
    }
    return [...map.values()].map((o) => ({
      ...o,
      soldOut: o.variants.every((v) => v.availability === "unavailable"),
      variant: o.variants.find((v) => v.availability !== "unavailable") ?? o.variants[0],
    }));
  }, [variants]);

  useEffect(() => {
    if (!myFit || !options.some((o) => o.variants.some((v) => v.size))) return;
    let live = true;
    fetch("/api/v1/fit/recommend", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ slugs: [slug], body: fitBody(myFit), fit: myFit.fit }),
    })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => live && data && setAdvice(data[slug] ?? null))
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, [myFit, slug, options]);

  const suggested = advice?.has_chart ? advice.size : null;
  const chosenLabel = picked ?? (suggested && options.some((o) => o.label === suggested && !o.soldOut) ? suggested : null);
  const chosen = options.find((o) => o.label === chosenLabel) ?? (options.length === 1 && !options[0].soldOut ? options[0] : null);
  const variantForCart = chosen?.variant ?? (options.length === 0 ? variants.find((v) => v.availability !== "unavailable") : null);

  const add = (go: boolean) => {
    if (!variantForCart || (options.length > 1 && !chosen)) {
      setNeedSize(true);
      return;
    }
    addToCart({
      slug,
      variantId: variantForCart.id,
      quantity: 1,
      name,
      brand,
      size: variantForCart.size,
      color: variantForCart.raw_color,
      price: variantForCart.price?.amount ?? null,
      image,
    });
    setAdded(true);
    if (go) router.push(`/${locale}/cart`);
  };

  return (
    <div className="space-y-6">
      {options.length > 0 && (
        <div className="space-y-2.5">
          <p className="text-xs uppercase tracking-[0.2em] text-ink-muted">{c.cart.chooseSize}</p>
          <div className={`flex flex-wrap gap-2 rounded-xl ${needSize ? "p-1 ring-2 ring-sale/30" : ""}`}>
            {options.map((o) => (
              <button
                key={o.label}
                type="button"
                disabled={o.soldOut}
                aria-pressed={chosen?.label === o.label}
                onClick={() => {
                  setPicked(o.label);
                  setNeedSize(false);
                }}
                title={o.soldOut ? c.checkout.soldOut : undefined}
                className={`chip relative min-h-11 min-w-12 justify-center disabled:cursor-not-allowed ${
                  o.soldOut ? "text-ink-muted line-through decoration-sale/70 opacity-55" : ""
                } ${suggested === o.label && !o.soldOut ? "ring-2 ring-[var(--accent)] ring-offset-2" : ""}`}
              >
                {o.label}
                {o.soldOut && <span className="sr-only"> ({c.checkout.soldOut})</span>}
              </button>
            ))}
          </div>
          {options.some((o) => o.soldOut) && <p className="text-xs text-ink-muted">{c.sizesSoldOutNote}</p>}

          {/* Fit ID */}
          <div className="rounded-2xl bg-surface/70 px-4 py-3 text-sm">
            {!myFit ? (
              <Link href={`/${locale}/fit-id?back=/${locale}/products/${slug}`} className="flex min-h-11 items-center justify-between gap-3 font-medium">
                <span>📏 {c.fit.getAdvice}</span>
                <ArrowIcon className="size-4 rtl:-scale-x-100" />
              </Link>
            ) : advice && !advice.has_chart ? (
              <p className="text-ink-muted">{c.fit.noChart}</p>
            ) : advice?.size ? (
              <div className="space-y-1">
                <p className="font-semibold text-[var(--accent)]">
                  {advice.in_stock ? c.fit.yourSize(advice.size) : c.fit.soldOutTry(advice.best_overall ?? "", advice.size)}
                </p>
                {advice.notes.length > 0 && (
                  <p className="text-ink-muted">
                    {advice.notes.map((n) => `${c.fit.measure[n.measure] ?? n.measure}: ${c.fit.fitWord[n.fit] ?? n.fit}`).join(" · ")}
                  </p>
                )}
              </div>
            ) : advice && advice.needs.length > 0 ? (
              <Link href={`/${locale}/fit-id?back=/${locale}/products/${slug}`} className="font-medium underline">
                {c.fit.addMore}
              </Link>
            ) : (
              <p className="text-ink-muted">…</p>
            )}
          </div>
        </div>
      )}

      <div className="space-y-2">
        {orderable && (
          <div className="grid gap-2 sm:grid-cols-2">
            <button type="button" onClick={() => add(false)} className="btn btn-ghost !min-h-14 text-base">
              {added ? `✓ ${c.cart.added}` : c.cart.add}
            </button>
            <button
              type="button"
              onClick={() => add(true)}
              className="btn !min-h-14 bg-[var(--accent)] text-base text-white hover:shadow-[0_12px_30px_-14px_rgb(177_95_44/0.7)]"
            >
              {c.cart.buyNow} <ArrowIcon />
            </button>
          </div>
        )}
        {needSize && <p className="text-sm text-sale">{c.cart.chooseSize}</p>}
        {storeHref && (
          <a
            href={storeHref}
            target="_blank"
            rel="nofollow noopener"
            className={`btn w-full !min-h-14 text-base ${orderable ? "btn-ghost" : "btn-primary"}`}
          >
            {storeLabel} <ArrowIcon />
          </a>
        )}
        <p className="text-center text-xs text-ink-muted">{orderable ? c.checkout.buyNote : leavingNote}</p>
      </div>
    </div>
  );
}
