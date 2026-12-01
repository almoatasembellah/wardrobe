import Link from "next/link";
import { preload } from "react-dom";
import { Fragment, Suspense, type CSSProperties, type ReactNode } from "react";

import { CameraIcon } from "@/components/Icons";
import { ProductCard as Card } from "@/components/ProductCard";
import { SearchBox } from "@/components/SearchBox";
import { Eyebrow, PillLink, Reveal, SplitLines, SplitWords } from "@/components/site/Kit";
import { MobileDock } from "@/components/site/MobileDock";
import { SnapRow } from "@/components/site/SnapRow";
import { ArrowRight, ArrowUpRight, Globe, LogoMark } from "@/components/site/Marks";
import { api, imgSet, imgSrc, type Category, type ProductCard } from "@/lib/api";
import { PHOTOS, photoSet, photoSrc } from "@/lib/editorialPhotos";
import { localized } from "@/lib/format";
import { t, type Locale } from "@/lib/i18n";
import { site } from "@/lib/siteCopy";

/** Search suggestions from real products: the shortest distinct names among the newest items. */
function suggestionsFrom(products: ProductCard[], max = 4): string[] {
  const names = [...new Set(products.map((p) => p.name.trim()).filter((n) => n.length > 2 && n.length <= 32))];
  return names.sort((a, b) => a.length - b.length).slice(0, max);
}

/* eslint-disable @next/next/no-img-element -- hero picture */

// The hero picture (original 1672 px) and its smaller copies for phones and tablets.
const HERO_SRCSET = [480, 640, 900, 1200, 1672].map((w) => `/hero/wardrobe-hero-${w}.webp ${w}w`).join(", ");

const countCategories = (list: Category[]): number =>
  list.reduce((n, c) => n + 1 + countCategories(c.children ?? []), 0);

export default async function Home({ params }: PageProps<"/[locale]">) {
  const locale = (await params).locale as Locale;
  preload("/hero/wardrobe-hero-1672.webp", {
    as: "image",
    fetchPriority: "high",
    imageSrcSet: HERO_SRCSET,
    imageSizes: "100vw",
  });
  const c = site(locale);
  const num = locale === "ar" ? "ar-EG" : "en";
  // Two calls: /home carries the sections, counts and featured brands. The older per-part calls
  // only run if /home itself failed (so the page still shows what it can).
  const [layout, categories] = await Promise.all([api.home(), api.categories()]);
  // An older API (deployed before this frontend) has no stats/brand details: use the old calls.
  const full = layout?.stats && layout.featured_brand_details ? layout : null;
  const [newest, brands, all, sale] = full
    ? [null, null, null, null]
    : await Promise.all([
        api.products({ sort: "newest", page_size: "12" }),
        api.brands({ sort: "products", page_size: "12" }),
        api.products({ page_size: "1" }),
        api.products({ page_size: "1", discounted: "true" }),
      ]);
  const roots = categories ?? [];
  // New arrivals: products pinned in Admin → Product order first, then the newest.
  const recent = layout?.new_arrivals.length ? { items: layout.new_arrivals } : newest;
  const saleItems = layout?.on_sale ?? [];
  const saleTotal = layout?.on_sale_total ?? 0;
  const bestDeal = Math.max(0, ...saleItems.map((p) => (p.price?.status === "current" ? p.price.discount_percent ?? 0 : 0)));
  // The same product can show in several rows; only its first copy morphs into the product page.
  const shownBefore = (key: string, id: string) => {
    const rows: Record<string, string[]> = {
      new_arrivals: (recent?.items ?? []).slice(0, 8).map((p) => p.id),
      featured_products: picks.slice(0, 8).map((p) => p.id),
      on_sale: saleItems.map((p) => p.id),
    };
    return order.slice(0, order.indexOf(key)).some((k) => rows[k]?.includes(id));
  };
  const brandList = brands?.items ?? [];
  // Staff-picked brands first (Admin → Home page), else the brands with the most products.
  const brandSlugs = layout?.featured_brands.length ? layout.featured_brands : brandList.slice(0, 4).map((b) => b.slug);
  const featured = full
    ? full.featured_brand_details!
    : (await Promise.all(brandSlugs.map((slug) => api.brand(slug)))).filter((b): b is NonNullable<typeof b> => b !== null);
  const picks = layout?.featured_products ?? [];
  // Banner behind "Featured products": brands' own photos of OTHER products (the picks are shown
  // right below), one per brand where possible; falls back to the picks.
  const bannerPhotos = (() => {
    const shown = new Set(picks.map((p) => p.id));
    const pool = [...(layout?.new_arrivals ?? []), ...(layout?.on_sale ?? []), ...picks].filter((p) => p.image_url);
    const out: ProductCard[] = [];
    const brandsUsed = new Set<string>();
    for (const pass of [true, false]) {
      for (const p of pool) {
        if (out.length === 4) break;
        if (out.some((o) => o.id === p.id) || (pass && (shown.has(p.id) || brandsUsed.has(p.brand.id)))) continue;
        out.push(p);
        brandsUsed.add(p.brand.id);
      }
    }
    return out;
  })();
  const order = layout?.sections ?? ["new_arrivals", "featured_products", "on_sale", "about", "band", "featured_brands", "categories", "stats"];
  const stats = full?.stats
    ? [full.stats.products, full.stats.brands, countCategories(roots), full.stats.on_sale]
    : [all?.total ?? 0, brands?.total ?? 0, countCategories(roots), sale?.total ?? 0];

  // Every section below the hero; Admin → Home page decides which show and in what order.
  const sections: Record<string, ReactNode> = {
    /* ---------------- new arrivals ---------------- */
    new_arrivals: recent && recent.items.length > 0 && (
      <section className="bg-bg">
        <div className="shell py-20 lg:py-28">
          <div className="mb-10 flex flex-wrap items-end justify-between gap-4">
            <div>
              <Reveal>
                <Eyebrow>{c.newIn.eyebrow}</Eyebrow>
              </Reveal>
              <SplitLines lines={[c.newIn.title]} delay={120} className="mt-5 text-4xl font-semibold tracking-[-0.02em] sm:text-5xl" />
            </div>
            <PillLink href={`/${locale}/products?sort=newest`} variant="outline" arrow="right">
              {c.newIn.all}
            </PillLink>
          </div>
          <Reveal y={24}>
            <SnapRow>
              {recent.items.slice(0, 8).map((p) => (
                <Card key={p.id} product={p} locale={locale} morph={!shownBefore("new_arrivals", p.id)} />
              ))}
            </SnapRow>
          </Reveal>
        </div>
      </section>
    ),

    /* ---------------- featured products: a group photo banner + the picks ---------------- */
    featured_products: picks.length > 0 && (
      <section id="featured" className="bg-bg">
        <div className="shell py-20 lg:py-28">
          <Reveal y={32}>
            <div className="relative isolate overflow-hidden rounded-[2rem] bg-[#e7ddd2]">
              {/* The picks' own photos, as the brands shot them (2 on phones, 4 on wider screens). */}
              <div aria-hidden className="absolute inset-0 -z-10 grid grid-cols-2 sm:grid-cols-4">
                {bannerPhotos.map((p, i) => (
                  <img
                    key={p.id}
                    src={imgSrc(p.image_url, 600)!}
                    srcSet={imgSet(p.image_url, [400, 600, 900])}
                    sizes="(min-width: 640px) 25vw, 50vw"
                    alt=""
                    loading="lazy"
                    className={`hero-photo size-full object-cover object-[50%_20%] ${i >= 2 ? "max-sm:hidden" : ""}`}
                  />
                ))}
              </div>
              <div className="absolute inset-0 -z-10 bg-gradient-to-t from-[#1b140e]/90 via-[#1b140e]/45 to-transparent sm:from-[#1b140e]/75 sm:via-[#1b140e]/20" />
              <div className="flex min-h-[18rem] flex-col justify-end gap-4 p-6 text-white sm:min-h-[24rem] sm:p-10 lg:min-h-[28rem]">
                <Eyebrow light>{c.picks.eyebrow}</Eyebrow>
                <h2 className="max-w-[18ch] text-4xl font-semibold tracking-[-0.02em] sm:text-5xl [html[lang=ar]_&]:tracking-normal">{c.picks.title}</h2>
                <div className="flex flex-wrap items-end justify-between gap-4">
                  <p className="max-w-md text-base text-white/80">{layout?.featured_products_picked ? c.picks.sub : c.picks.auto}</p>
                  <PillLink href={`/${locale}/products`} variant="light" arrow="right">
                    {c.picks.all}
                  </PillLink>
                </div>
              </div>
            </div>
          </Reveal>
          <ul className="mt-10 grid grid-cols-2 gap-x-4 gap-y-10 md:grid-cols-3 lg:grid-cols-4 lg:gap-x-6">
            {picks.slice(0, 8).map((p, i) => (
              <Reveal as="li" key={p.id} y={24} delay={(i % 4) * 80} className="min-w-0">
                <Card product={p} locale={locale} morph={!shownBefore("featured_products", p.id)} />
              </Reveal>
            ))}
          </ul>
        </div>
      </section>
    ),

    /* ---------------- on sale: every discounted product, pinned ones first ---------------- */
    on_sale: saleItems.length > 0 && (
      <section id="sale" className="bg-bg">
        <div className="shell py-16 lg:py-24">
          <div className="rounded-[2rem] bg-[#f2e4d8] px-4 py-10 [--ink-muted:#5f5e5b] sm:px-8 sm:py-14 lg:px-12">
            <div className="mb-8 flex flex-wrap items-end justify-between gap-4 sm:mb-10">
              <div className="min-w-0">
                <Reveal className="flex flex-wrap items-center gap-3">
                  <Eyebrow>{c.sale.eyebrow}</Eyebrow>
                  {bestDeal > 0 && (
                    <span className="rounded-full bg-sale px-3 py-1 text-sm font-semibold text-white">{c.sale.upTo(bestDeal)}</span>
                  )}
                </Reveal>
                <SplitLines lines={[c.sale.title]} delay={120} className="mt-5 max-w-[18ch] text-4xl font-semibold tracking-[-0.02em] sm:text-5xl [html[lang=ar]_&]:tracking-normal" />
                <Reveal y={12} delay={200}>
                  <p className="mt-3 max-w-md text-base text-[rgb(17_17_17/0.65)]">{c.sale.sub(saleTotal)}</p>
                </Reveal>
              </div>
              <PillLink href={`/${locale}/products?discounted=true`} variant="dark" arrow="right">
                {c.sale.all}
              </PillLink>
            </div>
            <Reveal y={24}>
              <SnapRow>
                {saleItems.map((p) => (
                  <Card key={p.id} product={p} locale={locale} morph={!shownBefore("on_sale", p.id)} />
                ))}
              </SnapRow>
            </Reveal>
          </div>
        </div>
      </section>
    ),

    /* ---------------- about: warm ground + photo collage ---------------- */
    about: (
      <section id="about" className="relative isolate overflow-hidden bg-gradient-to-b from-bg via-[#f1e9df] to-[#ece2d6]">
        <div aria-hidden className="absolute -end-40 top-10 -z-10 size-[36rem] rounded-full bg-[radial-gradient(circle,rgb(207_128_71/0.16),transparent_65%)]" />
        <div className="shell grid items-center gap-12 py-20 lg:grid-cols-2 lg:gap-16 lg:py-28">
          <Reveal y={32} className="relative sm:pb-20">
            <div className="relative mb-14 sm:mb-0">
            <div className="aspect-[4/5] overflow-hidden rounded-[2rem] bg-[#e7ddd2] sm:aspect-[5/4] lg:aspect-[4/5]">
              <img
                src={photoSrc(PHOTOS.aboutMain, 900)}
                srcSet={photoSet(PHOTOS.aboutMain, [600, 900, 1200, 1600])}
                sizes="(min-width: 1024px) 45vw, 100vw"
                alt={c.about.photoAlt}
                loading="lazy"
                className="hs-zoom size-full object-cover object-[50%_40%]"
              />
            </div>
            <div className="absolute -bottom-12 end-0 w-[52%] overflow-hidden rounded-[1.5rem] border-[6px] border-[#f1e9df] bg-[#e7ddd2] sm:-bottom-20 shadow-[0_30px_60px_-30px_rgb(40_25_10/0.45)] sm:w-[44%]">
              <img src={photoSrc(PHOTOS.aboutInset, 600)} srcSet={photoSet(PHOTOS.aboutInset, [400, 600, 900])} sizes="(min-width: 640px) 20vw, 52vw" alt="" loading="lazy" className="aspect-[4/3] size-full object-cover object-[50%_22%]" />
            </div>
            </div>
            <div className="mt-4 flex items-center gap-2.5 rounded-2xl bg-white/85 px-3 py-2.5 text-sm leading-snug text-[rgb(17_17_17/0.75)] shadow-sm backdrop-blur sm:absolute sm:bottom-4 sm:start-4 sm:mt-0 sm:max-w-[44%]">
              <Globe className="shrink-0 text-xl text-[#111]" />
              <span>{c.about.globe}</span>
            </div>
          </Reveal>
          <div className="flex flex-col gap-10">
            <SplitWords
              text={c.about.lead}
              muted={c.about.muted}
              className="text-2xl font-medium leading-[1.35] tracking-[-0.01em] sm:text-3xl [html[lang=ar]_&]:leading-[1.6] [html[lang=ar]_&]:tracking-normal"
            />
            <Reveal y={12} delay={200} className="flex flex-wrap items-end justify-between gap-6 border-t border-[rgb(17_17_17/0.1)] pt-6">
              <div className="space-y-3">
                <p className="text-sm text-[rgb(17_17_17/0.65)]">{c.about.searchIn}</p>
                <div className="flex gap-2">
                  <Link href={`/${locale}/search/image`} aria-label={c.nav.photo} className="grid size-11 place-items-center rounded-full bg-[var(--accent)] text-white">
                    <span className="hs"><CameraIcon className="size-4" /></span>
                  </Link>
                  <Link href="/ar" hrefLang="ar" aria-label="العربية" className="grid size-11 place-items-center rounded-full bg-white text-sm text-[rgb(17_17_17/0.7)]">
                    <span className="hs">ع</span>
                  </Link>
                  <Link href="/en" hrefLang="en" aria-label="EN · English" className="grid size-11 place-items-center rounded-full bg-white text-xs font-medium text-[rgb(17_17_17/0.7)]">
                    <span className="hs">EN</span>
                  </Link>
                </div>
              </div>
              <PillLink href={`/${locale}/brands`} variant="outline" arrow="right">
                {c.about.cta}
              </PillLink>
            </Reveal>
          </div>
        </div>
      </section>
    ),

    /* ---------------- search · compare · buy ---------------- */
    band: (
      <section className="bg-bg">
        <ul className="shell flex flex-col gap-3 py-10 sm:flex-row sm:gap-4">
          {[
            { label: c.band[0], cls: "bg-surface text-[#111]" },
            { label: c.band[1], cls: "bg-gradient-to-br from-[var(--accent-from)] to-[var(--accent-to)] text-white" },
            { label: null, cls: "bg-[#0a0a0a] text-white" },
            { label: c.band[2], cls: "bg-[rgb(241_240_238/0.6)] text-[rgb(17_17_17/0.6)]" },
          ].map((tile, i) => (
            <Reveal as="li" key={i} y={28} delay={i * 120} className="flex-1">
              <div className={`hs-tile grid h-24 place-items-center rounded-full text-3xl font-medium sm:h-40 sm:text-4xl ${tile.cls}`}>
                {tile.label ?? <ArrowRight className="text-4xl sm:text-5xl rtl:rotate-180" />}
              </div>
            </Reveal>
          ))}
        </ul>
      </section>
    ),

    /* ---------------- featured brands ---------------- */
    featured_brands: featured.length > 0 && (
      <section id="brands" className="bg-bg">
        <div className="shell pb-20 pt-10 lg:pb-28">
          <Reveal className="text-center">
            <Eyebrow className="rounded-full border border-line px-4 py-1.5">{c.featured.eyebrow}</Eyebrow>
          </Reveal>
          <SplitLines lines={[c.featured.title]} delay={120} className="mx-auto mb-12 mt-5 w-fit text-center text-4xl font-semibold tracking-[-0.02em] sm:text-5xl" />
          <ul className="grid gap-6 md:grid-cols-2">
            {featured.map((b, i) => {
              const name = localized(locale, b.name, b.name_ar);
              const desc = localized(locale, b.description ?? "", b.description_ar) || c.featured.fallback(b.active_product_count);
              return (
                <Reveal as="li" key={b.slug} y={48} delay={i * 90}>
                  <Link href={`/${locale}/products?brand=${b.slug}`} className="block">
                    <article className="hs-card relative flex min-h-[22rem] flex-col overflow-hidden rounded-[2rem] bg-[#0a0a0a] p-6 text-white ring-1 ring-white/5 sm:min-h-[26rem] sm:p-8">
                      <div className="flex items-start justify-between text-xs uppercase tracking-[0.025em] text-white/65">
                        <span>
                          {b.country_of_origin === "EG" ? c.featured.egypt : b.country_of_origin ?? c.featured.eyebrow} — {c.featured.products(b.active_product_count)}
                          {layout?.sponsored_brands?.includes(b.slug) && (
                            <span className="ms-2 rounded-full border border-white/30 px-2 py-0.5 normal-case tracking-normal text-white/80">
                              {t(locale).sponsored}
                            </span>
                          )}
                        </span>
                        <span className="hs-badge grid size-11 place-items-center rounded-full bg-white/10 text-white ring-1 ring-white/15">
                          <ArrowUpRight className="rtl:-scale-x-100" />
                        </span>
                      </div>
                      <div className="pointer-events-none grid flex-1 place-items-center py-6 sm:py-8">
                        {b.logo_url ? (
                          <span className={`flex h-24 w-fit min-w-24 max-w-[80%] items-center justify-center rounded-[1.5rem] px-5 py-4 shadow-[0_20px_50px_-20px_rgb(0_0_0/0.6)] sm:h-36 sm:min-w-36 sm:max-w-[70%] sm:rounded-[1.75rem] sm:px-6 sm:py-5 ${b.logo_url.includes("-light.") ? "bg-white/10 ring-1 ring-white/15" : "bg-white"}`}>
                            <img src={imgSrc(b.logo_url)!} alt={`${name} logo`} loading="lazy" className="max-h-full w-auto max-w-full object-contain" />
                          </span>
                        ) : (
                          <span className="flex items-start gap-1 text-7xl font-semibold text-white/90">
                            {name.slice(0, 1).toUpperCase()}
                            <LogoMark className="mt-2 text-xs text-[#cf8047]" />
                          </span>
                        )}
                      </div>
                      <div>
                        <h3 className="text-2xl font-medium tracking-[-0.01em] sm:text-3xl">{name}</h3>
                        <p className="mt-2 line-clamp-2 max-w-md text-sm text-white/55">{desc}</p>
                        {b.categories.length > 0 && (
                          <div className="mt-5 flex flex-wrap gap-2">
                            {b.categories.slice(0, 3).map((cat) => (
                              <span key={cat.slug} className="inline-flex rounded-full border border-white/25 px-4 py-2 text-sm">
                                {localized(locale, cat.name_en, cat.name_ar)}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    </article>
                  </Link>
                </Reveal>
              );
            })}
          </ul>
        </div>
      </section>
    ),
  /* ---------------- categories ---------------- */
    categories: roots.length > 0 && (
      <section id="categories" className="bg-bg">
        <div className="shell py-20 lg:py-28">
          <Reveal>
            <Eyebrow>{c.categories.eyebrow}</Eyebrow>
          </Reveal>
          <SplitLines lines={[c.categories.title]} delay={120} className="mb-12 mt-5 max-w-[16ch] text-4xl font-semibold tracking-[-0.02em] sm:mb-14 sm:text-5xl" />
          <ul>
            {roots.map((cat, i) => (
              <Reveal as="li" key={cat.slug} y={24} delay={i * 80} className={i ? "border-t border-line" : ""}>
                <Link href={`/${locale}/products?category=${cat.slug}`} className="block">
                  <div className="hs-row flex items-center gap-4 rounded-[1.25rem] py-6 sm:gap-6 sm:py-8">
                    <span className="w-7 text-sm font-medium text-[rgb(17_17_17/0.62)] sm:w-10" dir="ltr">
                      {String(i + 1).padStart(2, "0")}
                    </span>
                    <h3 className="flex-1 text-2xl font-medium tracking-[-0.01em] sm:text-3xl md:text-4xl">
                      {localized(locale, cat.name_en, cat.name_ar)}
                    </h3>
                    <p className="hidden max-w-xs text-sm text-[rgb(17_17_17/0.55)] lg:block">
                      {(cat.children ?? []).slice(0, 4).map((ch) => localized(locale, ch.name_en, ch.name_ar)).join(locale === "ar" ? "، " : ", ")}
                    </p>
                    <span className="hs-arrow grid size-10 shrink-0 place-items-center rounded-full bg-[#0a0a0a] text-white sm:size-12">
                      <ArrowUpRight className="rtl:-scale-x-100" />
                    </span>
                  </div>
                </Link>
              </Reveal>
            ))}
          </ul>
        </div>
      </section>
    ),

    /* ---------------- stats ---------------- */
    stats: (
      <section className="bg-bg">
        <div className="shell">
          <Reveal y={40} className="on-dark rounded-[2rem] bg-[#0a0a0a] px-6 py-12 text-white sm:px-8 sm:py-16 md:px-16" style={{ "--from": "translateY(40px) scale(0.99)" } as CSSProperties}>
            <Eyebrow light>{c.stats.eyebrow}</Eyebrow>
            <SplitLines lines={[c.stats.title]} delay={120} className="mt-4 max-w-[20ch] text-3xl font-medium tracking-[-0.01em] md:text-4xl" />
            <ul className="mt-14 grid grid-cols-2 gap-x-8 gap-y-12 lg:grid-cols-4">
              {stats.map((value, i) => (
                <Reveal as="li" key={i} y={20} delay={i * 90}>
                  <p className="text-5xl font-semibold tracking-[-0.02em] sm:text-6xl md:text-7xl">
                    <span data-count={value} data-locale={num}>
                      {value.toLocaleString(num)}
                    </span>
                  </p>
                  <p className="mt-3 text-sm text-white/55">{c.stats.items[i]}</p>
                </Reveal>
              ))}
            </ul>
          </Reveal>
        </div>
      </section>
    ),
  };

  return (
    <>
      {/* ---------------- hero: editorial picture + the search panel ---------------- */}
      <section id="home" className="relative isolate overflow-hidden bg-[#e9e5e0] lg:min-h-[100svh] lg:rounded-b-[2rem]">
        {/* The picture: full screen on desktop, a banner on phones (the panel sits under it). */}
        <div data-parallax="0.25" className="relative aspect-[1672/941] w-full overflow-hidden pt-16 lg:absolute lg:inset-0 lg:aspect-auto lg:pt-0">
          <img
            src="/hero/wardrobe-hero-1672.webp"
            srcSet={HERO_SRCSET}
            sizes="100vw"
            alt={c.hero.headline}
            fetchPriority="high"
            className="hero-photo absolute inset-0 size-full object-cover object-[50%_35%]"
          />
          <div className="pointer-events-none absolute inset-x-0 bottom-0 h-1/3 bg-gradient-to-t from-[#e9e5e0]/90 to-transparent lg:h-1/2 lg:from-[#e9e5e0]" />
        </div>

        <div className="shell relative z-20 pb-10 lg:absolute lg:inset-x-0 lg:bottom-0 lg:pb-12">
          <Reveal gate kind="scale" delay={350} className="mx-auto max-w-4xl">
            <div className="rounded-[2rem] border border-white/70 bg-white/75 p-4 shadow-[0_30px_80px_-40px_rgb(20_19_17/0.55)] backdrop-blur-xl sm:p-6">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-1">
                <h1 className="text-xl font-semibold tracking-[-0.01em] sm:text-2xl [html[lang=ar]_&]:tracking-normal">{c.hero.headline}</h1>
                <span className="flex items-center gap-2 text-sm text-[rgb(17_17_17/0.6)]">
                  <LogoMark className="text-[var(--accent)]" />
                  {locale === "ar"
                    ? `${stats[0].toLocaleString(num)} منتج من ${stats[1].toLocaleString(num)} براند`
                    : `${stats[0].toLocaleString(num)} products from ${stats[1]} brands`}
                </span>
              </div>

              <div className="grid gap-3 md:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)] md:items-stretch">
                {/* The core action: search by photo. */}
                <Link
                  href={`/${locale}/search/image`}
                  className="photo-cta flex min-h-20 items-center gap-4 rounded-[1.5rem] px-5 py-4 sm:min-h-24"
                >
                  <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-white/20 sm:size-14">
                    <CameraIcon className="size-6 sm:size-7" />
                  </span>
                  <span className="min-w-0">
                    <span className="block text-lg font-semibold leading-tight sm:text-xl">{c.hero.photoBig}</span>
                    <span className="mt-0.5 block text-sm leading-snug text-white/85">{c.hero.photoSub}</span>
                  </span>
                  <ArrowRight className="ms-auto shrink-0 text-xl rtl:rotate-180" />
                </Link>

                <div className="flex min-w-0 flex-col justify-center gap-2">
                  <p className="px-1 text-xs font-medium text-[rgb(17_17_17/0.65)]">{c.hero.orType}</p>
                  <Suspense>
                    <SearchBox locale={locale} large />
                  </Suspense>
                </div>
              </div>

              <div className="mt-4 flex flex-wrap items-center gap-2">
                {suggestionsFrom(recent?.items ?? []).map((s) => (
                  <Link key={s} href={`/${locale}/products?q=${encodeURIComponent(s)}`} className="glass inline-flex min-h-11 items-center px-4 text-xs font-medium sm:min-h-9 sm:px-3">
                    {s}
                  </Link>
                ))}
                <span className="ms-auto flex flex-wrap gap-2">
                  <Link href={`/${locale}/outfit`} className="glass inline-flex min-h-11 items-center gap-1.5 px-4 text-xs font-semibold sm:min-h-9 sm:px-3">
                    ✦ {c.hero.outfit}
                  </Link>
                  <Link href={`/${locale}/fit-id`} className="glass inline-flex min-h-11 items-center gap-1.5 px-4 text-xs font-semibold sm:min-h-9 sm:px-3">
                    📏 {c.hero.fitId}
                  </Link>
                </span>
              </div>
            </div>
          </Reveal>
        </div>
      </section>

      {order.map((key) => <Fragment key={key}>{sections[key]}</Fragment>)}
      <MobileDock locale={locale} />
    </>
  );
}
