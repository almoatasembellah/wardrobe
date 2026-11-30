/** Shared labels for the admin order pages. */

export const ORDER_STATUS_LABEL: Record<string, string> = {
  pending_payment: "Waiting for payment",
  placed: "New",
  forwarded: "Sent to brand",
  confirmed: "Brand confirmed",
  shipped: "Shipped",
  delivered: "Delivered",
  cancelled: "Cancelled",
  refunded: "Refunded",
  payment_failed: "Payment failed",
};

export const PAYMENT_LABEL: Record<string, string> = {
  card: "Card (Paymob)",
  cod: "Cash on delivery",
  manual: "Manual",
  paid_elsewhere: "Paid elsewhere",
};

export function StatusPill({ status }: { status: string }) {
  const tone: Record<string, string> = {
    placed: "bg-[var(--accent-soft)] text-[var(--accent)]",
    forwarded: "bg-blue-100 text-blue-900",
    confirmed: "bg-blue-100 text-blue-900",
    shipped: "bg-violet-100 text-violet-900",
    delivered: "bg-green-100 text-green-900",
    pending_payment: "bg-amber-100 text-amber-900",
    payment_failed: "bg-red-100 text-red-900",
    cancelled: "bg-neutral-200 text-neutral-700",
    refunded: "bg-neutral-200 text-neutral-700",
  };
  return <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium ${tone[status] ?? "bg-surface"}`}>{ORDER_STATUS_LABEL[status] ?? status}</span>;
}

