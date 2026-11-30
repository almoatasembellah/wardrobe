"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { BrandForm } from "@/components/admin/BrandForm";
import { canEdit, useCurrentUser } from "@/components/admin/Shell";
import { Badge, Button, ErrorNote, Input, PageHeader, Pager, Select, Table, fmtDate } from "@/components/admin/ui";
import { useAdmin, type Brand, type Page } from "@/lib/adminApi";

function BrandsInner() {
  const user = useCurrentUser();
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const qs = params.toString();
  const { data, error, reload } = useAdmin<Page<Brand>>(`/brands?page_size=50${qs ? `&${qs}` : ""}`);
  const [creating, setCreating] = useState(false);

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
        title="Brands"
        actions={canEdit(user) && <Button onClick={() => setCreating((c) => !c)}>{creating ? "Cancel" : "+ New brand"}</Button>}
      />
      {creating && (
        <div className="mb-8 border border-line p-5">
          <BrandForm
            onSaved={(b) => {
              setCreating(false);
              router.push(`/admin/brands/${b.id}`);
            }}
          />
        </div>
      )}
      <div className="mb-4 grid gap-2 md:grid-cols-4">
        <Input
          placeholder="Search name…"
          defaultValue={params.get("q") ?? ""}
          onKeyDown={(e) => e.key === "Enter" && set("q", e.currentTarget.value)}
          className="md:col-span-2"
        />
        <Select
          aria-label="Status"
          value={params.get("status") ?? ""}
          onChange={(e) => set("status", e.target.value)}
          options={[["", "Any status"], "pending", "verified", "active", "inactive"]}
        />
        <Input
          placeholder="Country (EG)"
          maxLength={2}
          defaultValue={params.get("country") ?? ""}
          onKeyDown={(e) => e.key === "Enter" && set("country", e.currentTarget.value.toUpperCase())}
        />
      </div>
      <ErrorNote error={error} />
      {data && (
        <>
          <Table head={["Brand", "Country", "Products", "Website", "Status", "Added", ""]}>
            {data.items.map((b) => (
              <tr key={b.id} className="hover:bg-surface/60">
                <td className="px-3 py-2">
                  <Link href={`/admin/brands/${b.id}`} className="font-medium hover:underline">
                    {b.name}
                  </Link>
                  {b.name_ar && <span className="ms-2 text-ink-muted">{b.name_ar}</span>}
                </td>
                <td className="px-3 py-2">{b.country_of_origin ?? "—"}</td>
                <td className="px-3 py-2">
                  <Link href={`/admin/products?brand_id=${b.id}`} className="underline">
                    {b.product_count}
                  </Link>
                </td>
                <td className="max-w-48 truncate px-3 py-2">
                  {b.website_url ? (
                    <a href={b.website_url} target="_blank" rel="noopener noreferrer" className="underline">
                      {b.website_url.replace(/^https?:\/\//, "")}
                    </a>
                  ) : (
                    "—"
                  )}
                </td>
                <td className="px-3 py-2">
                  <Badge value={b.status} />
                </td>
                <td className="px-3 py-2 text-xs text-ink-muted">{fmtDate(b.created_at)}</td>
                <td className="px-3 py-2 text-end">
                  <span className="flex justify-end gap-3 whitespace-nowrap">
                    <Link href={`/admin/brands/${b.id}#import`} className="bg-ink px-2 py-1 text-xs text-bg hover:opacity-90">
                      Import products
                    </Link>
                    <Link href={`/admin/brands/${b.id}`} className="py-1 text-xs underline">
                      Edit
                    </Link>
                  </span>
                </td>
              </tr>
            ))}
          </Table>
          <Pager page={data.page} total={data.total} pageSize={data.page_size} onPage={(n) => set("page", String(n))} />
        </>
      )}
      <button className="mt-2 text-xs text-ink-muted underline" onClick={reload}>
        Refresh
      </button>
    </>
  );
}

export default function BrandsPage() {
  return (
    <Suspense>
      <BrandsInner />
    </Suspense>
  );
}
