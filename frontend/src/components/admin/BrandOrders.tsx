"use client";

import { useState } from "react";

import { adminFetch, type Brand } from "@/lib/adminApi";

import { Button, Card, Field, Input } from "./ui";

/** How this brand receives orders placed on Wardrobe. */
export function BrandOrders({ brand, onSaved, canEdit, isAdmin }: { brand: Brand; onSaved: (b: Brand) => void; canEdit: boolean; isAdmin: boolean }) {
  const [form, setForm] = useState({
    accepts_orders: !!brand.accepts_orders,
    order_email: brand.order_email ?? "",
    order_webhook_url: brand.order_webhook_url ?? "",
    order_whatsapp: brand.order_whatsapp ?? "",
  });
  const [msg, setMsg] = useState<string | null>(null);
  const [secret, setSecret] = useState<string | null>(brand.order_webhook_secret ?? null);
  const [saving, setSaving] = useState(false);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const b = await adminFetch<Brand>(`/brands/${brand.id}`, { method: "PATCH", json: form });
      onSaved(b);
      setSecret(b.order_webhook_secret ?? null);
      setMsg("Saved.");
    } catch (err) {
      setMsg(err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card className="mb-8">
      <h2 className="text-lg font-semibold">Orders</h2>
      <p className="mt-1 text-sm text-ink-muted">
        When this is on (and checkout is on in Payments), shoppers can buy this brand&apos;s products on Wardrobe. Each order is
        sent to every channel filled in below.
      </p>
      <form onSubmit={save} className="mt-4 grid gap-4">
        <label className="flex items-center gap-3 text-[15px] font-medium">
          <input type="checkbox" disabled={!canEdit} checked={form.accepts_orders} onChange={(e) => setForm({ ...form, accepts_orders: e.target.checked })} className="size-5 accent-[var(--accent)]" />
          This brand accepts orders through Wardrobe
        </label>
        <div className="grid gap-4 md:grid-cols-3">
          <Field label="Order email" hint="Needs outgoing email set up on the server.">
            <Input type="email" disabled={!canEdit} value={form.order_email} onChange={(e) => setForm({ ...form, order_email: e.target.value })} placeholder="orders@brand.com" />
          </Field>
          <Field label="WhatsApp number" hint="Gives you a ready “Send on WhatsApp” button.">
            <Input inputMode="tel" disabled={!canEdit} value={form.order_whatsapp} onChange={(e) => setForm({ ...form, order_whatsapp: e.target.value })} placeholder="01xxxxxxxxx" />
          </Field>
          <Field label="Webhook URL (for developers)" hint="We POST each order as JSON, signed.">
            <Input disabled={!canEdit} value={form.order_webhook_url} onChange={(e) => setForm({ ...form, order_webhook_url: e.target.value })} placeholder="https://brand.com/dolaba-orders" />
          </Field>
        </div>
        {secret && form.order_webhook_url && (
          <div className="rounded-xl bg-bg p-4 text-sm">
            <p className="font-medium">Webhook signing secret</p>
            <p className="mt-1 text-ink-muted">
              Give this to the brand&apos;s developer. Every request carries <code>X-Dolaba-Signature: sha256=…</code> (HMAC-SHA256 of the
              body with this secret).
            </p>
            <code className="mt-2 block break-all rounded-lg bg-card px-3 py-2">{secret}</code>
            {isAdmin && (
              <Button
                type="button"
                variant="secondary"
                className="mt-2"
                onClick={async () => setSecret((await adminFetch<{ secret: string }>(`/brands/${brand.id}/order-webhook-secret`, { method: "POST" })).secret)}
              >
                Generate a new secret
              </Button>
            )}
          </div>
        )}
        {canEdit && (
          <div className="flex items-center gap-3">
            <Button type="submit" disabled={saving}>{saving ? "Saving…" : "Save order settings"}</Button>
            {msg && <span className="text-sm text-ink-muted">{msg}</span>}
          </div>
        )}
      </form>
    </Card>
  );
}
