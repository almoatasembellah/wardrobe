"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { canEdit, useCurrentUser } from "@/components/admin/Shell";
import { Badge, Button, ErrorNote, Input, PageHeader, Pager, Select, Table } from "@/components/admin/ui";
import { adminFetch, mediaSrc, useAdmin, type Brand, type Page, type ProductRow } from "@/lib/adminApi";

function ProductsInner() {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const qs = params.toString();
  const { data, error, reload } = useAdmin<Page<ProductRow>>(`/products?page_size=50${qs ? `&${qs}` : ""}`);
  const { data: brands } = useAdmin<Page<Brand>>("/brands?page_size=200");
  const user = useCurrentUser();
  const [note, setNote] = useState<string | null>(null);
  const reviewFilter = params.get("status") === "review";

  const publishAll = async () => {
    const brandId = params.get("brand_id");
    const scope = brandId ? brands?.items.find((b) => b.id === brandId)?.name ?? "this brand" : "ALL brands";
    if (!confirm(`Publish every product waiting for review for ${scope}?`)) return;
    const r = await adminFetch<{ updated: number }>("/products/bulk-status", {
      json: { brand_id: brandId || null, from_status: "review", to_status: "active" },
    });
    setNote(`${r.updated} product(s) published.`);
    await reload();
  };

  const set = (key: string, value: string) => {
    const next = new URLSearchParams(params.toString());
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "page") next.delete("page");
    router.replace(`${pathname}?${next.toString()}`);
  };

  return (
    <>
      <PageHeader
        title="Products"
        actions={
          canEdit(user) && (
            <>
              {reviewFilter && (data?.total ?? 0) > 0 && (
                <Button variant="secondary" onClick={publishAll}>
                  Publish all {data?.total} in review
                </Button>
              )}
              <Link
                href={`/admin/products/new${params.get("brand_id") ? `?brand_id=${params.get("brand_id")}` : ""}`}
                className="bg-ink px-3 py-1.5 text-sm text-bg hover:opacity-90"
              >
                + New product
              </Link>
            </>
          )
        }
      />
      {note && <p className="mb-3 text-sm text-green-800">{note}</p>}
      <p className="mb-4 text-sm text-ink-muted">
        To pull a whole store&apos;s products from a link: <Link href="/admin/brands" className="underline">Brands</Link> →
        &quot;Import products&quot; next to the brand. Or add one product by hand with &quot;+ New product&quot;.
      </p>
      <div className="mb-4 grid gap-2 md:grid-cols-5">
        <Input
          placeholder="Search name or slug…"
          defaultValue={params.get("q") ?? ""}
          onKeyDown={(e) => e.key === "Enter" && set("q", e.currentTarget.value)}
          className="md:col-span-2"
        />
        <Select
          aria-label="Brand"
          value={params.get("brand_id") ?? ""}
          onChange={(e) => set("brand_id", e.target.value)}
          options={[["", "All brands"], ...(brands?.items.map((b) => [b.id, b.name] as [string, string]) ?? [])]}
        />
        <Select
          aria-label="Status"
          value={params.get("status") ?? ""}
          onChange={(e) => set("status", e.target.value)}
          options={[["", "Any status"], "active", "review", "unavailable", "removed"]}
        />
        <Select
          aria-label="Missing data"
          value={params.get("missing") ?? ""}
          onChange={(e) => set("missing", e.target.value)}
          options={[
            ["", "No missing-data filter"],
            ["image", "Missing image"],
            ["material", "Missing material"],
            ["category", "Missing category"],
            ["price", "Missing price"],
          ]}
        />
      </div>
      <ErrorNote error={error} />
      {data && (
        <>
          <Table head={["", "Product", "Brand", "Category", "Price", "Material", "Status", ""]}>
            {data.items.map((p) => (
              <tr key={p.id} className="hover:bg-surface/60">
                <td className="w-14 px-3 py-2">
                  {p.image_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={mediaSrc(p.image_url)} alt="" className="h-14 w-10 object-cover" />
                  ) : (
                    <div className="h-14 w-10 bg-surface" title="No image" />
                  )}
                </td>
                <td className="px-3 py-2">
                  <Link href={`/admin/products/${p.id}`} className="font-medium hover:underline">
                    {p.name}
                  </Link>
                  <p className="text-xs text-ink-muted">
                    {p.gender ?? "—"} · {p.image_count} image(s)
                  </p>
                </td>
                <td className="px-3 py-2">{p.brand.name}</td>
                <td className="px-3 py-2">{p.category_slug ?? <Badge value="missing" />}</td>
                <td className="px-3 py-2 whitespace-nowrap">
                  {p.min_price ? `${p.currency} ${Number(p.min_price).toLocaleString()}` : "—"}
                </td>
                <td className="px-3 py-2">{p.has_material ? "✓" : <span className="text-ink-muted">—</span>}</td>
                <td className="px-3 py-2">
                  <Badge value={p.status} />
                </td>
                <td className="px-3 py-2 text-end">
                  <Link href={`/admin/products/${p.id}`} className="text-xs underline">
                    Edit
                  </Link>
                </td>
              </tr>
            ))}
          </Table>
          <Pager page={data.page} total={data.total} pageSize={data.page_size} onPage={(n) => set("page", String(n))} />
        </>
      )}
    </>
  );
}

export default function ProductsPage() {
  return (
    <Suspense>
      <ProductsInner />
    </Suspense>
  );
}
