"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { Button, ErrorNote, Field, Input, PageHeader, Select, inputClass } from "@/components/admin/ui";
import { adminFetch, useAdmin, type Brand, type Category, type Page, type ProductDetail } from "@/lib/adminApi";

interface VariantDraft {
  size: string;
  color: string;
  price: string;
  original_price: string;
  availability: string;
}
const emptyVariant = (): VariantDraft => ({ size: "", color: "", price: "", original_price: "", availability: "available" });

function NewProductInner() {
  const router = useRouter();
  const params = useSearchParams();
  const { data: brands } = useAdmin<Page<Brand>>("/brands?page_size=200");
  const { data: categories } = useAdmin<Category[]>("/categories");
  const [variants, setVariants] = useState<VariantDraft[]>([emptyVariant()]);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const leaves = (categories ?? []).filter((c) => c.parent_id);
  const parents = new Map((categories ?? []).filter((c) => !c.parent_id).map((c) => [c.id, c.name_en]));
  const setVariant = (i: number, patch: Partial<VariantDraft>) =>
    setVariants((vs) => vs.map((v, j) => (j === i ? { ...v, ...patch } : v)));

  return (
    <>
      <p className="mb-2 text-sm">
        <Link href="/admin/products" className="text-ink-muted hover:underline">← Products</Link>
      </p>
      <PageHeader title="New product" />
      <p className="mb-6 text-sm text-ink-muted">
        For brands without an importable website. After saving you can upload images on the product page.
      </p>
      <form
        className="max-w-3xl space-y-6"
        onSubmit={async (e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          const val = (k: string) => {
            const v = String(f.get(k) ?? "").trim();
            return v === "" ? null : v;
          };
          setBusy(true);
          setErr(null);
          try {
            const created = await adminFetch<ProductDetail>("/products", {
              json: {
                brand_id: val("brand_id"),
                name: val("name"),
                description: val("description"),
                category_id: val("category_id"),
                gender: val("gender"),
                status: val("status"),
                store_url: val("store_url"),
                variants: variants
                  .filter((v) => v.price || v.size || v.color)
                  .map((v) => ({
                    size: v.size || null,
                    color: v.color || null,
                    price: v.price || null,
                    original_price: v.original_price || null,
                    availability: v.availability,
                  })),
              },
            });
            router.push(`/admin/products/${created.id}`);
          } catch (e2) {
            setErr(e2 instanceof Error ? e2.message : String(e2));
            setBusy(false);
          }
        }}
      >
        <div className="grid gap-4 border border-line p-5 sm:grid-cols-2">
          <Field label="Brand">
            <Select
              name="brand_id"
              required
              defaultValue={params.get("brand_id") ?? ""}
              options={[["", "— Choose brand —"], ...(brands?.items.map((b) => [b.id, b.name] as [string, string]) ?? [])]}
            />
          </Field>
          <Field label="Name">
            <Input name="name" required maxLength={300} />
          </Field>
          <Field label="Category">
            <Select
              name="category_id"
              options={[["", "— Uncategorized —"], ...leaves.map((c) => [c.id, `${parents.get(c.parent_id!) ?? ""} › ${c.name_en}`] as [string, string])]}
            />
          </Field>
          <Field label="Gender">
            <Select name="gender" options={[["", "—"], "men", "women", "kids", "unisex"]} />
          </Field>
          <Field label="Store link" hint="Where shoppers buy it — the 'View at store' button goes here.">
            <Input name="store_url" type="url" placeholder="https://" />
          </Field>
          <Field label="Status">
            <Select name="status" defaultValue="review" options={[["review", "Review (hidden)"], ["active", "Active (live on site)"]]} />
          </Field>
          <div className="sm:col-span-2">
            <Field label="Description">
              <textarea name="description" rows={4} className={inputClass} />
            </Field>
          </div>
        </div>

        <div className="space-y-2 border border-line p-5">
          <p className="text-sm uppercase tracking-wider text-ink-muted">Variants & prices</p>
          <p className="text-xs text-ink-muted">One row per size/colour. Colour accepts English or Arabic (e.g. Navy / كحلي).</p>
          {variants.map((v, i) => (
            <div key={i} className="grid grid-cols-2 gap-2 md:grid-cols-[1fr_1fr_1fr_1fr_1fr_auto]">
              <Input placeholder="Size" value={v.size} onChange={(e) => setVariant(i, { size: e.target.value })} />
              <Input placeholder="Colour" value={v.color} onChange={(e) => setVariant(i, { color: e.target.value })} />
              <Input placeholder="Price (EGP)" inputMode="decimal" value={v.price} onChange={(e) => setVariant(i, { price: e.target.value })} />
              <Input placeholder="Original price" inputMode="decimal" value={v.original_price} onChange={(e) => setVariant(i, { original_price: e.target.value })} />
              <Select value={v.availability} onChange={(e) => setVariant(i, { availability: e.target.value })} options={["available", "unavailable", "unknown"]} />
              <Button type="button" variant="secondary" disabled={variants.length === 1} onClick={() => setVariants((vs) => vs.filter((_, j) => j !== i))}>
                ✕
              </Button>
            </div>
          ))}
          <Button type="button" variant="secondary" onClick={() => setVariants((vs) => [...vs, emptyVariant()])}>
            + Add variant
          </Button>
        </div>

        <ErrorNote error={err} />
        <Button type="submit" disabled={busy} className="px-6 py-2.5">
          {busy ? "Saving…" : "Create product"}
        </Button>
      </form>
    </>
  );
}

export default function NewProductPage() {
  return (
    <Suspense>
      <NewProductInner />
    </Suspense>
  );
}
