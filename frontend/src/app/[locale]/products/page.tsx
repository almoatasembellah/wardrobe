import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { Filters } from "@/components/Filters";
import { CloseIcon } from "@/components/Icons";
import { ProductGrid } from "@/components/ProductCard";
import { api, type Category } from "@/lib/api";
import { localized } from "@/lib/format";
import { t, type Locale } from "@/lib/i18n";
import { shareMeta } from "@/lib/seo";

export async function generateMetadata({ params }: PageProps<"/[locale]/products">): Promise<Metadata> {
  const locale = (await params).locale as Locale;
  const title = t(locale).nav.products;
  return { title, ...shareMeta({ locale, path: "/products", title }) };
}

type SP = Record<string, string | string[] | undefined>;
const values = (sp: SP, key: string): string[] => {
  const v = sp[key];
  return Array.isArray(v) ? v : v ? [v] : [];
};

/** Link to the same listing with one filter value removed. */
function without(locale: string, sp: SP, key: string, value?: string): string {
  const next = new URLSearchParams();
  for (const [k, v] of Object.entries(sp)) {
    for (const item of Array.isArray(v) ? v : v ? [v] : []) {
      if (k === "page" || (k === key && (value === undefined || item === value))) continue;
      next.append(k, item);
    }
  }
  const qs = next.toString();
  return `/${locale}/products${qs ? `?${qs}` : ""}`;
}

export default async function ProductsPage({ params, searchParams }: PageProps<"/[locale]/products">) {
  const locale = (await params).locale as Locale;
  const sp = (await searchParams) as SP;
  const d = t(locale);
  const q = typeof sp.q === "string" ? sp.q.trim() : "";

  const [categories, result, brands] = await Promise.all([
    api.categories(),
    q ? api.search({ ...sp, q }) : api.products(sp),
    values(sp, "brand").length ? api.brands({ page_size: "100" }) : Promise.resolve(null),
  ]);
  const flat: Category[] = (categories ?? []).flatMap((c) => [c, ...c.children]);
  const catName = (slug: string) => {
    const c = flat.find((x) => x.slug === slug);
    return c ? localized(locale, c.name_en, c.name_ar) : slug;
  };
  const brandName = (slug: string) => {
    const b = brands?.items.find((x) => x.slug === slug);
    return b ? localized(locale, b.name, b.name_ar) : slug;
  };

  const chips: { label: string; href: string }[] = [
    ...values(sp, "category").map((v) => ({ label: catName(v), href: without(locale, sp, "category", v) })),
    ...values(sp, "brand").map((v) => ({ label: brandName(v), href: without(locale, sp, "brand", v) })),
    ...values(sp, "gender").map((v) => ({
      label: d.gender[v as keyof typeof d.gender] ?? v,
      href: without(locale, sp, "gender", v),
    })),
    ...values(sp, "color").map((v) => ({ label: v, href: without(locale, sp, "color", v) })),
    ...values(sp, "material").map((v) => ({ label: v.replace("_", " "), href: without(locale, sp, "material", v) })),
    ...(sp.price_min || sp.price_max
      ? [
          {
            label: `${sp.price_min ?? "0"} – ${sp.price_max ?? "∞"} EGP`,
            href: without(locale, { ...sp, price_min: undefined }, "price_max"),
          },
        ]
      : []),
    ...(sp.availability
      ? [
          {
            label: d.availability[sp.availability as keyof typeof d.availability] ?? String(sp.availability),
            href: without(locale, sp, "availability"),
          },
        ]
      : []),
    ...(sp.discounted === "true" ? [{ label: d.filters.discounted, href: without(locale, sp, "discounted") }] : []),
  ];

  const title = q
    ? `${d.understood} “${q}”`
    : values(sp, "category").length === 1
      ? catName(values(sp, "category")[0])
      : d.nav.products;

  const page = result?.page ?? 1;
  const pages = result ? Math.ceil(result.total / result.page_size) : 0;
  const pageHref = (n: number) => {
    const next = new URLSearchParams();
    for (const [k, v] of Object.entries(sp)) {
      for (const item of Array.isArray(v) ? v : v ? [v] : []) next.append(k, item);
    }
    next.set("page", String(n));
    return `/${locale}/products?${next.toString()}`;
  };

  return (
    <div className="pt-10">
      <header className="mb-8 flex flex-wrap items-end justify-between gap-4 border-b border-line pb-6">
        <div className="space-y-2">
          <h1 className="font-display text-4xl md:text-5xl">{title}</h1>
          <p className="text-sm text-ink-muted">{d.results(result?.total ?? 0)}</p>
        </div>
      </header>

      <div className="grid gap-10 md:grid-cols-[250px_1fr]">
        <Suspense>
          <Filters locale={locale} categories={categories ?? []} />
        </Suspense>

        <section>
          {chips.length > 0 && (
            <div className="mb-6 flex flex-wrap items-center gap-2" aria-label={d.activeFilters}>
              {chips.map((c) => (
                <Link key={c.href + c.label} href={c.href} scroll={false} className="chip is-on" aria-label={`${d.remove} ${c.label}`}>
                  {c.label} <CloseIcon />
                </Link>
              ))}
              <Link href={q ? `/${locale}/products?q=${encodeURIComponent(q)}` : `/${locale}/products`} className="link-draw ms-1 text-sm text-ink-muted">
                {d.filters.clear}
              </Link>
            </div>
          )}

          {result && result.items.length > 0 ? (
            <ProductGrid products={result.items} locale={locale} />
          ) : (
            <div className="rounded-[var(--radius-l)] border border-dashed border-line py-24 text-center">
              <p className="font-display text-2xl">{d.noResults}</p>
              <Link href={`/${locale}/products`} className="btn btn-ghost mt-6">
                {d.filters.clear}
              </Link>
            </div>
          )}

          {pages > 1 && (
            <nav className="mt-14 flex flex-wrap justify-center gap-2 text-sm" aria-label="Pagination">
              {Array.from({ length: pages }, (_, i) => i + 1).map((n) => (
                <Link
                  key={n}
                  href={pageHref(n)}
                  aria-current={n === page ? "page" : undefined}
                  className={`chip min-w-10 justify-center ${n === page ? "is-on" : ""}`}
                >
                  {n}
                </Link>
              ))}
            </nav>
          )}
        </section>
      </div>
    </div>
  );
}
