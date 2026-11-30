"use client";

import { useCallback, useEffect, useState } from "react";

/** Same-origin calls through the Next.js proxy (/api → FastAPI). */
const BASE = "/api/v1/admin";

export class AdminError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

function errorMessage(detail: unknown, fallback: string): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(1).join(".")}: ${d.msg}`)
      .join("; ");
  }
  return fallback;
}

export async function adminFetch<T = unknown>(
  path: string,
  init: { method?: string; json?: unknown; form?: FormData } = {},
): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: init.method ?? (init.json || init.form ? "POST" : "GET"),
    credentials: "same-origin",
    // The custom header is the CSRF guard the API requires on every change.
    headers: { "X-Dolaba-Admin": "1", ...(init.json ? { "Content-Type": "application/json" } : {}) },
    body: init.form ?? (init.json !== undefined ? JSON.stringify(init.json) : undefined),
  });
  if (res.status === 401 && !path.startsWith("/auth/login")) {
    // Full reload on purpose: drops all client state from the expired session.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.href = "/admin/login";
    throw new AdminError(401, "Not signed in");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new AdminError(res.status, errorMessage(body?.detail, res.statusText));
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

/** Minimal data hook: load on mount / when `path` changes, `reload()` after edits. */
export function useAdmin<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Called from event handlers after an edit.
  const reload = useCallback(async () => {
    if (!path) return;
    try {
      setData(await adminFetch<T>(path));
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [path]);

  // Initial load / path change. State is only set after the request resolves, and a
  // response for an outdated path is ignored.
  useEffect(() => {
    if (!path) return;
    let current = true;
    adminFetch<T>(path)
      .then((d) => current && (setData(d), setError(null)))
      .catch((e) => current && setError(e instanceof Error ? e.message : String(e)));
    return () => {
      current = false;
    };
  }, [path]);

  return { data, error, reload, setData };
}

// ---------- types (mirror backend app/api/admin/schemas.py) ----------

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface AdminUser {
  id: string;
  email: string;
  full_name: string | null;
  role: "admin" | "editor" | "viewer";
  is_active: boolean;
  last_login_at: string | null;
}

export interface Brand {
  id: string;
  name: string;
  name_ar: string | null;
  slug: string;
  description: string | null;
  description_ar: string | null;
  country_of_origin: string | null;
  website_url: string | null;
  logo_url: string | null;
  status: string;
  verification_method: string | null;
  created_at: string;
  deleted_at: string | null;
  product_count: number;
  accepts_orders?: boolean;
  order_email?: string | null;
  order_webhook_url?: string | null;
  order_webhook_secret?: string | null;
  order_whatsapp?: string | null;
  sponsored_until?: string | null;
  discount_code?: string | null;
  discount_note?: string | null;
  discount_note_ar?: string | null;
}

export interface ProductRow {
  id: string;
  slug: string;
  name: string;
  brand: { id: string; name: string; slug: string };
  category_slug: string | null;
  status: string;
  gender: string | null;
  image_url: string | null;
  image_count: number;
  min_price: string | null;
  currency: string | null;
  has_material: boolean;
  updated_at: string;
}

export interface Variant {
  id: string;
  sku: string | null;
  size: string | null;
  raw_color: string | null;
  color_name: string | null;
  price: string | null;
  original_price: string | null;
  currency: string;
  availability: string;
  last_checked_at: string | null;
}

export interface ProductImage {
  id: string;
  image_url: string;
  image_role: string;
  usage_permission_status: string;
  sort_order: number;
  has_embedding: boolean;
}

export interface ProductDetail {
  id: string;
  slug: string;
  name: string;
  description: string | null;
  brand: { id: string; name: string; slug: string };
  category_id: string | null;
  gender: string | null;
  status: string;
  created_at: string;
  updated_at: string;
  variants: Variant[];
  images: ProductImage[];
  attributes: { id: string; code: string; value: string | null; confidence: string; verification_status: string }[];
  sources: { id: string; product_url: string; external_product_id: string; last_checked_at: string | null }[];
}

export interface Category {
  id: string;
  parent_id: string | null;
  slug: string;
  name_en: string;
  name_ar: string;
  is_active: boolean;
  sort_order: number;
  product_count: number;
}

export interface EditVariant {
  id: string;
  sku: string | null;
  size: string | null;
  raw_color: string | null;
  price: string | null;
  original_price: string | null;
  currency: string;
  availability: string;
  manual_override: boolean;
  last_checked_at: string | null;
}

export interface EditProduct {
  id: string;
  name: string;
  slug: string;
  status: string;
  brand_id: string;
  brand_name: string;
  image_url: string | null;
  variants: EditVariant[];
}

export interface SyncStatus {
  settings: { auto_enabled: boolean; hour: number; last_auto_date: string | null };
  next_run: string | null;
  run: {
    running: boolean;
    trigger: string | null;
    started_at: string | null;
    finished_at: string | null;
    total: number;
    done: number;
    current: string | null;
    results: { brand: string; job_id: string; status: string; stats: Record<string, number | boolean>; error: string | null }[];
  };
  sources: { source_id: string; brand_id: string; brand_name: string; adapter: string; last_checked_at: string | null; last_status: string | null; last_stats: Record<string, number | boolean> }[];
}

export interface ChangeItem {
  at: string;
  kinds: string[];
  product_id: string;
  product: string;
  brand: string;
  size: string | null;
  color: string | null;
  price: [string | null, string | null];
  original_price: [string | null, string | null];
  availability: [string | null, string | null];
}

export interface OrderRow {
  id: string;
  number: string;
  status: string;
  source: "website" | "manual";
  payment_method: string;
  payment_status: string;
  brand_id: string;
  brand_name: string;
  customer_name: string;
  customer_phone: string;
  city: string;
  total: string;
  currency: string;
  items_count: number;
  created_at: string;
  group_number?: string | null;
}

export interface OrderDetail extends OrderRow {
  customer_email: string | null;
  address: string;
  notes: string | null;
  subtotal: string;
  shipping_fee: string;
  payment_provider: string | null;
  payment_reference: string | null;
  forwarded_at: string | null;
  forward_log: string | null;
  items: { id: string; product_id: string | null; product_name: string; size: string | null; color: string | null; store_url: string | null; unit_price: string; quantity: number; line_total: string }[];
  whatsapp_link: string | null;
  brand_channels: { accepts_orders: boolean; email: string | null; webhook: boolean; whatsapp: string | null };
}

export interface PaymentSettings {
  checkout_enabled: boolean;
  card_enabled: boolean;
  cod_enabled: boolean;
  shipping_fee: string;
  paymob_base_url: string;
  paymob_public_key: string;
  paymob_integration_id: string;
  has_paymob_secret_key: boolean;
  has_paymob_hmac_secret: boolean;
  card_ready: boolean;
  webhook_url: string;
  redirect_url: string;
}

export interface ContactRequest {
  id: string;
  name: string;
  email: string;
  brand_name: string | null;
  topic: "brand_listing" | "correction" | "other";
  message: string;
  locale: string;
  status: "new" | "handled" | "spam";
  created_at: string;
}

export interface QualityIssue {
  id: string;
  product_id: string;
  product_name: string;
  product_slug: string;
  issue_type: string;
  severity: string;
  status: string;
  details: Record<string, unknown> | null;
  resolution_notes: string | null;
  created_at: string;
}

export interface AuditEntry {
  id: string;
  user_email: string | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  changes: Record<string, unknown> | null;
  created_at: string;
}

export interface BrandSource {
  id: string;
  brand_id: string;
  source_type: string;
  source_url: string;
  is_official: boolean;
  collection_permission: string;
  image_usage_basis: string;
  platform: string | null;
  adapter: string | null;
  is_active: boolean;
  notes: string | null;
  last_checked_at: string | null;
  created_at: string;
  last_job: CrawlJob | null;
}

export interface DetectResult {
  origin: string;
  platform: string;
  adapter: string | null;
  robots_allowed?: boolean;
  notes: string[];
}

export interface CrawlJob {
  id: string;
  source_id: string;
  source_url: string | null;
  brand_id: string | null;
  brand_name: string | null;
  options: Record<string, unknown> | null;
  stats: Record<string, number | boolean> | null;
  job_type: string;
  status: string;
  attempt: number;
  started_at: string | null;
  finished_at: string | null;
  products_discovered: number;
  products_processed: number;
  error_count: number;
  error_summary: string | null;
  created_at: string;
}

/** Product images are stored with the API's absolute media URL; show them via the proxy. */
export function mediaSrc(url: string): string {
  const i = url.indexOf("/media/");
  return i >= 0 ? url.slice(i) : url;
}
