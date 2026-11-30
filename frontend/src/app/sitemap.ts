import type { MetadataRoute } from "next";

import { api } from "@/lib/api";

const SITE = (process.env.DOLABA_SITE_URL ?? "http://localhost:3100").replace(/\/$/, "");
const LOCALES = ["ar", "en"] as const;
const MAX_PRODUCT_PAGES = 30; // 60 per page → up to 1,800 products

export const revalidate = 3600;

/** Every public page in both languages, with the other language as an alternate. */
export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const entry = (path: string, priority: number, lastModified?: string): MetadataRoute.Sitemap[number] => ({
    url: `${SITE}/ar${path}`,
    lastModified,
    priority,
    alternates: { languages: Object.fromEntries(LOCALES.map((l) => [l, `${SITE}/${l}${path}`])) },
  });

  const out: MetadataRoute.Sitemap = [
    entry("", 1),
    entry("/products", 0.9),
    entry("/brands", 0.8),
    entry("/search/image", 0.7),
    entry("/outfit", 0.6),
    entry("/fit-id", 0.5),
    entry("/for-brands", 0.6),
    entry("/privacy", 0.3),
    entry("/terms", 0.3),
  ];

  const [categories, brands] = await Promise.all([api.categories(), api.brands({ page_size: "100" })]);
  for (const c of categories ?? []) {
    out.push(entry(`/products?category=${c.slug}`, 0.7));
    for (const child of c.children ?? []) out.push(entry(`/products?category=${child.slug}`, 0.6));
  }
  for (const b of brands?.items ?? []) out.push(entry(`/products?brand=${b.slug}`, 0.7));

  for (let page = 1; page <= MAX_PRODUCT_PAGES; page++) {
    const res = await api.products({ page: String(page), page_size: "60", sort: "newest" });
    for (const p of res?.items ?? []) out.push(entry(`/products/${p.slug}`, 0.6));
    if (!res || page * 60 >= res.total) break;
  }
  return out;
}
