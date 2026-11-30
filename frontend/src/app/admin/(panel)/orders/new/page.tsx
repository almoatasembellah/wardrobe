"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { Button, Card, ErrorNote, Field, Input, PageHeader, Select, inputClass } from "@/components/admin/ui";
import { adminFetch, type OrderDetail } from "@/lib/adminApi";

interface PickProduct {
  id: string;
  name: string;
  status: string;
  brand: { id: string; name: string };
  variants: { id: string; size: string | null; color: string | null; price: string | null }[];
}

interface Line {
  product: PickProduct;
  variantId: string;
  quantity: number;
  unitPrice: string;
}

type Missing = "items" | "name" | "phone" | "city" | "address";

export default function NewOrderPage() {
  const router = useRouter();
  const [q, setQ] = useState("");
  const [results, setResults] = useState<PickProduct[]>([]);
  const [lines, setLines] = useState<Line[]>([]);
  const [customer, setCustomer] = useState({ name: "", phone: "", email: "", city: "", address: "" });
  const [payment, setPayment] = useState({ method: "manual", status: "unpaid", shipping: "0" });
  const [notes, setNotes] = useState("");
  const [forward, setForward] = useState(true);
  const [missing, setMissing] = useState<Set<Missing>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const refs = useRef<Partial<Record<Missing, HTMLElement | null>>>({});

  useEffect(() => {
    const term = q.trim();
    if (term.length < 2) return;
    const id = setTimeout(async () => {
      try {
        setResults(await adminFetch<PickProduct[]>(`/orders-products?q=${encodeURIComponent(term)}`));
      } catch {
        setResults([]);
      }
    }, 250);
    return () => clearTimeout(id);
  }, [q]);

  const brandId = lines[0]?.product.brand.id;
  const subtotal = lines.reduce((s, l) => s + Number(l.unitPrice || 0) * l.quantity, 0);
  const total = subtotal + Number(payment.shipping || 0);

  const add = (p: PickProduct) => {
    if (brandId && p.brand.id !== brandId) {
      setError(`One order = one brand. This order is for ${lines[0].product.brand.name}.`);
      return;
    }
    const v = p.variants[0];
    setLines((ls) => [...ls, { product: p, variantId: v?.id ?? "", quantity: 1, unitPrice: v?.price ?? "" }]);
    setQ("");
    setResults([]);
    setError(null);
    setMissing((m) => { const n = new Set(m); n.delete("items"); return n; });
  };

  const setC = (k: keyof typeof customer) => (e: React.ChangeEvent<HTMLInputElement>) => {
    setCustomer((c) => ({ ...c, [k]: e.target.value }));
    setMissing((m) => { const n = new Set(m); n.delete(k as Missing); return n; });
  };

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const m = new Set<Missing>();
    if (!lines.length) m.add("items");
    if (customer.name.trim().length < 2) m.add("name");
    if (!/^\+?[0-9 ]{8,20}$/.test(customer.phone.trim())) m.add("phone");
    if (customer.city.trim().length < 2) m.add("city");
    if (customer.address.trim().length < 3) m.add("address");
    setMissing(m);
    if (m.size) {
      setError("Please fill in the highlighted fields.");
      const first = (["items", "name", "phone", "city", "address"] as Missing[]).find((f) => m.has(f));
      if (first) refs.current[first]?.focus();
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const order = await adminFetch<OrderDetail>("/orders", {
        method: "POST",
        json: {
          items: lines.map((l) => ({ product_id: l.product.id, variant_id: l.variantId || null, quantity: l.quantity, unit_price: l.unitPrice || null })),
          customer: { ...customer, email: customer.email.trim() || null },
          payment_method: payment.method,
          payment_status: payment.status,
          shipping_fee: payment.shipping || "0",
          notes: notes.trim() || null,
          forward_now: forward,
        },
      });
      router.push(`/admin/orders/${order.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setSaving(false);
    }
  }

  const bad = (k: Missing) => (missing.has(k) ? "!border-sale ring-4 ring-red-100" : "");

  return (
    <>
      <p className="mb-2 text-sm">
        <Link href="/admin/orders" className="text-ink-muted hover:underline">← Orders</Link>
      </p>
      <PageHeader title="New order" subtitle="Record an order that came by phone, WhatsApp or Instagram. It's saved like a website order and can be sent to the brand." />

      <form onSubmit={submit} noValidate className="grid gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <div className="space-y-6">
          <Card>
            <h2 className="text-lg font-semibold">Products</h2>
            <div className="relative mt-3">
              <input
                ref={(el) => { refs.current.items = el; }}
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Search a product or brand…"
                className={`${inputClass} ${bad("items")}`}
              />
              {results.length > 0 && q.trim().length >= 2 && (
                <ul className="absolute inset-x-0 top-full z-10 mt-1 max-h-72 overflow-auto rounded-xl border border-line bg-card shadow-xl">
                  {results.map((p) => (
                    <li key={p.id}>
                      <button type="button" onClick={() => add(p)} className="flex w-full justify-between gap-3 px-4 py-3 text-start hover:bg-bg">
                        <span className="min-w-0">
                          <span className="block truncate font-medium">{p.name}</span>
                          <span className="text-xs text-ink-muted">{p.brand.name} · {p.status}</span>
                        </span>
                        <span className="shrink-0 text-sm text-ink-muted">{p.variants[0]?.price ?? "—"} EGP</span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
            {lines.length === 0 ? (
              <p className="mt-4 text-sm text-ink-muted">No products yet.</p>
            ) : (
              <ul className="mt-4 divide-y divide-line">
                {lines.map((l, i) => (
                  <li key={i} className="grid gap-3 py-3 sm:grid-cols-[minmax(0,1fr)_9rem_5rem_7rem_auto] sm:items-end">
                    <div className="min-w-0">
                      <p className="truncate font-medium">{l.product.name}</p>
                      <p className="text-xs text-ink-muted">{l.product.brand.name}</p>
                    </div>
                    <Select
                      aria-label="Size / colour"
                      value={l.variantId}
                      onChange={(e) => {
                        const v = l.product.variants.find((x) => x.id === e.target.value);
                        setLines((ls) => ls.map((x, k) => (k === i ? { ...x, variantId: e.target.value, unitPrice: v?.price ?? x.unitPrice } : x)));
                      }}
                      options={[["", "—"], ...l.product.variants.map((v) => [v.id, [v.size, v.color].filter(Boolean).join(" · ") || "Default"] as [string, string])]}
                    />
                    <Input aria-label="Quantity" type="number" min={1} max={20} value={l.quantity} onChange={(e) => setLines((ls) => ls.map((x, k) => (k === i ? { ...x, quantity: Math.max(1, Number(e.target.value) || 1) } : x)))} />
                    <Input aria-label="Unit price" inputMode="decimal" value={l.unitPrice} onChange={(e) => setLines((ls) => ls.map((x, k) => (k === i ? { ...x, unitPrice: e.target.value } : x)))} />
                    <Button type="button" variant="secondary" onClick={() => setLines((ls) => ls.filter((_, k) => k !== i))}>Remove</Button>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card>
            <h2 className="text-lg font-semibold">Customer</h2>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              <Field label="Name"><input ref={(el) => { refs.current.name = el; }} value={customer.name} onChange={setC("name")} className={`${inputClass} ${bad("name")}`} /></Field>
              <Field label="Phone"><input ref={(el) => { refs.current.phone = el; }} value={customer.phone} onChange={setC("phone")} inputMode="tel" className={`${inputClass} ${bad("phone")}`} /></Field>
              <Field label="Email (optional)"><Input value={customer.email} onChange={setC("email")} type="email" /></Field>
              <Field label="City"><input ref={(el) => { refs.current.city = el; }} value={customer.city} onChange={setC("city")} className={`${inputClass} ${bad("city")}`} /></Field>
            </div>
            <div className="mt-3">
              <Field label="Address"><input ref={(el) => { refs.current.address = el; }} value={customer.address} onChange={setC("address")} className={`${inputClass} ${bad("address")}`} /></Field>
            </div>
          </Card>
        </div>

        <Card className="h-fit space-y-4 lg:sticky lg:top-8">
          <h2 className="text-lg font-semibold">Payment</h2>
          <Field label="Method">
            <Select value={payment.method} onChange={(e) => setPayment({ ...payment, method: e.target.value })} options={[["manual", "Manual / to be arranged"], ["cod", "Cash on delivery"], ["paid_elsewhere", "Paid elsewhere (transfer, InstaPay…)"], ["card", "Card (paid on a link)"]]} />
          </Field>
          <Field label="Payment status">
            <Select value={payment.status} onChange={(e) => setPayment({ ...payment, status: e.target.value })} options={[["unpaid", "Unpaid"], ["paid", "Paid"]]} />
          </Field>
          <Field label="Shipping fee (EGP)"><Input inputMode="decimal" value={payment.shipping} onChange={(e) => setPayment({ ...payment, shipping: e.target.value })} /></Field>
          <Field label="Notes (optional)">
            <textarea value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} className={`${inputClass} resize-none`} />
          </Field>
          <label className="flex items-center gap-3 text-[15px]">
            <input type="checkbox" checked={forward} onChange={(e) => setForward(e.target.checked)} className="size-4 accent-[var(--accent)]" />
            Send it to the brand right away
          </label>
          <dl className="space-y-1 border-t border-line pt-3 text-sm">
            <div className="flex justify-between"><dt className="text-ink-muted">Subtotal</dt><dd>{subtotal.toFixed(2)} EGP</dd></div>
            <div className="flex justify-between text-base font-semibold"><dt>Total</dt><dd>{total.toFixed(2)} EGP</dd></div>
          </dl>
          <ErrorNote error={error} />
          <Button type="submit" disabled={saving} className="w-full !min-h-12 !text-base">
            {saving ? "Saving…" : "Save order"}
          </Button>
        </Card>
      </form>
    </>
  );
}
