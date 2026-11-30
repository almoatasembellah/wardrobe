"use client";

import Link from "next/link";
import { use, useState } from "react";

import { canEdit, useCurrentUser } from "@/components/admin/Shell";
import { Badge, Button, ErrorNote, Field, Input, PageHeader, Select, Table, fmtDate, inputClass } from "@/components/admin/ui";
import { adminFetch, mediaSrc, useAdmin, type Category, type ProductDetail, type Variant } from "@/lib/adminApi";

const MATERIALS = [
  "cotton", "linen", "denim", "polyester", "viscose", "wool", "silk", "leather", "faux_leather",
  "suede", "nylon", "spandex", "canvas", "stainless_steel", "sterling_silver", "gold",
];
const USAGE = ["brand_granted", "brand_feed", "link_only", "unknown", "denied"];

function VariantRow({ v, editable, onSaved }: { v: Variant; editable: boolean; onSaved: () => void }) {
  const [price, setPrice] = useState(v.price ?? "");
  const [original, setOriginal] = useState(v.original_price ?? "");
  const [availability, setAvailability] = useState(v.availability);
  const [err, setErr] = useState<string | null>(null);
  const dirty = price !== (v.price ?? "") || original !== (v.original_price ?? "") || availability !== v.availability;
  return (
    <tr>
      <td className="px-3 py-2">{[v.size, v.color_name ?? v.raw_color].filter(Boolean).join(" · ") || "—"}</td>
      <td className="px-3 py-2">
        <Input value={price} onChange={(e) => setPrice(e.target.value)} disabled={!editable} inputMode="decimal" className="w-28" />
      </td>
      <td className="px-3 py-2">
        <Input value={original} onChange={(e) => setOriginal(e.target.value)} disabled={!editable} inputMode="decimal" placeholder="—" className="w-28" />
      </td>
      <td className="px-3 py-2">
        <Select value={availability} onChange={(e) => setAvailability(e.target.value)} disabled={!editable} options={["available", "unavailable", "unknown"]} />
      </td>
      <td className="px-3 py-2 text-xs text-ink-muted">{fmtDate(v.last_checked_at)}</td>
      <td className="px-3 py-2">
        {editable && (
          <Button
            variant="secondary"
            disabled={!dirty}
            onClick={async () => {
              setErr(null);
              try {
                await adminFetch(`/variants/${v.id}`, {
                  method: "PATCH",
                  json: {
                    price: price === "" ? null : price,
                    ...(original === "" ? { clear_original_price: true } : { original_price: original }),
                    availability,
                  },
                });
                onSaved();
              } catch (e) {
                setErr(e instanceof Error ? e.message : String(e));
              }
            }}
          >
            Save
          </Button>
        )}
        {err && <p className="mt-1 max-w-48 text-xs text-sale">{err}</p>}
      </td>
    </tr>
  );
}

export default function ProductEditor({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const user = useCurrentUser();
  const editable = canEdit(user);
  const { data: p, error, reload, setData } = useAdmin<ProductDetail>(`/products/${id}`);
  const { data: categories } = useAdmin<Category[]>("/categories");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  if (!p) return <ErrorNote error={error} />;

  const act = async (fn: () => Promise<unknown>, okText: string) => {
    setBusy(true);
    setMsg(null);
    try {
      await fn();
      setMsg({ ok: true, text: okText });
      await reload();
    } catch (e) {
      setMsg({ ok: false, text: e instanceof Error ? e.message : String(e) });
    } finally {
      setBusy(false);
    }
  };
  const patch = (json: Record<string, unknown>, okText = "Saved") =>
    act(async () => setData(await adminFetch<ProductDetail>(`/products/${id}`, { method: "PATCH", json })), okText);

  const leaves = (categories ?? []).filter((c) => c.parent_id);
  const parents = new Map((categories ?? []).filter((c) => !c.parent_id).map((c) => [c.id, c.name_en]));

  return (
    <>
      <p className="mb-2 text-sm">
        <Link href="/admin/products" className="text-ink-muted hover:underline">
          ← Products
        </Link>
      </p>
      <PageHeader
        title={p.name}
        actions={
          <>
            <Badge value={p.status} />
            <a href={`/ar/products/${p.slug}`} target="_blank" rel="noopener" className="px-3 py-1.5 text-sm underline">
              View on site ↗
            </a>
            {editable && p.status !== "active" && (
              <Button disabled={busy} onClick={() => patch({ status: "active" }, "Published")}>Approve & publish</Button>
            )}
            {editable && p.status === "active" && (
              <Button variant="secondary" disabled={busy} onClick={() => patch({ status: "unavailable" }, "Marked unavailable")}>
                Mark unavailable
              </Button>
            )}
            {editable && p.status !== "removed" && (
              <Button variant="danger" disabled={busy} onClick={() => confirm("Hide this product from the site?") && patch({ status: "removed" }, "Removed from site")}>
                Remove
              </Button>
            )}
          </>
        }
      />
      {msg && <p className={`mb-4 text-sm ${msg.ok ? "text-green-800" : "text-sale"}`}>{msg.text}</p>}

      <div className="grid gap-8 lg:grid-cols-[1fr_320px]">
        <div className="space-y-8">
          {/* ---- details ---- */}
          <form
            className="space-y-4 border border-line p-5"
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              void patch({
                name: f.get("name"),
                description: f.get("description") || null,
                category_id: f.get("category_id") || null,
                gender: f.get("gender") || null,
              });
            }}
          >
            <h2 className="text-sm uppercase tracking-wider text-ink-muted">Details</h2>
            <Field label="Name">
              <Input name="name" defaultValue={p.name} required disabled={!editable} />
            </Field>
            <Field label="Description">
              <textarea name="description" defaultValue={p.description ?? ""} rows={4} disabled={!editable} className={inputClass} />
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Category">
                <Select
                  name="category_id"
                  defaultValue={p.category_id ?? ""}
                  disabled={!editable}
                  options={[["", "— Uncategorized —"], ...leaves.map((c) => [c.id, `${parents.get(c.parent_id!) ?? ""} › ${c.name_en}`] as [string, string])]}
                />
              </Field>
              <Field label="Gender">
                <Select name="gender" defaultValue={p.gender ?? ""} disabled={!editable} options={[["", "—"], "men", "women", "kids", "unisex"]} />
              </Field>
            </div>
            <p className="text-xs text-ink-muted">
              Brand: {p.brand.name} · Created {fmtDate(p.created_at)} · Updated {fmtDate(p.updated_at)}
            </p>
            {editable && <Button type="submit" disabled={busy}>Save details</Button>}
          </form>

          {/* ---- variants & prices ---- */}
          <section>
            <h2 className="mb-2 text-sm uppercase tracking-wider text-ink-muted">Variants & prices</h2>
            <p className="mb-2 text-xs text-ink-muted">
              Saving a row counts as a fresh price check (shown as current on the site) and is added to price history.
            </p>
            <Table head={["Variant", "Price", "Original price", "Availability", "Last checked", ""]}>
              {p.variants.map((v) => (
                <VariantRow key={`${v.id}-${v.last_checked_at}`} v={v} editable={editable} onSaved={reload} />
              ))}
            </Table>
            {p.variants.length === 0 && <p className="mt-2 text-sm text-ink-muted">No variants yet — add one below.</p>}
            {editable && (
              <form
                className="mt-3 grid grid-cols-2 gap-2 border border-dashed border-line p-3 md:grid-cols-[1fr_1fr_1fr_1fr_auto]"
                onSubmit={(e) => {
                  e.preventDefault();
                  const f = new FormData(e.currentTarget);
                  const target = e.currentTarget;
                  const val = (k: string) => {
                    const v = String(f.get(k) ?? "").trim();
                    return v === "" ? null : v;
                  };
                  void act(async () => {
                    setData(
                      await adminFetch<ProductDetail>(`/products/${id}/variants`, {
                        json: { size: val("size"), color: val("color"), price: val("price"), original_price: val("original_price") },
                      }),
                    );
                    target.reset();
                  }, "Variant added");
                }}
              >
                <Input name="size" placeholder="Size" />
                <Input name="color" placeholder="Colour (Navy / كحلي)" />
                <Input name="price" placeholder="Price (EGP)" inputMode="decimal" />
                <Input name="original_price" placeholder="Original price" inputMode="decimal" />
                <Button type="submit" variant="secondary" disabled={busy}>+ Add variant</Button>
              </form>
            )}
          </section>

          {/* ---- sources ---- */}
          <section>
            <h2 className="mb-2 text-sm uppercase tracking-wider text-ink-muted">Store listings</h2>
            {p.sources.length === 0 && <p className="text-sm text-ink-muted">No store link.</p>}
            <ul className="space-y-1 text-sm">
              {p.sources.map((s) => (
                <li key={s.id}>
                  <a href={s.product_url} target="_blank" rel="noopener noreferrer" className="underline">
                    {s.product_url}
                  </a>{" "}
                  <span className="text-xs text-ink-muted">checked {fmtDate(s.last_checked_at)}</span>
                </li>
              ))}
            </ul>
          </section>
        </div>

        <div className="space-y-8">
          {/* ---- images ---- */}
          <section>
            <h2 className="mb-2 text-sm uppercase tracking-wider text-ink-muted">Images</h2>
            <div className="grid grid-cols-2 gap-2">
              {p.images.map((img) => (
                <div key={img.id} className="space-y-1 border border-line p-1">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={mediaSrc(img.image_url)} alt="" className="aspect-[3/4] w-full object-cover" />
                  <div className="flex flex-wrap items-center gap-1 text-xs">
                    <Badge value={img.image_role} />
                    {img.has_embedding ? <span title="Indexed for photo search">🔍</span> : null}
                  </div>
                  <p className="text-[11px] text-ink-muted">{img.usage_permission_status}</p>
                  {editable && (
                    <div className="flex gap-2 text-xs">
                      {img.image_role !== "main" && (
                        <button className="underline" onClick={() => act(() => adminFetch(`/images/${img.id}`, { method: "PATCH", json: { image_role: "main" } }), "Main image set")}>
                          Make main
                        </button>
                      )}
                      <button className="text-sale underline" onClick={() => confirm("Delete this image?") && act(() => adminFetch(`/images/${img.id}`, { method: "DELETE" }), "Image deleted")}>
                        Delete
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
            {editable && (
              <form
                className="mt-3 space-y-2 border border-dashed border-line p-3"
                onSubmit={(e) => {
                  e.preventDefault();
                  const form = new FormData(e.currentTarget);
                  const target = e.currentTarget;
                  void act(async () => {
                    await adminFetch(`/products/${id}/images`, { form });
                    target.reset();
                  }, "Image uploaded");
                }}
              >
                <Input name="image" type="file" accept="image/jpeg,image/png,image/webp" required />
                <Field label="Usage basis" hint="Only brand_granted / brand_feed images are indexed for photo search.">
                  <Select name="usage_permission_status" defaultValue="brand_granted" options={USAGE} />
                </Field>
                <Button type="submit" variant="secondary" disabled={busy}>Upload image</Button>
              </form>
            )}
          </section>

          {/* ---- attributes ---- */}
          <section>
            <h2 className="mb-2 text-sm uppercase tracking-wider text-ink-muted">Attributes</h2>
            <ul className="mb-3 space-y-1 text-sm">
              {p.attributes.length === 0 && <li className="text-ink-muted">None recorded.</li>}
              {p.attributes.map((a) => (
                <li key={a.id} className="flex items-center justify-between gap-2">
                  <span>
                    <span className="text-ink-muted">{a.code}:</span> {a.value}{" "}
                    <Badge value={a.verification_status} />{" "}
                    <span className="text-xs text-ink-muted">({Number(a.confidence).toFixed(2)})</span>
                  </span>
                  {editable && (
                    <button className="text-xs text-sale underline" onClick={() => act(() => adminFetch(`/products/${id}/attributes/${a.id}`, { method: "DELETE" }), "Attribute removed")}>
                      Remove
                    </button>
                  )}
                </li>
              ))}
            </ul>
            {editable && (
              <form
                className="flex gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  const key = new FormData(e.currentTarget).get("material");
                  void act(async () => setData(await adminFetch<ProductDetail>(`/products/${id}/attributes`, { method: "PUT", json: { code: "material", option_key: key } })), "Material confirmed");
                }}
              >
                <Select name="material" options={MATERIALS.map((m) => [m, m.replace("_", " ")] as [string, string])} />
                <Button type="submit" variant="secondary" disabled={busy} className="shrink-0">Set material</Button>
              </form>
            )}
            <p className="mt-1 text-xs text-ink-muted">Staff-set values are stored as reviewed (confidence 1.0).</p>
          </section>
        </div>
      </div>
    </>
  );
}
