import type { Price } from "@/lib/api";
import { formatMoney, hoursSince } from "@/lib/format";
import { t, type Locale } from "@/lib/i18n";

/**
 * Never shows a stale or unchecked price as a live confirmed price (spec §9):
 * - current → price (+ verified original price & discount)
 * - stale   → "Last seen price" label + age
 * - unknown → "Price not verified"
 */
export function PriceTag({
  price,
  locale,
  size = "sm",
}: {
  price: Price | null;
  locale: Locale;
  size?: "sm" | "lg";
}) {
  const d = t(locale);
  if (!price?.amount) {
    return <p className="text-sm text-ink-muted">{d.price.notVerified}</p>;
  }
  const big = size === "lg";
  const amount = formatMoney(locale, price.amount, price.currency);
  const age = hoursSince(price.last_checked_at);

  if (price.status !== "current") {
    return (
      <div>
        <p className="text-xs uppercase tracking-wide text-warn">
          {price.status === "stale" ? d.price.lastSeen : d.price.notVerified}
        </p>
        <p className={big ? "text-2xl text-ink-muted" : "text-sm text-ink-muted"}>{amount}</p>
        {age !== null && (
          <p className="text-xs text-ink-muted">
            {d.price.checked} {d.timeAgo(age)}
          </p>
        )}
      </div>
    );
  }

  return (
    <div className="flex flex-wrap items-baseline gap-x-2">
      <span className={big ? "font-display text-3xl" : "text-sm font-medium"}>{amount}</span>
      {price.original_amount && (
        <>
          <s className="text-sm text-ink-muted">
            {formatMoney(locale, price.original_amount, price.currency)}
          </s>
          {/* Cards show the discount as a badge on the photo; the product page spells it out. */}
          {big && (
            <span className="rounded-full bg-sale/10 px-2 py-0.5 text-xs font-medium text-sale">
              −{price.discount_percent}% {d.price.off}
            </span>
          )}
        </>
      )}
      {big && age !== null && (
        <span className="w-full text-xs text-ink-muted">
          {d.price.checked} {d.timeAgo(age)}
        </span>
      )}
    </div>
  );
}
