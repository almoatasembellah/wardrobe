import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { Gallery } from "@/components/Gallery";
import { PriceTag } from "@/components/PriceTag";
import { ProductGrid } from "@/components/ProductCard";
import { BuyBox } from "@/components/site/BuyBox";
import { DiscountCode } from "@/components/site/DiscountCode";
import { api, imgSrc, outboundUrl } from "@/lib/api";
import { localized } from "@/lib/format";
import { t, type Locale } from "@/lib/i18n";
import { shareMeta } from "@/lib/seo";

type Props = PageProps<"/[locale]/products/[slug]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale: raw, slug } = await params;
  const locale = raw as Locale;
  const p = await api.product(slug);
  if (!p) return {};
  const title = `${p.name} — ${localized(locale, p.brand.name, p.brand.name_ar)}`;
  const description = p.description ?? undefined;
  return {
    title,
    description,
    ...shareMeta({ locale, path: `/products/${p.slug}`, title, description, image: imgSrc(p.images[0], 1200), imageAlt: p.name }),
  };
}

export default async function ProductPage({ params }: Props) {
  const { locale: raw, slug } = await params;
  const locale = raw as Locale;
  const d = t(locale);
  const p = await api.product(slug);
  if (!p) notFound();

  const availabilityText =
    p.price?.status === "current" ? d.availability[p.availability] : d.lastSeenAvailability[p.availability];
  const dot = { available: "bg-ok", unavailable: "bg-ink-muted", unknown: "bg-warn" }[p.availability];

  return (
    <div className="space-y-24 pt-8">
      <nav className="text-xs text-ink-muted" aria-label="Breadcrumb">
        <Link href={`/${locale}/products`} className="link-draw inline-flex min-h-11 items-center">
          {d.nav.products}
        </Link>
        {p.category && (
          <>
            <span className="mx-2">/</span>
            <Link href={`/${locale}/products?category=${p.category.slug}`} className="link-draw inline-flex min-h-11 items-center">
              {localized(locale, p.category.name_en, p.category.name_ar)}
            </Link>
          </>
        )}
      </nav>

      <div className="!mt-6 grid gap-10 lg:grid-cols-[1.15fr_1fr] lg:gap-16">
        <Gallery images={p.images} alt={p.name} label={p.brand.name} morphName={`product-${p.id}`} />

        <div data-enter className="space-y-8 lg:sticky lg:top-24 lg:self-start">
          <div style={{ "--i": 0 } as React.CSSProperties} className="space-y-3">
            <Link
              href={`/${locale}/products?brand=${p.brand.slug}`}
              className="link-draw inline-flex min-h-11 items-center text-xs uppercase tracking-[0.2em] text-ink-muted"
            >
              {localized(locale, p.brand.name, p.brand.name_ar)}
            </Link>
            <h1 className="font-display text-4xl leading-tight md:text-5xl">{p.name}</h1>
          </div>

          <div style={{ "--i": 1 } as React.CSSProperties} className="space-y-3">
            <PriceTag price={p.price} locale={locale} size="lg" />
            {/* Availability is as fresh as the last check — don't present stale data as live. */}
            <p className="flex items-center gap-2 text-sm text-ink-soft">
              <span className={`size-2 rounded-full ${dot}`} aria-hidden /> {availabilityText}
            </p>
          </div>

          <div style={{ "--i": 2 } as React.CSSProperties}>
            <BuyBox
              locale={locale}
              slug={p.slug}
              name={p.name}
              brand={localized(locale, p.brand.name, p.brand.name_ar)}
              image={p.images[0] ?? p.image_url}
              variants={p.variants}
              orderable={!!p.orderable}
              storeHref={p.store_url ? outboundUrl(p.id, "product") : null}
              storeLabel={d.product.viewAtStore}
              leavingNote={d.product.leavingNote}
            />
            {p.discount && (
              <div className="mt-4">
                <DiscountCode discount={p.discount} locale={locale} />
              </div>
            )}
          </div>

          <dl style={{ "--i": 4 } as React.CSSProperties} className="divide-y divide-line border-y border-line text-sm">
            {p.attributes.map((a) => (
              <div key={a.code + a.value_en} className="flex justify-between gap-4 py-3.5">
                <dt className="text-ink-muted">{localized(locale, a.name_en, a.name_ar)}</dt>
                <dd className="text-end">
                  {localized(locale, a.value_en ?? "", a.value_ar)}
                  {!a.verified && <span className="block text-xs text-warn">{d.product.reportedByStore}</span>}
                </dd>
              </div>
            ))}
            {p.colors.length > 0 && (
              <div className="flex items-center justify-between gap-4 py-3.5">
                <dt className="text-ink-muted">{d.product.colors}</dt>
                <dd className="flex flex-wrap items-center justify-end gap-2">
                  {p.colors.map((c) => (
                    <span key={c.name_en} className="flex items-center gap-1.5">
                      <span
                        className="size-3.5 rounded-full ring-1 ring-line"
                        style={{ background: c.hex_code ?? "conic-gradient(#c62828,#f2c230,#2e7d4f,#2f6db5,#c62828)" }}
                      />
                      {localized(locale, c.name_en, c.name_ar)}
                    </span>
                  ))}
                </dd>
              </div>
            )}
          </dl>

          {p.description && (
            <div style={{ "--i": 5 } as React.CSSProperties} className="space-y-2 text-sm">
              <h2 className="text-xs uppercase tracking-[0.2em] text-ink-muted">{d.product.description}</h2>
              <p className="leading-relaxed text-ink-soft">{p.description}</p>
            </div>
          )}
        </div>
      </div>

      {p.alternatives.length > 0 && (
        <section>
          <h2 className="mb-8 font-display text-3xl md:text-4xl">{d.product.alternatives}</h2>
          <ProductGrid products={p.alternatives} locale={locale} />
        </section>
      )}
      {p.similar.length > 0 && (
        <section>
          <h2 className="mb-8 font-display text-3xl md:text-4xl">{d.product.similar}</h2>
          <ProductGrid products={p.similar} locale={locale} />
        </section>
      )}
    </div>
  );
}
