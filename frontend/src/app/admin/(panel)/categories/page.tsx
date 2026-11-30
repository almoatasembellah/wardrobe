"use client";

import { useState } from "react";

import { canEdit, useCurrentUser } from "@/components/admin/Shell";
import { Badge, Button, ErrorNote, Input, PageHeader, Select } from "@/components/admin/ui";
import { adminFetch, useAdmin, type Category } from "@/lib/adminApi";

function Row({ c, editable, onChange, indent }: { c: Category; editable: boolean; onChange: () => void; indent: boolean }) {
  const [editing, setEditing] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const save = async (json: Record<string, unknown>) => {
    setErr(null);
    try {
      await adminFetch(`/categories/${c.id}`, { method: "PATCH", json });
      setEditing(false);
      onChange();
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };
  return (
    <li className={`flex flex-wrap items-center gap-3 border-b border-line py-2 ${indent ? "ps-8" : "font-medium"}`}>
      {editing ? (
        <form
          className="flex flex-1 flex-wrap gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            void save({ name_en: f.get("name_en"), name_ar: f.get("name_ar") });
          }}
        >
          <Input name="name_en" defaultValue={c.name_en} required className="w-44" />
          <Input name="name_ar" defaultValue={c.name_ar} required dir="rtl" className="w-44" />
          <Button type="submit" variant="secondary">Save</Button>
          <Button type="button" variant="secondary" onClick={() => setEditing(false)}>Cancel</Button>
        </form>
      ) : (
        <>
          <span className="flex-1">
            {c.name_en} <span className="ms-2 font-normal text-ink-muted">{c.name_ar}</span>
            <span className="ms-2 text-xs font-normal text-ink-muted">/{c.slug} · {c.product_count} products</span>
          </span>
          {!c.is_active && <Badge value="inactive" />}
          {editable && (
            <span className="flex gap-3 text-xs font-normal">
              <button className="underline" onClick={() => setEditing(true)}>Rename</button>
              <button className="underline" onClick={() => save({ is_active: !c.is_active })}>
                {c.is_active ? "Hide" : "Show"}
              </button>
            </span>
          )}
        </>
      )}
      {err && <span className="w-full text-xs text-sale">{err}</span>}
    </li>
  );
}

export default function CategoriesPage() {
  const user = useCurrentUser();
  const editable = canEdit(user);
  const { data, error, reload } = useAdmin<Category[]>("/categories");
  const [err, setErr] = useState<string | null>(null);
  const roots = (data ?? []).filter((c) => !c.parent_id);

  return (
    <>
      <PageHeader title="Categories" />
      <p className="mb-4 text-sm text-ink-muted">Hidden categories disappear from the site menus and filters; their products stay.</p>
      <ErrorNote error={error ?? err} />
      {editable && (
        <form
          className="mb-6 grid gap-2 border border-line p-4 md:grid-cols-[1fr_1fr_1fr_auto]"
          onSubmit={async (e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            const target = e.currentTarget;
            setErr(null);
            try {
              await adminFetch("/categories", {
                json: { name_en: f.get("name_en"), name_ar: f.get("name_ar"), parent_id: f.get("parent_id") || null },
              });
              target.reset();
              await reload();
            } catch (e2) {
              setErr(e2 instanceof Error ? e2.message : String(e2));
            }
          }}
        >
          <Input name="name_en" placeholder="Name (English)" required />
          <Input name="name_ar" placeholder="الاسم بالعربي" required dir="rtl" />
          <Select name="parent_id" aria-label="Parent category" options={[["", "— Top level —"], ...roots.map((r) => [r.id, `Under: ${r.name_en}`] as [string, string])]} />
          <Button type="submit">Add category</Button>
        </form>
      )}
      <div>
        {roots.map((root) => (
          <ul key={root.id}>
            <Row c={root} editable={editable} onChange={reload} indent={false} />
            {(data ?? [])
              .filter((c) => c.parent_id === root.id)
              .map((c) => (
                <Row key={c.id} c={c} editable={editable} onChange={reload} indent />
              ))}
          </ul>
        ))}
      </div>
    </>
  );
}
