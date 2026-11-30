"use client";

import Link from "next/link";
import { useState } from "react";

import { JobSummary, isRunning, usePoll } from "@/components/admin/JobStatus";
import { Badge, Button, ErrorNote, Field, Input, Select, fmtDate } from "@/components/admin/ui";
import { adminFetch, useAdmin, type BrandSource, type DetectResult } from "@/lib/adminApi";

const PERMISSIONS: [string, string][] = [
  ["unknown", "Not assessed yet — collection blocked"],
  ["public_web", "TEMPORARY — public pages only, no agreement with the brand yet"],
  ["public_structured_data", "Public product data (Shopify JSON / schema.org), terms checked"],
  ["permitted_html", "HTML extraction allowed by the site's terms"],
  ["authorized_feed", "The brand gave us a product feed"],
  ["authorized_api", "The brand gave us API access"],
  ["denied", "Brand or terms forbid collection"],
];
const ADAPTER_LABELS: Record<string, string> = {
  shopify: "Shopify",
  woocommerce: "WooCommerce",
  structured_data: "schema.org pages",
  html: "page tags",
  rendered: "page reader (browser)",
  manual_import: "CSV",
};
const COLLECTING = new Set(["public_web", "public_structured_data", "permitted_html", "authorized_feed", "authorized_api"]);
const IMAGE_USAGE: [string, string][] = [
  ["link_only", "Link only — show from the store, don't process (default)"],
  ["brand_granted", "Brand allows us to use images (indexed for photo search)"],
  ["brand_feed", "Images come from the brand's feed (indexed for photo search)"],
];

function AddSource({ brandId, onAdded }: { brandId: string; onAdded: () => void }) {
  const [url, setUrl] = useState("");
  const [detect, setDetect] = useState<DetectResult | null>(null);
  const [permission, setPermission] = useState("public_structured_data");
  const [imageUsage, setImageUsage] = useState("link_only");
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const runDetect = async () => {
    setBusy(true);
    setErr(null);
    setDetect(null);
    try {
      setDetect(await adminFetch<DetectResult>("/sources/detect", { json: { url } }));
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const save = async () => {
    if (!detect) return;
    setBusy(true);
    setErr(null);
    try {
      await adminFetch(`/brands/${brandId}/sources`, {
        json: {
          source_url: detect.origin,
          platform: detect.platform === "unknown" ? null : detect.platform,
          adapter: detect.adapter,
          collection_permission: permission,
          image_usage_basis: permission === "public_web" ? "link_only" : imageUsage,
          permission_confirmed: confirmed,
        },
      });
      setUrl("");
      setDetect(null);
      setConfirmed(false);
      onAdded();
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4 border border-dashed border-line p-4">
      <p className="text-sm font-medium">Add the brand&apos;s store website</p>
      <div className="flex gap-2">
        <Input value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://brand-store.com" />
        <Button variant="secondary" disabled={busy || url.trim().length < 4} onClick={runDetect} className="shrink-0">
          {busy && !detect ? "Checking…" : "Detect"}
        </Button>
      </div>

      {detect && (
        <div className="space-y-4">
          <div className="bg-surface p-3 text-sm">
            <p>
              <span className="text-ink-muted">Site:</span> {detect.origin} ·{" "}
              <span className="text-ink-muted">Platform:</span> {detect.platform} ·{" "}
              <span className="text-ink-muted">robots.txt:</span>{" "}
              {detect.robots_allowed === false ? <span className="text-sale">disallows crawling</span> : "allows"}
            </p>
            <ul className="mt-1 list-disc ps-5 text-xs text-ink-muted">
              {detect.notes.map((n) => (
                <li key={n}>{n}</li>
              ))}
            </ul>
            {!detect.adapter && (
              <p className="mt-2 text-xs text-sale">
                Wardrobe can&apos;t import this site automatically. Add its products by hand, or ask the brand for a feed.
              </p>
            )}
          </div>

          {detect.adapter && (
            <>
              <Field label="Collection permission">
                <Select value={permission} onChange={(e) => setPermission(e.target.value)} options={PERMISSIONS} />
              </Field>
              {permission === "public_web" ? (
                <div className="border border-amber-300 bg-amber-50 p-3 text-xs leading-relaxed">
                  <p className="font-medium">Temporary mode, until the brand agrees. Wardrobe will:</p>
                  <ul className="mt-1 list-disc ps-5">
                    <li>read only public product pages and stop wherever robots.txt says no;</li>
                    <li>go slowly (one page every 3 seconds) and identify itself honestly;</li>
                    <li>keep every product in <b>review</b> until you publish it;</li>
                    <li>show images by linking to the store only (not used for photo search).</li>
                  </ul>
                  <p className="mt-1">It never bypasses logins, CAPTCHAs or blocks. Ask the brand for permission, and remove their data if they request it.</p>
                </div>
              ) : (
                <Field label="Image usage basis" hint="Controls whether imported photos may be processed for photo search.">
                  <Select value={imageUsage} onChange={(e) => setImageUsage(e.target.value)} options={IMAGE_USAGE} />
                </Field>
              )}
              {COLLECTING.has(permission) && (
                <label className="flex items-start gap-2 text-sm">
                  <input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} className="mt-1" />
                  <span>
                    {permission === "public_web"
                      ? "I understand this collects public product pages without the brand's agreement, under the limits above, and that it's temporary. My name is recorded with this confirmation."
                      : "I checked this site's terms of use and robots.txt (or have the brand's written OK), and they allow collecting product information. My name is recorded with this confirmation."}
                  </span>
                </label>
              )}
              <Button disabled={busy || (COLLECTING.has(permission) && !confirmed)} onClick={save}>
                Save source
              </Button>
            </>
          )}
        </div>
      )}
      <ErrorNote error={err} />
    </div>
  );
}

function SourceCard({ src, onChange, canEdit }: { src: BrandSource; onChange: () => void; canEdit: boolean }) {
  const [maxProducts, setMaxProducts] = useState("200");
  const [publish, setPublish] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const job = src.last_job;
  const allowed = COLLECTING.has(src.collection_permission) && !!src.adapter && src.is_active;

  const start = async () => {
    setErr(null);
    try {
      await adminFetch(`/sources/${src.id}/import`, {
        json: { max_products: Number(maxProducts) || 200, publish },
      });
      onChange();
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <div className="space-y-3 border border-line p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <a href={src.source_url} target="_blank" rel="noopener noreferrer" className="font-medium underline">
          {src.source_url}
        </a>
        <div className="flex flex-wrap gap-1">
          <Badge value={src.platform ?? "unknown platform"} />
          {src.adapter && <Badge value={`via ${ADAPTER_LABELS[src.adapter] ?? src.adapter.replace("_", " ")}`} />}
          {src.collection_permission === "public_web" ? (
            <Badge value="pending" />
          ) : (
            <Badge value={COLLECTING.has(src.collection_permission) ? "verified" : src.collection_permission} />
          )}
          {!src.is_active && <Badge value="inactive" />}
        </div>
      </div>
      <p className="text-xs text-ink-muted">
        Permission: {src.collection_permission} · Images: {src.image_usage_basis} · Last checked {fmtDate(src.last_checked_at)}
      </p>
      {src.notes && <p className="text-xs text-ink-muted">{src.notes}</p>}

      {job && <JobSummary job={job} />}
      {job && job.status !== "running" && (job.stats?.created as number) > 0 && (
        <Link href={`/admin/products?brand_id=${src.brand_id}&status=review`} className="inline-block text-sm underline">
          Review the imported products →
        </Link>
      )}

      {canEdit && (
        <div className="flex flex-wrap items-end gap-3 border-t border-line pt-3">
          <Field label="Max products">
            <Input value={maxProducts} onChange={(e) => setMaxProducts(e.target.value)} inputMode="numeric" className="w-24" />
          </Field>
          <label className="flex items-center gap-2 pb-2 text-sm">
            <input type="checkbox" checked={publish} onChange={(e) => setPublish(e.target.checked)} />
            Publish immediately (skip review)
          </label>
          <Button disabled={!allowed || isRunning(job)} onClick={start}>
            {isRunning(job) ? "Importing…" : job ? "Import again" : "Import products"}
          </Button>
          {!allowed && (
            <span className="pb-2 text-xs text-sale">
              {src.adapter ? "Set a collection permission first." : "This site can't be imported automatically."}
            </span>
          )}
        </div>
      )}
      <ErrorNote error={err} />
    </div>
  );
}

export function BrandSources({ brandId, canEdit }: { brandId: string; canEdit: boolean }) {
  const { data, error, reload } = useAdmin<BrandSource[]>(`/brands/${brandId}/sources`);
  // Website/API sources get import cards; the CSV "feed" source has its own upload panel.
  const sources = (data ?? []).filter((s) => s.source_type !== "manual" && s.source_type !== "feed");
  const feed = (data ?? []).find((s) => s.source_type === "feed");
  usePoll((data ?? []).some((s) => isRunning(s.last_job)), reload);

  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-sm uppercase tracking-wider text-ink-muted">Sources & product import</h2>
        <p className="text-xs text-ink-muted">
          Add the brand&apos;s store link and Wardrobe pulls its products, prices, sizes, colours, descriptions, categories and
          images. Re-importing updates prices and availability without creating duplicates; your manual edits are kept.
        </p>
      </div>
      <ErrorNote error={error} />
      {sources.map((s) => (
        <SourceCard key={s.id} src={s} onChange={reload} canEdit={canEdit} />
      ))}
      {canEdit && <AddSource brandId={brandId} onAdded={reload} />}
      <CsvUpload brandId={brandId} feed={feed} canEdit={canEdit} onDone={reload} />
    </section>
  );
}

function CsvUpload({
  brandId,
  feed,
  canEdit,
  onDone,
}: {
  brandId: string;
  feed: BrandSource | undefined;
  canEdit: boolean;
  onDone: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  return (
    <div className="space-y-3 border border-dashed border-line p-4">
      <p className="text-sm font-medium">Brand sent you a product sheet? Upload it (CSV)</p>
      <p className="text-xs text-ink-muted">
        One row per size/colour. Rows with the same <code>external_id</code> become one product. In Excel use
        &quot;Save As → CSV UTF-8&quot; so Arabic text is kept.{" "}
        {/* A file download from the API proxy, not a Next.js page. */}
        <a href="/api/v1/admin/csv-template" download className="underline">
          Download the template
        </a>
      </p>
      {feed?.last_job && <JobSummary job={feed.last_job} />}
      {canEdit && (
        <form
          className="flex flex-wrap items-center gap-3"
          onSubmit={async (e) => {
            e.preventDefault();
            const form = new FormData(e.currentTarget);
            const target = e.currentTarget;
            setBusy(true);
            setErr(null);
            try {
              await adminFetch(`/brands/${brandId}/import-csv`, { form });
              target.reset();
              onDone();
            } catch (e2) {
              setErr(e2 instanceof Error ? e2.message : String(e2));
            } finally {
              setBusy(false);
            }
          }}
        >
          <Input name="file" type="file" accept=".csv,text/csv" required aria-label="Products CSV file" className="max-w-xs" />
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" name="publish" value="true" /> Publish immediately
          </label>
          <Button type="submit" variant="secondary" disabled={busy || isRunning(feed?.last_job)}>
            {busy ? "Uploading…" : "Upload & import"}
          </Button>
        </form>
      )}
      <ErrorNote error={err} />
    </div>
  );
}
