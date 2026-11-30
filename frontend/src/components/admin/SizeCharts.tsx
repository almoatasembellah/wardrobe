"use client";

import { useState } from "react";

import { adminFetch, useAdmin, type Category } from "@/lib/adminApi";

import { Button, Card, ConfirmDialog, ErrorNote, Select, inputClass } from "./ui";

const KEYS = ["chest", "waist", "hip", "shoulder", "length", "inseam", "foot_length"] as const;
type Key = (typeof KEYS)[number];
const KEY_LABEL: Record<Key, string> = {
  chest: "Chest",
  waist: "Waist",
  hip: "Hip",
  shoulder: "Shoulder",
  length: "Length",
  inseam: "Inseam",
  foot_length: "Foot length",
};

interface Chart {
  id: string;
  category_id: string | null;
  category_name: string | null;
  name: string | null;
  basis: "garment" | "body";
  half_widths: boolean;
  sizes: Record<string, Partial<Record<Key, number>>>;
  size_order: string[];
}

interface Draft {
  id?: string;
  category_id: string;
  basis: "garment" | "body";
  half_widths: boolean;
  keys: Key[];
  rows: { size: string; values: Partial<Record<Key, string>> }[];
}

const toDraft = (c?: Chart): Draft =>
  c
    ? {
        id: c.id,
        category_id: c.category_id ?? "",
        basis: c.basis,
        half_widths: c.half_widths,
        keys: KEYS.filter((k) => c.size_order.some((s) => c.sizes[s]?.[k] != null)),
        rows: c.size_order.map((s) => ({
          size: s,
          values: Object.fromEntries(Object.entries(c.sizes[s] ?? {}).map(([k, v]) => [k, String(v)])),
        })),
      }
    : {
        category_id: "",
        basis: "garment",
        half_widths: false,
        keys: ["chest", "length"],
        rows: [
          { size: "S", values: {} },
          { size: "M", values: {} },
          { size: "L", values: {} },
        ],
      };

function Editor({ brandId, draft: initial, categories, onDone, canEdit }: { brandId: string; draft: Draft; categories: Category[]; onDone: () => void; canEdit: boolean }) {
  const [d, setD] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const save = async () => {
    setSaving(true);
    setError(null);
    const sizes: Record<string, Record<string, number>> = {};
    for (const r of d.rows) {
      if (!r.size.trim()) continue;
      sizes[r.size.trim()] = Object.fromEntries(
        d.keys.filter((k) => (r.values[k] ?? "").trim()).map((k) => [k, Number((r.values[k] ?? "").replace(",", "."))]),
      );
    }
    try {
      const json = {
        category_id: d.category_id || null,
        basis: d.basis,
        half_widths: d.half_widths,
        sizes,
        size_order: Object.keys(sizes),
      };
      if (d.id) await adminFetch(`/size-charts/${d.id}`, { method: "PATCH", json });
      else await adminFetch(`/brands/${brandId}/size-charts`, { method: "POST", json });
      onDone();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-4 rounded-2xl bg-bg p-4">
      <div className="grid gap-3 md:grid-cols-3">
        <label className="space-y-1 text-sm">
          <span className="text-xs font-medium uppercase tracking-wider text-ink-muted">Applies to</span>
          <Select
            value={d.category_id}
            disabled={!canEdit}
            onChange={(e) => setD({ ...d, category_id: e.target.value })}
            options={[["", "All this brand's products"], ...categories.map((c) => [c.id, `${c.parent_id ? "— " : ""}${c.name_en}`] as [string, string])]}
          />
        </label>
        <label className="space-y-1 text-sm">
          <span className="text-xs font-medium uppercase tracking-wider text-ink-muted">Measured on</span>
          <Select
            value={d.basis}
            disabled={!canEdit}
            onChange={(e) => setD({ ...d, basis: e.target.value as Draft["basis"] })}
            options={[["garment", "The garment itself"], ["body", "The body it fits"]]}
          />
        </label>
        <label className="flex items-center gap-3 self-end pb-3 text-sm">
          <input type="checkbox" disabled={!canEdit} checked={d.half_widths} onChange={(e) => setD({ ...d, half_widths: e.target.checked })} className="size-5 accent-[var(--accent)]" />
          Widths are measured flat (half)
        </label>
      </div>
      <div className="flex flex-wrap gap-2">
        {KEYS.map((k) => (
          <button
            key={k}
            type="button"
            disabled={!canEdit}
            onClick={() => setD({ ...d, keys: d.keys.includes(k) ? d.keys.filter((x) => x !== k) : [...d.keys, k] })}
            className={`min-h-9 rounded-full px-3 text-sm ${d.keys.includes(k) ? "bg-ink text-white" : "border border-line bg-card"}`}
          >
            {KEY_LABEL[k]}
          </button>
        ))}
      </div>
      <div className="overflow-x-auto">
        <table className="text-sm">
          <thead className="text-left text-xs uppercase tracking-wider text-ink-muted">
            <tr>
              <th className="px-2 py-2 font-medium">Size</th>
              {d.keys.map((k) => (
                <th key={k} className="px-2 py-2 font-medium">{KEY_LABEL[k]} (cm)</th>
              ))}
              <th />
            </tr>
          </thead>
          <tbody>
            {d.rows.map((r, i) => (
              <tr key={i}>
                <td className="px-2 py-1">
                  <input disabled={!canEdit} value={r.size} onChange={(e) => setD({ ...d, rows: d.rows.map((x, j) => (j === i ? { ...x, size: e.target.value } : x)) })} className={`${inputClass} !w-20`} aria-label="Size" />
                </td>
                {d.keys.map((k) => (
                  <td key={k} className="px-2 py-1">
                    <input
                      disabled={!canEdit}
                      inputMode="decimal"
                      value={r.values[k] ?? ""}
                      onChange={(e) => setD({ ...d, rows: d.rows.map((x, j) => (j === i ? { ...x, values: { ...x.values, [k]: e.target.value } } : x)) })}
                      className={`${inputClass} !w-24`}
                      aria-label={`${r.size} ${KEY_LABEL[k]}`}
                    />
                  </td>
                ))}
                <td className="px-2 py-1">
                  {canEdit && (
                    <button type="button" className="text-sm text-ink-muted underline" onClick={() => setD({ ...d, rows: d.rows.filter((_, j) => j !== i) })}>
                      Remove
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ErrorNote error={error} />
      {canEdit && (
        <div className="flex flex-wrap gap-2">
          <Button type="button" variant="secondary" onClick={() => setD({ ...d, rows: [...d.rows, { size: "", values: {} }] })}>+ Add size</Button>
          <Button type="button" onClick={save} disabled={saving}>{saving ? "Saving…" : "Save chart"}</Button>
          <Button type="button" variant="secondary" onClick={onDone}>Cancel</Button>
        </div>
      )}
    </div>
  );
}

/** Brand page card: size charts used by Fit ID to recommend the right size. */
export function SizeCharts({ brandId, canEdit }: { brandId: string; canEdit: boolean }) {
  const { data, error, reload } = useAdmin<Chart[]>(`/brands/${brandId}/size-charts`);
  const { data: categories } = useAdmin<Category[]>("/categories");
  const [editing, setEditing] = useState<Draft | null>(null);
  const [deleting, setDeleting] = useState<Chart | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [csvCategory, setCsvCategory] = useState("");

  const upload = async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    form.append("category_id", csvCategory);
    form.append("basis", "garment");
    try {
      await adminFetch(`/brands/${brandId}/size-charts/csv`, { method: "POST", form });
      setMsg("Chart uploaded.");
      reload();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <Card className="mb-8">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">Size charts (Fit ID)</h2>
          <p className="mt-1 max-w-2xl text-sm text-ink-muted">
            The real measurements behind each size. Shoppers with a Fit ID get the size that fits them, from these numbers. Add one chart per category
            (or one for all products).
          </p>
        </div>
        {canEdit && !editing && <Button onClick={() => setEditing(toDraft())}>+ New chart</Button>}
      </div>
      <ErrorNote error={error} />
      {editing && (
        <div className="mt-4">
          <Editor brandId={brandId} draft={editing} categories={categories ?? []} canEdit={canEdit} onDone={() => { setEditing(null); reload(); }} />
        </div>
      )}
      {data && data.length === 0 && !editing && <p className="mt-4 text-sm text-ink-muted">No size charts yet — products of this brand won&apos;t get size advice.</p>}
      {data && data.length > 0 && (
        <ul className="mt-4 divide-y divide-line">
          {data.map((c) => (
            <li key={c.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
              <div>
                <p className="font-medium">{c.category_name ?? "All products"}</p>
                <p className="text-sm text-ink-muted">
                  {c.size_order.join(" · ")} · {c.basis === "garment" ? "garment" : "body"} measurements{c.half_widths ? " (flat)" : ""}
                </p>
              </div>
              <div className="flex gap-2">
                <Button variant="secondary" onClick={() => setEditing(toDraft(c))}>{canEdit ? "Edit" : "View"}</Button>
                {canEdit && <Button variant="danger" onClick={() => setDeleting(c)}>Delete</Button>}
              </div>
            </li>
          ))}
        </ul>
      )}
      {canEdit && (
        <div className="mt-4 flex flex-wrap items-center gap-3 rounded-2xl bg-bg p-3 text-sm">
          <span className="font-medium">Upload a CSV:</span>
          <Select value={csvCategory} onChange={(e) => setCsvCategory(e.target.value)} options={[["", "All products"], ...(categories ?? []).map((c) => [c.id, c.name_en] as [string, string])]} className="!w-48" aria-label="Category for CSV" />
          <input type="file" accept=".csv,text/csv" aria-label="Size chart CSV file" onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} className="text-sm" />
          <a href="/api/v1/admin/size-charts/template.csv" className="underline">Download template</a>
          {msg && <span className="text-ink-muted">{msg}</span>}
        </div>
      )}
      {deleting && (
        <ConfirmDialog
          title="Delete this size chart?"
          confirmLabel="Delete chart"
          onCancel={() => setDeleting(null)}
          onConfirm={async () => {
            await adminFetch(`/size-charts/${deleting.id}`, { method: "DELETE" });
            setDeleting(null);
            reload();
          }}
        >
          <p>Products in {deleting.category_name ?? "this brand"} will stop getting size advice until a new chart is added.</p>
        </ConfirmDialog>
      )}
    </Card>
  );
}
