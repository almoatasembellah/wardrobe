"use client";

import Link from "next/link";
import { useState } from "react";

import { canEdit, useCurrentUser } from "@/components/admin/Shell";
import { Badge, ErrorNote, Input, PageHeader, Pager, fmtDate } from "@/components/admin/ui";
import { PAYMENT_LABEL, StatusPill } from "@/components/admin/orders";
import { useAdmin, type OrderRow, type Page } from "@/lib/adminApi";

const TABS: [string, string][] = [
  ["", "All"],
  ["placed", "New"],
  ["forwarded", "Sent to brand"],
  ["shipped", "Shipped"],
  ["pending_payment", "Waiting for payment"],
  ["cancelled", "Cancelled"],
];

export default function OrdersPage() {
  const user = useCurrentUser();
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const { data, error } = useAdmin<Page<OrderRow>>(
    `/orders?page=${page}${status ? `&status=${status}` : ""}${search ? `&q=${encodeURIComponent(search)}` : ""}`,
  );
  const { data: summary } = useAdmin<{ by_status: Record<string, number>; paid_total: string; checkout: string[] }>("/orders/summary");

  return (
    <>
      <PageHeader
        title="Orders"
        subtitle={
          summary && summary.checkout.length === 0 ? (
            <>
              Checkout on the site is off. Turn it on in <Link href="/admin/payments" className="underline">Payments</Link>; you can still record orders by hand.
            </>
          ) : (
            "Orders placed on Wardrobe and orders you recorded. Each one is sent to its brand."
          )
        }
        actions={
          canEdit(user) && (
            <Link href="/admin/orders/new" className="inline-flex min-h-10 items-center rounded-full bg-ink px-4 text-sm font-medium text-white hover:bg-ink/85">
              + New order
            </Link>
          )
        }
      />

      <div className="mb-5 flex flex-wrap items-center gap-2">
        {TABS.map(([value, label]) => (
          <button
            key={value}
            type="button"
            onClick={() => {
              setStatus(value);
              setPage(1);
            }}
            className={`min-h-10 rounded-full px-4 text-sm transition ${status === value ? "bg-ink text-white" : "border border-line bg-card hover:border-ink/40"}`}
          >
            {label}
            {value && summary?.by_status[value] ? <span className="ms-1.5 opacity-60">{summary.by_status[value]}</span> : null}
          </button>
        ))}
        <form
          className="ms-auto w-full sm:w-72"
          onSubmit={(e) => {
            e.preventDefault();
            setSearch(q.trim());
            setPage(1);
          }}
        >
          <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search number, name or phone" />
        </form>
      </div>

      <ErrorNote error={error} />
      {data && data.items.length === 0 && (
        <div className="admin-card p-10 text-center text-ink-muted">No orders yet{status ? " in this list" : ""}.</div>
      )}
      {data && data.items.length > 0 && (
        <>
          <ul className="grid gap-3">
            {data.items.map((o) => (
              <li key={o.id}>
                <Link href={`/admin/orders/${o.id}`} className="admin-card admin-lift flex flex-wrap items-center gap-x-6 gap-y-2 p-4 md:p-5">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold">{o.number}</span>
                      <StatusPill status={o.status} />
                      {o.source === "manual" && <Badge value="manual" />}
                      {o.group_number && <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-900">One Order {o.group_number}</span>}
                    </div>
                    <p className="mt-1 truncate text-sm text-ink-muted">
                      {o.customer_name} · {o.customer_phone} · {o.city}
                    </p>
                  </div>
                  <div className="text-sm">
                    <p className="font-medium">{o.brand_name}</p>
                    <p className="text-ink-muted">{o.items_count} item(s)</p>
                  </div>
                  <div className="text-end">
                    <p className="text-lg font-semibold tabular-nums">
                      {Number(o.total).toLocaleString("en")} {o.currency}
                    </p>
                    <p className="text-xs text-ink-muted">
                      {PAYMENT_LABEL[o.payment_method]} · {o.payment_status}
                    </p>
                  </div>
                  <p className="w-full text-xs text-ink-muted md:w-auto">{fmtDate(o.created_at)}</p>
                </Link>
              </li>
            ))}
          </ul>
          <Pager page={data.page} total={data.total} pageSize={data.page_size} onPage={setPage} />
        </>
      )}
    </>
  );
}
