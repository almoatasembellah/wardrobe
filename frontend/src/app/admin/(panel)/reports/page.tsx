"use client";

import { Suspense, useMemo } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";

import { Card, ErrorNote, Field, Input, PageHeader, Select } from "@/components/admin/ui";
import { useAdmin, type Brand, type Page } from "@/lib/adminApi";

interface Report {
  brand: { id: string; name: string; name_ar: string | null; slug: string };
  month: string;
  from: string;
  to: string;
  clicks: number;
  previous_month_clicks: number;
  days: { date: string; clicks: number }[];
  top_products: { id: string; name: string; slug: string; clicks: number }[];
  pages: { page: string; clicks: number }[];
  orders: { count: number; total: string; currency: string; by_status: Record<string, number> };
  live_products: number;
  sponsored: boolean;
  sponsored_until: string | null;
  discount_code: string | null;
}

const PAGE_NAMES: Record<string, string> = {
  product: "Product page",
  home: "Home page",
  listing: "Product lists",
  search: "Search",
  image_search: "Photo search",
  unknown: "Not recorded",
};

function lastMonth(): string {
  const d = new Date();
  d.setDate(1);
  d.setMonth(d.getMonth() - 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

function Stat({ label, value, note }: { label: string; value: string | number; note?: string }) {
  return (
    <Card className="!p-5">
      <p className="text-sm text-ink-muted">{label}</p>
      <p className="mt-1 text-3xl font-semibold tracking-tight">{value}</p>
      {note && <p className="mt-1 text-sm text-ink-muted">{note}</p>}
    </Card>
  );
}

function ReportView() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const { data: brands } = useAdmin<Page<Brand>>("/brands?page_size=200");
  const brandId = params.get("brand") ?? "";
  const month = params.get("month") ?? lastMonth();
  const { data: r, error } = useAdmin<Report>(
    brandId ? `/reports/brand?brand_id=${encodeURIComponent(brandId)}&month=${encodeURIComponent(month)}` : null,
  );
  const set = (key: string, value: string) => {
    const next = new URLSearchParams(params.toString());
    next.set(key, value);
    if (key === "brand" && !next.get("month")) next.set("month", month);
    router.replace(`${pathname}?${next.toString()}`);
  };
  const options = useMemo(
    () => [["", "Choose a brand…"] as [string, string], ...(brands?.items ?? []).filter((b) => !b.deleted_at).map((b) => [b.id, b.name] as [string, string])],
    [brands],
  );
  const peak = Math.max(1, ...(r?.days.map((d) => d.clicks) ?? [0]));
  const change = r && r.previous_month_clicks > 0 ? Math.round(((r.clicks - r.previous_month_clicks) / r.previous_month_clicks) * 100) : null;
  const egp = (v: string) => `${Number(v).toLocaleString("en-EG", { maximumFractionDigits: 0 })} EGP`;

  return (
    <>
      {/* Print / Save as PDF: only the report itself. */}
      <style>{`@media print { aside, header, .no-print { display: none !important } main { max-width: none !important; padding: 0 !important } }`}</style>
      <PageHeader
        title="Brand reports"
        subtitle="What Wardrobe sent each brand in a month: store visits, top products and orders. Send it to the brand as a PDF or CSV."
      />
      <Card className="no-print mb-6">
        <div className="grid gap-4 md:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_auto] md:items-end">
          <Field label="Brand">
            <Select aria-label="Brand" value={brandId} onChange={(e) => set("brand", e.target.value)} options={options} />
          </Field>
          <Field label="Month">
            <Input type="month" value={month} max={new Date().toISOString().slice(0, 7)} onChange={(e) => e.target.value && set("month", e.target.value)} />
          </Field>
          {r && (
            <div className="flex flex-wrap gap-2">
              <a
                className="inline-flex min-h-11 items-center rounded-full border border-line px-5 text-[15px] font-medium hover:border-ink"
                href={`/api/v1/admin/reports/brand.csv?brand_id=${encodeURIComponent(brandId)}&month=${encodeURIComponent(month)}`}
              >
                Download CSV
              </a>
              <button type="button" onClick={() => window.print()} className="inline-flex min-h-11 items-center rounded-full bg-ink px-5 text-[15px] font-medium text-bg">
                Print / Save PDF
              </button>
            </div>
          )}
        </div>
      </Card>
      <ErrorNote error={error} />
      {!brandId && <p className="py-16 text-center text-ink-muted">Choose a brand to see its report.</p>}
      {brandId && !r && !error && <p className="py-16 text-center text-ink-muted">Loading the report…</p>}

      {r && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-baseline justify-between gap-3">
            <h2 className="text-2xl font-semibold">
              {r.brand.name} <span className="text-ink-muted">· {r.from} → {r.to}</span>
            </h2>
            <p className="text-sm text-ink-muted">
              {r.sponsored ? `Sponsored (until ${r.sponsored_until})` : "Not sponsored"}
              {r.discount_code ? ` · Code ${r.discount_code}` : ""}
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <Stat
              label="Store visits from Wardrobe"
              value={r.clicks.toLocaleString("en")}
              note={change === null ? `Previous month: ${r.previous_month_clicks}` : `${change >= 0 ? "+" : ""}${change}% vs previous month (${r.previous_month_clicks})`}
            />
            <Stat label="Orders through Wardrobe" value={r.orders.count} note={egp(r.orders.total)} />
            <Stat label="Products live on Wardrobe" value={r.live_products} />
          </div>

          <Card>
            <h3 className="text-lg font-semibold">Store visits per day</h3>
            {r.clicks === 0 ? (
              <p className="py-8 text-center text-ink-muted">No store visits recorded this month.</p>
            ) : (
              <div className="mt-4 flex h-40 items-end gap-[3px]" role="img" aria-label={`Store visits per day, highest ${peak}`}>
                {r.days.map((d) => (
                  <div key={d.date} className="group relative flex h-full min-w-0 flex-1 items-end">
                    <div
                      title={`${d.date}: ${d.clicks}`}
                      className="w-full rounded-t bg-[var(--accent)]"
                      style={{ height: `${Math.max(d.clicks ? 4 : 1, (d.clicks / peak) * 100)}%`, opacity: d.clicks ? 1 : 0.25 }}
                    />
                  </div>
                ))}
              </div>
            )}
            <div className="mt-2 flex justify-between text-xs text-ink-muted">
              <span>{r.from}</span>
              <span>{r.to}</span>
            </div>
          </Card>

          <div className="grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
            <Card>
              <h3 className="text-lg font-semibold">Most visited products</h3>
              {r.top_products.length === 0 ? (
                <p className="py-6 text-ink-muted">Nothing yet.</p>
              ) : (
                <ol className="mt-3 divide-y divide-line">
                  {r.top_products.map((p, i) => (
                    <li key={p.id} className="flex items-center gap-3 py-3">
                      <span className="w-6 text-sm text-ink-muted">{i + 1}</span>
                      <span className="min-w-0 flex-1">
                        <span className="block truncate">{p.name}</span>
                        <a href={`/en/products/${p.slug}`} target="_blank" rel="noopener noreferrer" className="block truncate text-xs text-ink-muted hover:underline" dir="ltr">
                          {p.slug}
                        </a>
                      </span>
                      <span className="font-semibold tabular-nums">{p.clicks}</span>
                    </li>
                  ))}
                </ol>
              )}
            </Card>
            <Card>
              <h3 className="text-lg font-semibold">Where on Wardrobe</h3>
              {r.pages.length === 0 ? (
                <p className="py-6 text-ink-muted">Nothing yet.</p>
              ) : (
                <ul className="mt-3 divide-y divide-line">
                  {r.pages.map((p) => (
                    <li key={p.page} className="flex items-center justify-between gap-3 py-3">
                      <span className="min-w-0 truncate">{PAGE_NAMES[p.page] ?? p.page}</span>
                      <span className="font-semibold tabular-nums">{p.clicks}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
          <p className="text-xs text-ink-muted">
            Store visits = clicks on “View at store”. Months follow Cairo time. Links to the store carry utm_source=wardrobe, so the
            brand can match these visits in its own analytics.
          </p>
        </div>
      )}
    </>
  );
}

export default function ReportsPage() {
  return (
    <Suspense fallback={<p className="py-16 text-center text-ink-muted">Loading…</p>}>
      <ReportView />
    </Suspense>
  );
}
