"use client";

import Link from "next/link";
import { useState } from "react";

import { canEdit, useCurrentUser } from "@/components/admin/Shell";
import { SortList } from "@/components/admin/SortList";
import { Button, Card, ErrorNote, PageHeader, Select } from "@/components/admin/ui";
import { adminFetch, useAdmin } from "@/lib/adminApi";

const SECTION_LABEL: Record<string, { name: string; hint: string }> = {
  new_arrivals: { name: "New arrivals", hint: "The newest products, automatically." },
  featured_products: { name: "Featured products", hint: "The products you pick below, in your order." },
  on_sale: { name: "On sale", hint: "Every discounted product; pin the ones to show first in Product order." },
  about: { name: "About Wardrobe", hint: "Short intro with photos." },
  band: { name: "Search · Compare · Buy", hint: "The coloured band." },
  featured_brands: { name: "Featured brands", hint: "Brand cards (your picks, or the brands with most products)." },
  categories: { name: "Categories", hint: "Top-level categories, in the order set below." },
  stats: { name: "Numbers", hint: "Products, brands, categories, discounts." },
};

interface FeaturedProduct {
  id: string;
  name: string;
  brand: string;
  image?: string | null;
  visible: boolean;
  status: string;
}

interface Layout {
  sections: { key: string; visible: boolean }[];
  featured_products: FeaturedProduct[];
  featured_brand_ids: string[];
  brands: { id: string; name: string; status: string; visible: boolean }[];
  categories: { id: string; name_en: string; name_ar: string; is_active: boolean }[];
  limits: { products: number; brands: number };
}

interface Draft {
  sections: Layout["sections"];
  brandIds: string[];
  categoryIds: string[];
}

const toDraft = (l: Layout): Draft => ({
  sections: l.sections,
  brandIds: l.featured_brand_ids,
  categoryIds: l.categories.map((c) => c.id),
});

export default function HomePageAdmin() {
  const user = useCurrentUser();
  const editable = canEdit(user);
  const { data, error, reload } = useAdmin<Layout>("/home-layout");
  const [msg, setMsg] = useState<string | null>(null);
  if (error) return <ErrorNote error={error} />;
  if (!data) return <p className="text-ink-muted">Loading…</p>;
  return <Editor key={JSON.stringify(toDraft(data))} layout={data} editable={editable} reload={reload} msg={msg} setMsg={setMsg} />;
}

function Editor({
  layout,
  editable,
  reload,
  msg,
  setMsg,
}: {
  layout: Layout;
  editable: boolean;
  reload: () => void;
  msg: string | null;
  setMsg: (m: string | null) => void;
}) {
  const [d, setD] = useState<Draft>(() => toDraft(layout));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const dirty = JSON.stringify(d) !== JSON.stringify(toDraft(layout));
  const brandName = new Map(layout.brands.map((b) => [b.id, b]));
  const catName = new Map(layout.categories.map((c) => [c.id, c]));

  const save = async () => {
    setSaving(true);
    setError(null);
    try {
      await adminFetch("/home-layout", {
        method: "PUT",
        json: {
          sections: d.sections,
          featured_brand_ids: d.brandIds,
          category_ids: d.categoryIds,
        },
      });
      setMsg("Saved. The site shows the new order now.");
      reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Home page"
        subtitle="Choose what shoppers see on the home page, and in what order."
        actions={
          <a href="/ar" target="_blank" rel="noopener" className="text-sm underline">
            Open the site ↗
          </a>
        }
      />

      <div className="grid gap-6 xl:grid-cols-2">
        <Card>
          <h2 className="text-lg font-semibold">Sections</h2>
          <p className="mb-4 mt-1 text-sm text-ink-muted">Drag (or use the arrows) to change the order. Switch a section off to hide it.</p>
          <div className="mb-2 flex items-center gap-3 rounded-2xl border border-dashed border-line px-3 py-2.5 text-sm text-ink-muted">
            <span className="w-6 text-center">★</span> Top picture + search (always first)
          </div>
          <SortList
            items={d.sections}
            keyOf={(s) => s.key}
            disabled={!editable}
            onChange={(sections) => setD({ ...d, sections })}
            render={(s) => (
              <div className="flex flex-wrap items-center gap-3">
                <div className="min-w-0 flex-1">
                  <p className={`font-medium ${s.visible ? "" : "text-ink-muted line-through"}`}>{SECTION_LABEL[s.key]?.name ?? s.key}</p>
                  <p className="text-sm text-ink-muted">{SECTION_LABEL[s.key]?.hint}</p>
                </div>
                <label className="flex min-h-10 cursor-pointer items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    disabled={!editable}
                    checked={s.visible}
                    onChange={(e) => setD({ ...d, sections: d.sections.map((x) => (x.key === s.key ? { ...x, visible: e.target.checked } : x)) })}
                    className="size-5 accent-[var(--accent)]"
                  />
                  Shown
                </label>
              </div>
            )}
          />
        </Card>

        <Card>
          <h2 className="text-lg font-semibold">Products in each section</h2>
          <p className="mb-4 mt-1 text-sm text-ink-muted">
            Which products show first in Featured products, New arrivals, every category and every brand is set in <b>Product order</b>.
          </p>
          <div className="flex flex-wrap gap-2">
            <Link href="/admin/product-order?key=featured" className="inline-flex min-h-10 items-center rounded-full bg-ink px-4 text-sm font-medium text-white">
              Featured products ({layout.featured_products.length} picked) →
            </Link>
            <Link href="/admin/product-order?key=new_arrivals" className="inline-flex min-h-10 items-center rounded-full border border-line px-4 text-sm font-medium">
              New arrivals →
            </Link>
            <Link href="/admin/product-order" className="inline-flex min-h-10 items-center rounded-full border border-line px-4 text-sm font-medium">
              Categories &amp; brands →
            </Link>
          </div>
        </Card>

        <Card>
          <h2 className="text-lg font-semibold">Featured brands</h2>
          <p className="mb-4 mt-1 text-sm text-ink-muted">
            Up to {layout.limits.brands} brands, in this order. With none picked, the 4 brands with the most products show.
          </p>
          {editable && (
            <div className="mb-4">
              <Select
                value=""
                aria-label="Add a brand"
                disabled={d.brandIds.length >= layout.limits.brands}
                onChange={(e) => e.target.value && setD({ ...d, brandIds: [...d.brandIds, e.target.value] })}
                options={[
                  ["", d.brandIds.length >= layout.limits.brands ? "The list is full" : "+ Add a brand…"],
                  ...layout.brands.filter((b) => !d.brandIds.includes(b.id)).map((b) => [b.id, `${b.name}${b.visible ? "" : ` (${b.status})`}`] as [string, string]),
                ]}
              />
            </div>
          )}
          {d.brandIds.length === 0 ? (
            <p className="rounded-2xl bg-bg px-4 py-6 text-center text-sm text-ink-muted">No brands picked — automatic.</p>
          ) : (
            <SortList
              items={d.brandIds}
              keyOf={(id) => id}
              disabled={!editable}
              onChange={(brandIds) => setD({ ...d, brandIds })}
              render={(id) => {
                const b = brandName.get(id);
                return (
                  <div className="flex items-center gap-3">
                    <p className="min-w-0 flex-1 truncate font-medium">
                      {b?.name ?? "Deleted brand"}
                      {b && !b.visible && <span className="ms-2 text-sm font-normal text-sale">· hidden ({b.status})</span>}
                    </p>
                    {editable && (
                      <button type="button" className="text-sm text-ink-muted underline" onClick={() => setD({ ...d, brandIds: d.brandIds.filter((x) => x !== id) })}>
                        Remove
                      </button>
                    )}
                  </div>
                );
              }}
            />
          )}
        </Card>

        <Card>
          <h2 className="text-lg font-semibold">Category order</h2>
          <p className="mb-4 mt-1 text-sm text-ink-muted">The order of top-level categories on the home page and in the site&apos;s filters.</p>
          <SortList
            items={d.categoryIds}
            keyOf={(id) => id}
            disabled={!editable}
            onChange={(categoryIds) => setD({ ...d, categoryIds })}
            render={(id) => {
              const c = catName.get(id);
              return (
                <p className="truncate">
                  <span className="font-medium">{c?.name_en}</span> <span className="text-ink-muted">· {c?.name_ar}</span>
                  {c && !c.is_active && <span className="ms-2 text-sm text-sale">· inactive</span>}
                </p>
              );
            }}
          />
        </Card>
      </div>

      {editable && (
        <div className="sticky bottom-4 z-10 mt-6 flex flex-wrap items-center justify-end gap-3 rounded-full border border-line bg-card/95 px-4 py-3 shadow-lg backdrop-blur">
          <ErrorNote error={error} />
          {msg && !dirty && <span className="text-sm text-ink-muted">{msg}</span>}
          {dirty && <span className="text-sm text-ink-muted">You have unsaved changes.</span>}
          <Button variant="secondary" disabled={!dirty || saving} onClick={() => setD(toDraft(layout))}>
            Undo changes
          </Button>
          <Button variant="accent" disabled={!dirty || saving} onClick={save}>
            {saving ? "Saving…" : "Save home page"}
          </Button>
        </div>
      )}
    </>
  );
}
