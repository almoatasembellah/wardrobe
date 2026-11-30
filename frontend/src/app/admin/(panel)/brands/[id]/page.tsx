"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { use, useState } from "react";

import { BrandForm } from "@/components/admin/BrandForm";
import { BrandLogo } from "@/components/admin/BrandLogo";
import { BrandOrders } from "@/components/admin/BrandOrders";
import { BrandPartnership } from "@/components/admin/BrandPartnership";
import { SizeCharts } from "@/components/admin/SizeCharts";
import { BrandSources } from "@/components/admin/BrandSources";
import { canEdit, useCurrentUser } from "@/components/admin/Shell";
import { Badge, Button, ConfirmDialog, ErrorNote, PageHeader } from "@/components/admin/ui";
import { adminFetch, useAdmin, type Brand } from "@/lib/adminApi";

interface DeletePreview {
  brand: string;
  total: number;
  active: number;
  review: number;
  unavailable: number;
  removed: number;
  sources: number;
  brand_is_live: boolean;
}

export default function BrandEditor({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const router = useRouter();
  const user = useCurrentUser();
  const { data: brand, error, setData } = useAdmin<Brand>(`/brands/${id}`);
  const [msg, setMsg] = useState<string | null>(null);

  const [preview, setPreview] = useState<DeletePreview | null>(null);
  const [deleting, setDeleting] = useState(false);

  if (!brand) return <ErrorNote error={error} />;

  const setStatus = async (status: string) => {
    setData(await adminFetch<Brand>(`/brands/${id}`, { method: "PATCH", json: { status } }));
    setMsg(`Status set to ${status}`);
  };

  return (
    <>
      <p className="mb-2 text-sm">
        <Link href="/admin/brands" className="text-ink-muted hover:underline">
          ← Brands
        </Link>
      </p>
      <PageHeader
        title={brand.name}
        actions={
          <>
            <Badge value={brand.status} />
            <Link href={`/admin/products?brand_id=${brand.id}`} className="px-3 py-1.5 text-sm underline">
              {brand.product_count} products
            </Link>
            {brand.status === "active" && (
              <a href={`/ar/products?brand=${brand.slug}`} target="_blank" rel="noopener" className="px-3 py-1.5 text-sm underline">
                View on site ↗
              </a>
            )}
            {canEdit(user) && !brand.deleted_at && (
              <>
                {brand.status === "pending" && <Button variant="secondary" onClick={() => setStatus("verified")}>Mark verified</Button>}
                {brand.status !== "active" && <Button onClick={() => setStatus("active")}>Activate</Button>}
                {brand.status === "active" && <Button variant="secondary" onClick={() => setStatus("inactive")}>Deactivate</Button>}
                <Button
                  variant="danger"
                  onClick={async () => {
                    try {
                      setPreview(await adminFetch<DeletePreview>(`/brands/${id}/delete-preview`));
                    } catch (e) {
                      setMsg(e instanceof Error ? e.message : String(e));
                    }
                  }}
                >
                  Delete brand
                </Button>
              </>
            )}
          </>
        }
      />
      {preview && (
        <ConfirmDialog
          title={`Delete ${preview.brand}?`}
          confirmLabel={preview.total ? `Delete brand and ${preview.total} products` : "Delete brand"}
          confirmText={preview.active > 0 ? preview.brand : undefined}
          busy={deleting}
          onCancel={() => setPreview(null)}
          onConfirm={async () => {
            setDeleting(true);
            try {
              await adminFetch(`/brands/${id}`, { method: "DELETE" });
              router.push("/admin/brands");
            } catch (e) {
              setMsg(e instanceof Error ? e.message : String(e));
              setDeleting(false);
              setPreview(null);
            }
          }}
        >
          <p>
            This also removes <b>all {preview.total} products</b> of this brand from Wardrobe
            {preview.sources ? ` and stops its ${preview.sources} collection source(s)` : ""}. Rows and price history are
            kept for the record, but nothing comes back on its own.
          </p>
          {preview.active > 0 ? (
            <p className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-amber-900">
              <b>{preview.active} of them are live on the site right now</b> and will disappear for shoppers immediately.
            </p>
          ) : (
            <p className="text-ink-muted">None of its products are live on the site.</p>
          )}
          <ul className="grid grid-cols-3 gap-2 text-center text-sm">
            <li className="rounded-xl bg-bg p-3"><b className="block text-lg">{preview.active}</b>live</li>
            <li className="rounded-xl bg-bg p-3"><b className="block text-lg">{preview.review}</b>in review</li>
            <li className="rounded-xl bg-bg p-3"><b className="block text-lg">{preview.unavailable + preview.removed}</b>other</li>
          </ul>
        </ConfirmDialog>
      )}
      {brand.deleted_at && <ErrorNote error="This brand was deleted. It's kept for history and hidden from the site." />}
      {msg && <p className="mb-4 text-sm text-green-800">{msg}</p>}

      {/* Import first: it's the main thing staff come here to do. */}
      {!brand.deleted_at && (
        <div id="import" className="admin-card mb-8 scroll-mt-6 !border-2 !border-ink p-5">
          <BrandSources brandId={brand.id} canEdit={canEdit(user)} />
        </div>
      )}

      {!brand.deleted_at && (
        <BrandLogo brand={brand} canEdit={canEdit(user)} onChanged={(logo_url) => setData({ ...brand, logo_url })} />
      )}
      {!brand.deleted_at && (
        <>
          <BrandPartnership brand={brand} onSaved={setData} canEdit={canEdit(user)} isAdmin={user?.role === "admin"} />
          <BrandOrders brand={brand} onSaved={setData} canEdit={canEdit(user)} isAdmin={user?.role === "admin"} />
        </>
      )}
      {!brand.deleted_at && (
        <SizeCharts brandId={brand.id} canEdit={canEdit(user)} />
      )}

      <details className="admin-card overflow-hidden" open={!canEdit(user)}>
        <summary className="cursor-pointer px-5 py-4 text-sm uppercase tracking-wider text-ink-muted hover:text-ink">
          Brand details (name, website, logo, description) — click to edit
        </summary>
        <div className="border-t border-line p-5">
          {canEdit(user) ? (
            <BrandForm
              key={brand.status}
              brand={brand}
              onSaved={(b) => {
                setData(b);
                setMsg("Saved");
              }}
            />
          ) : (
            <pre className="text-sm">{JSON.stringify(brand, null, 2)}</pre>
          )}
        </div>
      </details>
    </>
  );
}
