"use client";

import Link from "next/link";
import { useState } from "react";

import { canEdit, useCurrentUser } from "@/components/admin/Shell";
import { Button, ErrorNote, PageHeader, fmtDate } from "@/components/admin/ui";
import { adminFetch, useAdmin } from "@/lib/adminApi";

interface Overview {
  brands: Record<string, number>;
  products: Record<string, number>;
  open_reviews: number;
  new_requests?: number;
  new_orders?: number;
  stale_prices: number;
  products_without_image: number;
  images: { total: number; embedded: number };
  clicks_7d: number;
  collection: { success_rate: number | null; last_successful_sync: string | null; jobs: Record<string, number> };
  vision: {
    model: string;
    loaded: boolean;
    running: boolean;
    finished_at: string | null;
    last_result: Record<string, unknown> | null;
  };
}

const sum = (o: Record<string, number>) => Object.values(o).reduce((a, b) => a + b, 0);

function Stat({ label, value, href, tone }: { label: string; value: string | number; href?: string; tone?: "warn" }) {
  const body = (
    <div
      className={`admin-card h-full p-5 ${tone === "warn" && value ? "!border-amber-200 !bg-amber-50/70" : ""} ${href ? "admin-lift" : ""}`}
    >
      <p className="text-[13px] text-ink-muted">{label}</p>
      <p className="mt-2 text-3xl font-semibold tracking-tight tabular-nums">{value}</p>
    </div>
  );
  return href ? (
    <Link href={href} className="block">
      {body}
    </Link>
  ) : (
    body
  );
}

export default function OverviewPage() {
  const user = useCurrentUser();
  const { data, error, reload } = useAdmin<Overview>("/overview");
  const [msg, setMsg] = useState<string | null>(null);

  if (!data) return <ErrorNote error={error} />;
  const pendingEmbeds = data.images.total - data.images.embedded;

  return (
    <>
      <PageHeader title="Overview" subtitle="What needs attention today, at a glance." actions={<Button variant="secondary" onClick={reload}>Refresh</Button>} />
      <ErrorNote error={error} />

      <section className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="New orders" value={data.new_orders ?? 0} href="/admin/orders?status=placed" />
        <Stat label="Brands (all)" value={sum(data.brands)} href="/admin/brands" />
        <Stat label="Active brands" value={data.brands.active ?? 0} href="/admin/brands?status=active" />
        <Stat label="Products (all)" value={sum(data.products)} href="/admin/products" />
        <Stat label="Active products" value={data.products.active ?? 0} href="/admin/products?status=active" />
        <Stat label="Waiting for review" value={data.products.review ?? 0} href="/admin/products?status=review" tone="warn" />
        <Stat label="New requests" value={data.new_requests ?? 0} href="/admin/requests" />
        <Stat label="Open quality issues" value={data.open_reviews} href="/admin/quality" tone="warn" />
        <Stat label="Stale / unchecked prices" value={data.stale_prices} tone="warn" />
        <Stat label="Products without image" value={data.products_without_image} href="/admin/products?missing=image" tone="warn" />
        <Stat label="Store clicks (7 days)" value={data.clicks_7d} />
        <Stat
          label="Collection success"
          value={data.collection.success_rate === null ? "—" : `${Math.round(data.collection.success_rate * 100)}%`}
          href="/admin/crawl-jobs"
        />
        <Stat label="Last successful sync" value={fmtDate(data.collection.last_successful_sync)} />
        <Stat label="Images indexed for photo search" value={`${data.images.embedded} / ${data.images.total}`} />
      </section>

      <section className="admin-card mt-8 p-6">
        <h2 className="mb-2 text-sm uppercase tracking-wider text-ink-muted">Search by photo index</h2>
        <p className="text-sm">
          Model <code className="bg-surface px-1">{data.vision.model}</code> —{" "}
          {data.vision.loaded ? "loaded" : "not loaded (install the vision extra or check API logs)"}.
        </p>
        <p className="mt-1 text-sm text-ink-muted">
          {pendingEmbeds > 0
            ? `${pendingEmbeds} image(s) not indexed (only photos of live products are indexed).`
            : "All images with a usage basis are indexed."}
          {data.vision.finished_at && ` Last run ${fmtDate(data.vision.finished_at)}.`}{" "}
          <Link href="/admin/photo-search" className="underline">Open Photo search settings</Link>
        </p>
        {canEdit(user) && (
          <Button
            className="mt-3"
            disabled={data.vision.running || !data.vision.loaded}
            onClick={async () => {
              try {
                await adminFetch("/vision/reindex", { method: "POST" });
                setMsg("Re-index started — refresh in a few seconds.");
                setTimeout(reload, 4000);
              } catch (e) {
                setMsg(e instanceof Error ? e.message : String(e));
              }
            }}
          >
            {data.vision.running ? "Indexing…" : "Re-index images"}
          </Button>
        )}
        {msg && <p className="mt-2 text-sm">{msg}</p>}
      </section>
    </>
  );
}
