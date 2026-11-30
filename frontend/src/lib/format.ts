import type { Locale } from "./i18n";

export function formatMoney(locale: Locale, amount: string, currency: string): string {
  return new Intl.NumberFormat(locale === "ar" ? "ar-EG" : "en-EG", {
    style: "currency",
    currency,
    maximumFractionDigits: Number(amount) % 1 === 0 ? 0 : 2,
  }).format(Number(amount));
}

export function hoursSince(iso: string | null): number | null {
  if (!iso) return null;
  return (Date.now() - new Date(iso).getTime()) / 36e5;
}

export function localized(locale: Locale, en: string, ar: string | null | undefined): string {
  return locale === "ar" && ar ? ar : en;
}
