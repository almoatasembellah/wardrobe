import type { Metadata } from "next";
import Link from "next/link";

import { ArrowIcon } from "@/components/Icons";
import { api, imgSrc } from "@/lib/api";
import { localized } from "@/lib/format";
import { t, type Locale } from "@/lib/i18n";
import { shareMeta } from "@/lib/seo";

/* eslint-disable @next/next/no-img-element -- brand logos */

export async function generateMetadata({ params }: PageProps<"/[locale]/brands">): Promise<Metadata> {
  const locale = (await params).locale as Locale;
  const title = t(locale).nav.brands;
  return { title, ...shareMeta({ locale, path: "/brands", title }) };
}

export default async function BrandsPage({ params }: PageProps<"/[locale]/brands">) {
  const locale = (await params).locale as Locale;
  const d = t(locale);
  const brands = await api.brands({ page_size: "100" });

  return (
    <div className="pt-10">
      <header data-enter className="mb-10 border-b border-line pb-6">
        <h1 style={{ "--i": 0 } as React.CSSProperties} className="font-display text-5xl md:text-6xl">
          {d.sections.brands}
        </h1>
        <p style={{ "--i": 1 } as React.CSSProperties} className="mt-3 text-sm text-ink-muted">
          {brands?.total ?? 0} · {d.tagline}
        </p>
      </header>
      <div className="grid grid-cols-1 gap-px overflow-hidden rounded-[var(--radius-l)] border border-line bg-line sm:grid-cols-2 lg:grid-cols-3">
        {brands?.items.map((b) => (
          <Link
            key={b.slug}
            href={`/${locale}/products?brand=${b.slug}`}
            className="group flex min-h-44 flex-col justify-between gap-6 bg-bg p-7 transition-colors duration-300 hover:bg-card"
          >
            <div className="space-y-2">
              {b.logo_url && (
                <span className={`mb-3 flex h-16 w-fit min-w-16 max-w-48 items-center justify-center rounded-2xl border border-line px-3 py-2 ${b.logo_url.includes("-light.") ? "bg-[#1b1916]" : "bg-white"}`}>
                  <img src={imgSrc(b.logo_url)!} alt="" loading="lazy" className="max-h-full w-auto max-w-full object-contain" />
                </span>
              )}
              <p className="font-display text-3xl">{localized(locale, b.name, b.name_ar)}</p>
              <p className="line-clamp-2 text-sm text-ink-muted">{localized(locale, b.description ?? "", b.description_ar)}</p>
            </div>
            <p className="flex items-center justify-between text-xs uppercase tracking-[0.18em] text-ink-muted">
              <span>
                {b.country_of_origin} · {d.brandsCount(b.active_product_count)}
              </span>
              <ArrowIcon className="arrow size-4 -translate-x-1 opacity-0 transition-all duration-300 group-hover:translate-x-0 group-hover:opacity-100 rtl:-scale-x-100" />
            </p>
          </Link>
        ))}
      </div>
    </div>
  );
}
