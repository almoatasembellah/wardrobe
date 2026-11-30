"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { formatMoney } from "@/lib/format";
import type { Locale } from "@/lib/i18n";
import { site } from "@/lib/siteCopy";

import { LogoMark } from "./Marks";

interface PublicOrder {
  order: string;
  status: string;
  payment_method: string;
  payment_status: string;
  total: string;
  currency: string;
  brand: string;
  items: { name: string; size: string | null; quantity: number; unit_price: string }[];
  parts?: { order: string; brand: string; status: string; shipping_fee: string; total: string; items: { name: string; size: string | null; quantity: number; unit_price: string }[] }[];
}

/** After checkout (cash on delivery) or after Paymob sends the buyer back. */
export function CheckoutResult({ locale }: { locale: Locale }) {
  const c = site(locale).checkout;
  const params = useSearchParams();
  const number = params.get("order") ?? "";
  const token = params.get("token") ?? "";
  const [order, setOrder] = useState<PublicOrder | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    if (!number || !token) return;
    let stop = false;
    let tries = 0;
    const paymob: Record<string, string> = {};
    params.forEach((v, k) => {
      if (k !== "order" && k !== "token") paymob[k] = v;
    });
    const load = async () => {
      try {
        const r = paymob.hmac
          ? await fetch("/api/v1/payments/paymob/return", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ order: number, token, params: paymob }),
            })
          : await fetch(`/api/v1/orders/${encodeURIComponent(number)}?token=${encodeURIComponent(token)}`);
        if (!r.ok) throw new Error();
        const data: PublicOrder = await r.json();
        if (stop) return;
        setOrder(data);
        // Waiting for Paymob's confirmation: check again for up to ~2 minutes.
        if (data.status === "pending_payment" && tries++ < 40) setTimeout(load, 3000);
      } catch {
        if (!stop) setError(true);
      }
    };
    load();
    return () => {
      stop = true;
    };
  }, [number, token, params]);

  if (error || !number) {
    return <p className="mx-auto max-w-xl py-24 text-center">{c.failed}</p>;
  }
  if (!order) {
    return <p className="mx-auto max-w-xl py-24 text-center text-ink-muted">…</p>;
  }

  const failed = order.status === "payment_failed";
  const pending = order.status === "pending_payment";
  const next = failed ? c.failedPay : pending ? c.pendingNext : order.payment_status === "paid" ? c.paidNext : c.codNext;

  return (
    <div className="mx-auto flex max-w-xl flex-col items-center gap-5 py-20 text-center">
      <span className={`grid size-16 place-items-center rounded-full text-2xl ${failed ? "bg-red-50 text-sale" : "bg-[#0a0a0a] text-[#cf8047]"}`}>
        {failed ? "!" : <LogoMark />}
      </span>
      <h1 className="font-display text-3xl md:text-4xl">{failed ? c.failedPay.split(".")[0] : c.thanks}</h1>
      <p className="text-lg font-medium">{c.received(order.order)}</p>
      <p className="max-w-md text-ink-muted">{next}</p>
      {order.parts && order.parts.length > 1 && (
        <p className="text-sm text-ink-muted">🚚 {site(locale).cart.shippingEach}</p>
      )}
      {order.parts && order.parts.length > 1 ? (
        <div className="w-full space-y-3 text-start">
          {order.parts.map((part) => (
            <ul key={part.order} className="divide-y divide-line rounded-2xl border border-line bg-card">
              <li className="flex justify-between px-5 py-3 text-sm font-semibold">
                <span>{site(locale).cart.shipsFrom(part.brand)}</span>
                <span className="text-ink-muted">{part.order}</span>
              </li>
              {part.items.map((i, k) => (
                <li key={k} className="flex justify-between gap-4 px-5 py-2.5 text-sm">
                  <span>{i.quantity} × {i.name}{i.size ? ` (${i.size})` : ""}</span>
                  <span className="shrink-0">{formatMoney(locale, i.unit_price, order.currency)}</span>
                </li>
              ))}
              <li className="flex justify-between px-5 py-2.5 text-sm text-ink-muted">
                <span>{c.shipping}</span>
                <span>{formatMoney(locale, part.shipping_fee, order.currency)}</span>
              </li>
            </ul>
          ))}
          <p className="flex justify-between rounded-2xl bg-card px-5 py-3 font-semibold ring-1 ring-line">
            <span>{c.total}</span>
            <span>{formatMoney(locale, order.total, order.currency)}</span>
          </p>
        </div>
      ) : (
      <ul className="w-full divide-y divide-line rounded-2xl border border-line bg-card text-start">
        {order.items.map((i, k) => (
          <li key={k} className="flex justify-between gap-4 px-5 py-3 text-sm">
            <span>
              {i.quantity} × {i.name}
              {i.size ? ` (${i.size})` : ""}
            </span>
            <span className="shrink-0">{formatMoney(locale, i.unit_price, order.currency)}</span>
          </li>
        ))}
        <li className="flex justify-between px-5 py-3 font-semibold">
          <span>{c.total}</span>
          <span>{formatMoney(locale, order.total, order.currency)}</span>
        </li>
      </ul>
      )}
      <Link href={`/${locale}/products`} className="btn btn-primary mt-2">
        {c.keepShopping}
      </Link>
    </div>
  );
}
