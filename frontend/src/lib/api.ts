import { unstable_rethrow } from "next/navigation";

/** Public API address: used in links the visitor's browser opens (e.g. "Go to store"). */
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";
/** Server-side data fetches go straight to the API on the same machine, not out through the
 *  public address and back in (faster, and they don't count against visitors' rate limits). */
const DATA_URL = typeof window === "undefined" ? (process.env.DOLABA_API_PROXY ?? API_URL) : API_URL;

export type PriceStatus = "current" | "stale" | "unknown";
export type Availability = "available" | "unavailable" | "unknown";

export interface Category {
  id: string;
  slug: string;
  name_en: string;
  name_ar: string;
  children: Category[];
}

export interface BrandRef {
  id: string;
  slug: string;
  name: string;
  name_ar: string | null;
}

export interface Brand extends BrandRef {
  description: string | null;
  description_ar: string | null;
  country_of_origin: string | null;
  logo_url: string | null;
  website_url: string | null;
  status: string;
  active_product_count: number;
}

export interface BrandDetail extends Brand {
  categories: Category[];
}

export interface Color {
  name_en: string;
  name_ar: string;
  hex_code: string | null;
  normalized_family: string;
}

export interface Price {
  amount: string | null;
  original_amount: string | null;
  discount_percent: number | null;
  currency: string;
  status: PriceStatus;
  last_checked_at: string | null;
}

export interface ProductCard {
  id: string;
  slug: string;
  name: string;
  brand: BrandRef;
  category_slug: string | null;
  image_url: string | null;
  hover_image_url?: string | null;
  price: Price | null;
  availability: Availability;
  colors: Color[];
  sizes: string[];
  /** Paid placement in a curated spot: shown with a "Sponsored" label. */
  sponsored?: boolean;
}

export interface ProductDetail extends ProductCard {
  description: string | null;
  gender: string | null;
  category: Category | null;
  images: string[];
  attributes: {
    code: string;
    name_en: string;
    name_ar: string;
    value_en: string | null;
    value_ar: string | null;
    verified: boolean;
  }[];
  store_url: string | null;
  orderable?: boolean;
  /** Partner code to use at the brand's own store. */
  discount?: { code: string; note: string | null; note_ar: string | null } | null;
  variants: { id: string | null; sku: string | null; size: string | null; raw_color: string | null; availability: Availability; price: Price | null }[];
  similar: ProductCard[];
  alternatives: ProductCard[];
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface SearchResult extends Page<ProductCard> {
  interpreted: Record<string, unknown>;
}

export interface DetectedCategory {
  slug: string;
  name_en: string;
  name_ar: string;
  level: "leaf" | "parent";
  confidence: number;
}

export interface ImageSearchResult extends Page<ProductCard> {
  similarity: Record<string, number>;
  model: string;
  detected: DetectedCategory | null;
}

export class ImageSearchError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

/** Browser-side: upload a photo (already cropped/downscaled) and get similar products. */
export async function searchByImage(image: Blob, params: Params = {}): Promise<ImageSearchResult> {
  const body = new FormData();
  body.append("image", image, "photo.jpg");
  // Same-origin through the Next.js proxy: no CORS, no localhost/127.0.0.1 mismatch.
  const res = await fetch(`/api/v1/search/image${toQuery(params)}`, { method: "POST", body });
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}));
    throw new ImageSearchError(res.status, detail?.detail ?? res.statusText);
  }
  return (await res.json()) as ImageSearchResult;
}

type Params = Record<string, string | string[] | undefined>;

function toQuery(params: Params): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === "") continue;
    for (const item of Array.isArray(v) ? v : [v]) q.append(k, item);
  }
  const s = q.toString();
  return s ? `?${s}` : "";
}

// Products, prices and brands are fetched fresh on every request: dashboard edits must show
// immediately, and a cached price must never be shown as current (spec §9). Only the
// rarely-changing category tree is cached briefly.
const SLOW_CHANGING = new Set(["/categories"]);

async function get<T>(path: string, params: Params = {}): Promise<T | null> {
  try {
    const res = await fetch(
      `${DATA_URL}/api/v1${path}${toQuery(params)}`,
      SLOW_CHANGING.has(path) ? { next: { revalidate: 60 } } : { cache: "no-store" },
    );
    if (res.status === 404) return null;
    if (!res.ok) throw new Error(`${res.status} ${path}`);
    return (await res.json()) as T;
  } catch (err) {
    // Let Next.js's own control-flow signals through (e.g. "this page renders per request"),
    // otherwise a page could be prerendered once with empty data.
    unstable_rethrow(err);
    console.error("API error", path, err);
    return null;
  }
}

export interface CheckoutInfo {
  orderable: boolean;
  methods: ("card" | "cod")[];
  shipping_fee: string;
  currency: string;
  product: {
    slug: string;
    name: string;
    brand: { name: string; name_ar: string | null; slug: string };
    image: string | null;
    variants: { id: string; size: string | null; color: string | null; price: string | null; original_price: string | null; available: boolean }[];
  };
}

export interface HomeLayout {
  sections: string[];
  featured_products: ProductCard[];
  featured_products_picked: boolean;
  new_arrivals: ProductCard[];
  on_sale: ProductCard[];
  on_sale_total: number;
  featured_brands: string[];
  /** Featured brands whose placement is paid for (labelled "Sponsored"). */
  sponsored_brands?: string[];
  /** The featured brands' cards (staff picks, else the brands with most products). */
  featured_brand_details?: BrandDetail[];
  stats?: { products: number; brands: number; on_sale: number };
}

export const api = {
  home: () => get<HomeLayout>("/home"),
  checkout: (slug: string) => get<CheckoutInfo>(`/checkout/${encodeURIComponent(slug)}`),
  categories: () => get<Category[]>("/categories"),
  brands: (params: Params = {}) => get<Page<Brand>>("/brands", params),
  products: (params: Params = {}) => get<Page<ProductCard>>("/products", params),
  search: (params: Params) => get<SearchResult>("/search", params),
  brand: (slug: string) => get<BrandDetail>(`/brands/${encodeURIComponent(slug)}`),
  product: (slug: string) => get<ProductDetail>(`/products/${encodeURIComponent(slug)}`),
};

/** Outbound links go through the API so every click is recorded (spec §3.8). */
export function outboundUrl(productId: string, sourcePage: string): string {
  return `${API_URL}/api/v1/out/${productId}${toQuery({ source_page: sourcePage })}`;
}

/**
 * Our own media (demo images, staff uploads) is stored with the API's absolute URL; serve it
 * through the site's /media proxy so it loads from any host the site is opened on.
 * External store images are returned unchanged.
 */
export function imgSrc(url: string | null | undefined, width?: number): string | null {
  if (!url) return null;
  try {
    const u = new URL(url);
    if (u.pathname.startsWith("/media/") && (u.hostname === "localhost" || u.hostname === "127.0.0.1")) {
      return u.pathname + u.search;
    }
    if (width && resizable(u)) {
      // Shopify's image CDN resizes on request: never download a 3456 px photo for a 300 px card.
      u.searchParams.delete("height");
      u.searchParams.delete("crop");
      u.searchParams.set("width", String(width));
      return u.toString();
    }
  } catch {
    return url;
  }
  return url;
}

function resizable(u: URL): boolean {
  return u.hostname === "cdn.shopify.com" || u.pathname.includes("/cdn/shop/");
}

/** srcset for store images that can be resized on the CDN (undefined for the rest). */
export function imgSet(url: string | null | undefined, widths: number[]): string | undefined {
  if (!url) return undefined;
  try {
    if (!resizable(new URL(url))) return undefined;
  } catch {
    return undefined;
  }
  return widths.map((w) => `${imgSrc(url, w)} ${w}w`).join(", ");
}
