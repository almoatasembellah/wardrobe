"use client";

import Link from "next/link";

import { cart, cartCount } from "@/lib/deviceStore";
import type { Locale } from "@/lib/i18n";
import { site } from "@/lib/siteCopy";

export function CartButton({ locale }: { locale: Locale }) {
  const n = cartCount(cart.use());
  const label = site(locale).cart.title;
  return (
    <Link href={`/${locale}/cart`} aria-label={n ? `${label} (${n})` : label} className="glass relative grid size-10 place-items-center">
      <svg viewBox="0 0 24 24" className="size-[18px]" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden>
        <path d="M5 7h14l-1.2 11.2a2 2 0 0 1-2 1.8H8.2a2 2 0 0 1-2-1.8L5 7zM9 7V6a3 3 0 0 1 6 0v1" />
      </svg>
      {n > 0 && (
        <span className="absolute -end-1.5 -top-1.5 grid min-w-5 place-items-center rounded-full bg-[var(--accent)] px-1 text-[11px] font-semibold text-white">
          {n}
        </span>
      )}
    </Link>
  );
}
