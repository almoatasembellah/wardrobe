"use client";

import { useState } from "react";

import { useCurrentUser } from "@/components/admin/Shell";
import { Button, Card, ErrorNote, Field, Input, PageHeader } from "@/components/admin/ui";
import { adminFetch, useAdmin, type PaymentSettings } from "@/lib/adminApi";

function Switch({ label, hint, checked, onChange, disabled }: { label: string; hint: string; checked: boolean; onChange: (v: boolean) => void; disabled?: boolean }) {
  return (
    <label className={`flex items-start justify-between gap-4 py-3 ${disabled ? "opacity-60" : "cursor-pointer"}`}>
      <span>
        <span className="block font-medium">{label}</span>
        <span className="mt-0.5 block text-sm text-ink-muted">{hint}</span>
      </span>
      <span className="relative mt-1 inline-flex shrink-0">
        <input type="checkbox" className="peer sr-only" checked={checked} disabled={disabled} onChange={(e) => onChange(e.target.checked)} />
        <span className="h-6 w-11 rounded-full bg-line transition peer-checked:bg-[var(--accent)] peer-focus-visible:ring-2 peer-focus-visible:ring-[var(--accent)]" />
        <span className="absolute left-0.5 top-0.5 size-5 rounded-full bg-white shadow transition peer-checked:translate-x-5" />
      </span>
    </label>
  );
}

function Copy({ value }: { value: string }) {
  const [done, setDone] = useState(false);
  return (
    <div className="flex items-center gap-2">
      <code className="min-w-0 flex-1 truncate rounded-lg bg-bg px-3 py-2 text-sm">{value}</code>
      <Button
        variant="secondary"
        type="button"
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(value);
            setDone(true);
            setTimeout(() => setDone(false), 1500);
          } catch {
            /* clipboard needs https or localhost; the text can still be selected */
          }
        }}
      >
        {done ? "Copied" : "Copy"}
      </Button>
    </div>
  );
}

export default function PaymentsPage() {
  const user = useCurrentUser();
  const { data, error, setData } = useAdmin<PaymentSettings>(user?.role === "admin" ? "/payments/settings" : null);
  if (user && user.role !== "admin") return <><PageHeader title="Payments" /><ErrorNote error="Only admins can change payment settings." /></>;
  if (!data) return <><PageHeader title="Payments" /><ErrorNote error={error} /></>;
  return <Editor data={data} setData={setData} />;
}

function Editor({ data, setData }: { data: PaymentSettings; setData: (d: PaymentSettings) => void }) {
  const [draft, setDraft] = useState({
    shipping_fee: data.shipping_fee,
    paymob_public_key: data.paymob_public_key,
    paymob_integration_id: data.paymob_integration_id,
    paymob_secret_key: "",
    paymob_hmac_secret: "",
    paymob_base_url: data.paymob_base_url,
  });
  const [msg, setMsg] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const save = async (changes: Record<string, unknown>, ok = "Saved.") => {
    setSaving(true);
    try {
      setData(await adminFetch<PaymentSettings>("/payments/settings", { method: "PATCH", json: changes }));
      setMsg(ok);
      setDraft((d) => ({ ...d, paymob_secret_key: "", paymob_hmac_secret: "" }));
    } catch (e) {
      setMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Payments"
        subtitle="Let shoppers buy directly on Wardrobe. Orders go to the brand automatically (see each brand's Orders settings)."
      />
      {msg && <p className="mb-4 rounded-xl bg-green-50 px-4 py-3 text-sm text-green-900">{msg}</p>}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="text-lg font-semibold">Checkout on Wardrobe</h2>
          <div className="mt-2 divide-y divide-line">
            <Switch
              label="Show “Buy on Wardrobe”"
              hint="Only on products of brands that accept orders. Off = shoppers only see “View at store”."
              checked={data.checkout_enabled}
              onChange={(v) => save({ checkout_enabled: v })}
            />
            <Switch label="Cash on delivery" hint="The brand collects the money when it delivers." checked={data.cod_enabled} onChange={(v) => save({ cod_enabled: v })} />
            <Switch
              label="Card / wallet payments (Paymob)"
              hint={data.card_ready ? "Ready." : "Fill in the Paymob keys first; it stays hidden from shoppers until they're complete."}
              checked={data.card_enabled}
              onChange={(v) => save({ card_enabled: v })}
            />
          </div>
          <form
            className="mt-4 flex items-end gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              save({ shipping_fee: draft.shipping_fee || "0" });
            }}
          >
            <Field label="Shipping fee (EGP)" hint="Added to every website order.">
              <Input inputMode="decimal" value={draft.shipping_fee} onChange={(e) => setDraft({ ...draft, shipping_fee: e.target.value })} />
            </Field>
            <Button type="submit" disabled={saving} className="mb-6">Save</Button>
          </form>
        </Card>

        <Card>
          <div className="flex items-center justify-between gap-3">
            <h2 className="text-lg font-semibold">Paymob keys</h2>
            <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${data.card_ready ? "bg-green-100 text-green-900" : "bg-amber-100 text-amber-900"}`}>
              {data.card_ready ? "Card payments ready" : "Not set up"}
            </span>
          </div>
          <p className="mt-1 text-sm text-ink-muted">
            From your Paymob dashboard → Developers. Secret keys are stored encrypted and never shown again; leave a secret empty to keep the saved one.
          </p>
          <form
            className="mt-4 grid gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              save(
                {
                  paymob_public_key: draft.paymob_public_key,
                  paymob_integration_id: draft.paymob_integration_id,
                  paymob_base_url: draft.paymob_base_url,
                  paymob_secret_key: draft.paymob_secret_key,
                  paymob_hmac_secret: draft.paymob_hmac_secret,
                },
                "Paymob keys saved.",
              );
            }}
          >
            <Field label="Public key"><Input value={draft.paymob_public_key} onChange={(e) => setDraft({ ...draft, paymob_public_key: e.target.value })} placeholder="egy_pk_…" /></Field>
            <Field label="Integration ID (card or wallet)"><Input inputMode="numeric" value={draft.paymob_integration_id} onChange={(e) => setDraft({ ...draft, paymob_integration_id: e.target.value })} /></Field>
            <Field label={`Secret key ${data.has_paymob_secret_key ? "(saved ✓)" : ""}`}>
              <Input type="password" autoComplete="off" value={draft.paymob_secret_key} onChange={(e) => setDraft({ ...draft, paymob_secret_key: e.target.value })} placeholder={data.has_paymob_secret_key ? "•••••• keep current" : "egy_sk_…"} />
            </Field>
            <Field label={`HMAC secret ${data.has_paymob_hmac_secret ? "(saved ✓)" : ""}`}>
              <Input type="password" autoComplete="off" value={draft.paymob_hmac_secret} onChange={(e) => setDraft({ ...draft, paymob_hmac_secret: e.target.value })} placeholder={data.has_paymob_hmac_secret ? "•••••• keep current" : ""} />
            </Field>
            <Field label="API address" hint="Egypt: https://accept.paymob.com"><Input value={draft.paymob_base_url} onChange={(e) => setDraft({ ...draft, paymob_base_url: e.target.value })} /></Field>
            <Button type="submit" disabled={saving}>Save Paymob keys</Button>
          </form>
        </Card>

        <Card className="lg:col-span-2">
          <h2 className="text-lg font-semibold">Paste these into Paymob</h2>
          <p className="mt-1 text-sm text-ink-muted">
            Paymob → your integration → callbacks. They must be addresses Paymob can reach from the internet (set
            DOLABA_API_PUBLIC_URL and DOLABA_SITE_URL on the live server). Locally, payments are still confirmed when the
            buyer returns to the site.
          </p>
          <div className="mt-4 grid gap-4 md:grid-cols-2">
            <Field label="Transaction processed callback (webhook)"><Copy value={data.webhook_url} /></Field>
            <Field label="Transaction response callback (redirect)"><Copy value={data.redirect_url} /></Field>
          </div>
        </Card>
      </div>
    </>
  );
}
