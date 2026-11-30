"use client";

import { useState } from "react";

import { adminFetch, type Brand } from "@/lib/adminApi";

import { Button, Card, Field, Input } from "./ui";

/** Paid placement period (admins) and the partner discount code shown on product pages. */
export function BrandPartnership({ brand, onSaved, canEdit, isAdmin }: { brand: Brand; onSaved: (b: Brand) => void; canEdit: boolean; isAdmin: boolean }) {
  const [form, setForm] = useState({
    sponsored_until: brand.sponsored_until ?? "",
    discount_code: brand.discount_code ?? "",
    discount_note: brand.discount_note ?? "",
    discount_note_ar: brand.discount_note_ar ?? "",
  });
  const [msg, setMsg] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const today = new Date().toISOString().slice(0, 10);
  const active = !!brand.sponsored_until && brand.sponsored_until >= today;

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    const json: Record<string, string | null> = {
      discount_code: form.discount_code,
      discount_note: form.discount_note,
      discount_note_ar: form.discount_note_ar,
    };
    if (isAdmin) json.sponsored_until = form.sponsored_until || null;
    try {
      const b = await adminFetch<Brand>(`/brands/${brand.id}`, { method: "PATCH", json });
      onSaved(b);
      setMsg("Saved.");
    } catch (err) {
      setMsg(err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card className="mb-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">Partnership</h2>
        <span className={`rounded-full px-3 py-1 text-sm ${active ? "bg-[var(--accent)]/15 text-ink" : "bg-bg text-ink-muted"}`}>
          {active ? `Sponsored until ${brand.sponsored_until}` : "Not sponsored"}
        </span>
      </div>
      <p className="mt-1 text-sm text-ink-muted">
        While sponsored, this brand&apos;s products in curated spots (Featured products, Featured brands, and products pinned in
        Product order) show a <strong>Sponsored</strong> label on the site. The same products elsewhere show no label.
      </p>
      <form onSubmit={save} className="mt-4 grid gap-4">
        <div className="grid gap-4 md:grid-cols-2">
          <Field label="Sponsored until (last day, Cairo time)" hint={isAdmin ? "Leave empty to end the sponsorship." : "Only admins can change this."}>
            <Input type="date" disabled={!isAdmin} value={form.sponsored_until} onChange={(e) => setForm({ ...form, sponsored_until: e.target.value })} />
          </Field>
          <Field label="Discount code" hint="Shown on this brand's product pages with a copy button. Leave empty to hide.">
            <Input disabled={!canEdit} value={form.discount_code} onChange={(e) => setForm({ ...form, discount_code: e.target.value })} placeholder="WARDROBE10" autoCapitalize="characters" />
          </Field>
          <Field label="Code note (English)" hint="For example: 10% off your first order">
            <Input disabled={!canEdit} value={form.discount_note} onChange={(e) => setForm({ ...form, discount_note: e.target.value })} maxLength={160} />
          </Field>
          <Field label="Code note (Arabic)" hint="مثال: خصم 10% على أول أوردر">
            <Input dir="rtl" disabled={!canEdit} value={form.discount_note_ar} onChange={(e) => setForm({ ...form, discount_note_ar: e.target.value })} maxLength={160} />
          </Field>
        </div>
        {canEdit && (
          <div className="flex items-center gap-3">
            <Button type="submit" disabled={saving}>{saving ? "Saving…" : "Save partnership"}</Button>
            {msg && <span role="status" className="text-sm text-ink-muted">{msg}</span>}
          </div>
        )}
      </form>
    </Card>
  );
}
