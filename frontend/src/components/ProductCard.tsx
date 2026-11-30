import Link from "next/link";
import { ViewTransition } from "react";

import { imgSet, imgSrc, type ProductCard as Card } from "@/lib/api";
import { localized } from "@/lib/format";
import { t, type Locale } from "@/lib/i18n";

import { PriceTag } from "./PriceTag";

/* External retailer images: next/image would need a remotePatterns allow-list per brand. */
/* eslint-disable @next/next/no-img-element */

export function ProductImage({
  src,
  alt,
  label,
  eager = false,
}: {
  src: string | null;
  alt: string;
  label: string;
  eager?: boolean;
}) {
  const url = imgSrc(src, 600);
  if (!url) {
    return (
      <div className="flex aspect-[3/4] items-center justify-center bg-surface font-display text-5xl text-ink-muted/30">
        {label.slice(0, 1).toUpperCase()}
      </div>
    );
  }
  return (
    <img
      src={url}
      srcSet={imgSet(src, [320, 480, 640, 960])}
      sizes="(min-width: 1024px) 24vw, (min-width: 640px) 34vw, 70vw"
      alt={alt}
      loading={eager ? "eager" : "lazy"}
      decoding="async"
      className="aspect-[3/4] w-full object-cover"
    />
  );
}

/** `morph` off for a second copy of the same product on one page (one shared-element name each). */
export function ProductCard({ product, locale, eager = false, morph = true }: { product: Card; locale: Locale; eager?: boolean; morph?: boolean }) {
  const image = <ProductImage src={product.image_url} alt={product.name} label={product.brand.name} eager={eager} />;
  const d = t(locale);
  const second = imgSrc(product.hover_image_url, 600);
  const discount = product.price?.status === "current" ? product.price.discount_percent : null;
  return (
    <Link href={`/${locale}/products/${product.slug}`} className="lift group block">
      <div className="zoom-frame relative rounded-m bg-surface ring-1 ring-line/80">
        {/* Morphs into the product page's photo on phones (CSS turns it off on desktop). */}
        {morph ? (
          <ViewTransition name={`product-${product.id}`} share="morph" default="none">
            {image}
          </ViewTransition>
        ) : (
          image
        )}
        {second && (
          <img
            src={second}
            srcSet={imgSet(product.hover_image_url, [320, 480, 640, 960])}
            sizes="(min-width: 1024px) 24vw, (min-width: 640px) 34vw, 70vw"
            alt=""
            aria-hidden
            loading="lazy"
            className="swap-img absolute inset-0 aspect-[3/4] w-full object-cover"
          />
        )}
        <div className="pointer-events-none absolute inset-x-2 top-2 flex justify-between gap-2">
          {discount ? (
            <span className="rounded-full bg-sale px-2.5 py-1 text-[11px] font-medium text-white">−{discount}%</span>
          ) : (
            <span />
          )}
          {product.availability === "unavailable" && (
            <span className="rounded-full bg-card/90 px-2.5 py-1 text-[11px] backdrop-blur">
              {d.availability.unavailable}
            </span>
          )}
        </div>
      </div>
      <div className="mt-3 space-y-1 px-0.5">
        <p className="flex min-w-0 items-center gap-2 text-[11px] uppercase tracking-[0.18em] text-ink-muted">
          <span className="truncate">{localized(locale, product.brand.name, product.brand.name_ar)}</span>
          {product.sponsored && (
            <span className="shrink-0 rounded-full border border-line px-2 py-0.5 normal-case tracking-normal text-ink-soft">
              {d.sponsored}
            </span>
          )}
        </p>
        <h3 className="line-clamp-2 text-[15px] leading-snug text-ink">{product.name}</h3>
        <PriceTag price={product.price} locale={locale} />
        {product.colors.length > 0 && (
          <div className="flex items-center gap-1.5 pt-1" aria-label={d.product.colors}>
            {product.colors.slice(0, 5).map((c) => (
              <span
                key={c.name_en}
                title={localized(locale, c.name_en, c.name_ar)}
                className="size-3 rounded-full ring-1 ring-line ring-offset-1 ring-offset-bg"
                style={{ background: c.hex_code ?? "conic-gradient(#c62828,#f2c230,#2e7d4f,#2f6db5,#c62828)" }}
              />
            ))}
            {product.colors.length > 5 && <span className="text-[11px] text-ink-muted">+{product.colors.length - 5}</span>}
          </div>
        )}
      </div>
    </Link>
  );
}

export function ProductGrid({ products, locale }: { products: Card[]; locale: Locale }) {
  return (
    <div className="grid grid-cols-2 gap-x-4 gap-y-10 sm:gap-x-6 md:grid-cols-3 lg:grid-cols-4">
      {products.map((p, i) => (
        <ProductCard key={p.id} product={p} locale={locale} eager={i < 4} />
      ))}
    </div>
  );
}
