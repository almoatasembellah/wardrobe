"use client";

import Link from "next/link";
import { use, useState } from "react";

import { canEdit, useCurrentUser } from "@/components/admin/Shell";
import { Button, Card, ErrorNote, PageHeader, Select, fmtDate } from "@/components/admin/ui";
import { adminFetch, useAdmin, type OrderDetail } from "@/lib/adminApi";

import { ORDER_STATUS_LABEL, PAYMENT_LABEL, StatusPill } from "@/components/admin/orders";

const money = (v: string, cur: string) => `${Number(v).toLocaleString("en", { minimumFractionDigits: 2 })} ${cur}`;

export default function OrderPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const user = useCurrentUser();
  const { data: o, error, setData } = useAdmin<OrderDetail>(`/orders/${id}`);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!o) return <ErrorNote error={error} />;
  const editor = canEdit(user);

  const act = async (fn: () => Promise<OrderDetail>, ok: string) => {
    setBusy(true);
    try {
      setData(await fn());
      setMsg(ok);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };
  const patch = (json: Record<string, unknown>, ok: string) => act(() => adminFetch<OrderDetail>(`/orders/${id}`, { method: "PATCH", json }), ok);

  return (
    <>
      <p className="mb-2 text-sm">
        <Link href="/admin/orders" className="text-ink-muted hover:underline">← Orders</Link>
      </p>
      <PageHeader
        title={`Order ${o.number}`}
        subtitle={<>{o.brand_name} · {fmtDate(o.created_at)} · {o.source === "manual" ? "recorded by staff" : "placed on the site"}</>}
        actions={<StatusPill status={o.status} />}
      />
      {msg && <p className="mb-4 rounded-xl bg-bg px-4 py-3 text-sm">{msg}</p>}

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <div className="space-y-6">
          <Card>
            <h2 className="text-lg font-semibold">Items</h2>
            <ul className="mt-3 divide-y divide-line">
              {o.items.map((i) => (
                <li key={i.id} className="flex flex-wrap justify-between gap-3 py-3">
                  <div className="min-w-0">
                    <p className="font-medium">{i.quantity} × {i.product_name}</p>
                    <p className="text-sm text-ink-muted">
                      {[i.size && `Size ${i.size}`, i.color].filter(Boolean).join(" · ") || "—"}
                      {i.store_url && (
                        <> · <a href={i.store_url} target="_blank" rel="noopener noreferrer" className="underline">store page ↗</a></>
                      )}
                    </p>
                  </div>
                  <p className="tabular-nums">{money(i.line_total, o.currency)}</p>
                </li>
              ))}
            </ul>
            <dl className="mt-3 space-y-1 border-t border-line pt-3 text-sm">
              <div className="flex justify-between"><dt className="text-ink-muted">Subtotal</dt><dd>{money(o.subtotal, o.currency)}</dd></div>
              <div className="flex justify-between"><dt className="text-ink-muted">Shipping</dt><dd>{money(o.shipping_fee, o.currency)}</dd></div>
              <div className="flex justify-between text-base font-semibold"><dt>Total</dt><dd>{money(o.total, o.currency)}</dd></div>
            </dl>
          </Card>

          <Card>
            <h2 className="text-lg font-semibold">Customer</h2>
            <dl className="mt-3 grid gap-x-6 gap-y-2 text-[15px] sm:grid-cols-2">
              <div><dt className="text-xs text-ink-muted">Name</dt><dd>{o.customer_name}</dd></div>
              <div><dt className="text-xs text-ink-muted">Phone</dt><dd><a href={`tel:${o.customer_phone}`} className="underline">{o.customer_phone}</a></dd></div>
              {o.customer_email && <div><dt className="text-xs text-ink-muted">Email</dt><dd className="break-all"><a href={`mailto:${o.customer_email}`} className="underline">{o.customer_email}</a></dd></div>}
              <div className="sm:col-span-2"><dt className="text-xs text-ink-muted">Address</dt><dd>{o.address}, {o.city}</dd></div>
              {o.notes && <div className="sm:col-span-2"><dt className="text-xs text-ink-muted">Notes</dt><dd className="whitespace-pre-wrap">{o.notes}</dd></div>}
            </dl>
          </Card>
        </div>

        <div className="space-y-6">
          <Card>
            <h2 className="text-lg font-semibold">Status</h2>
            <p className="mt-1 text-sm text-ink-muted">
              {PAYMENT_LABEL[o.payment_method]} · payment <b>{o.payment_status}</b>
              {o.payment_reference && <> · ref {o.payment_reference}</>}
            </p>
            {editor && (
              <div className="mt-4 grid gap-3">
                <Select
                  value={o.status}
                  onChange={(e) => patch({ status: e.target.value }, "Status updated.")}
                  options={Object.entries(ORDER_STATUS_LABEL)}
                  aria-label="Order status"
                />
                <Select
                  value={o.payment_status}
                  onChange={(e) => patch({ payment_status: e.target.value }, "Payment status updated.")}
                  options={[["unpaid", "Unpaid"], ["paid", "Paid"], ["failed", "Failed"], ["refunded", "Refunded"]]}
                  aria-label="Payment status"
                />
              </div>
            )}
          </Card>

          <Card>
            <h2 className="text-lg font-semibold">Sent to the brand</h2>
            <p className="mt-1 text-sm text-ink-muted">
              {o.forwarded_at ? `Last sent ${fmtDate(o.forwarded_at)}.` : "Not delivered automatically yet."}{" "}
              Channels: {[o.brand_channels.email && "email", o.brand_channels.webhook && "webhook", o.brand_channels.whatsapp && "WhatsApp"].filter(Boolean).join(", ") || "none"} ·{" "}
              <Link href={`/admin/brands/${o.brand_id}`} className="underline">brand settings</Link>
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              {editor && (
                <Button disabled={busy} onClick={() => act(() => adminFetch<OrderDetail>(`/orders/${id}/forward`, { method: "POST" }), "Sent again — see the log below.")}>
                  Send to brand again
                </Button>
              )}
              {o.whatsapp_link && (
                <a href={o.whatsapp_link} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-10 items-center rounded-full bg-[#1f9d55] px-4 text-sm font-medium text-white hover:brightness-110">
                  Send on WhatsApp
                </a>
              )}
            </div>
            {o.forward_log && <pre className="mt-4 max-h-60 overflow-auto whitespace-pre-wrap rounded-xl bg-bg p-3 text-xs leading-relaxed">{o.forward_log}</pre>}
          </Card>
        </div>
      </div>
    </>
  );
}
