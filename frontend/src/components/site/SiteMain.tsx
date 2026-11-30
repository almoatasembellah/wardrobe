"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

/** The home page runs full-bleed; every other page sits in the 88rem shell. */
export function SiteMain({ locale, children }: { locale: string; children: ReactNode }) {
  const isHome = usePathname() === `/${locale}`;
  return (
    <main id="main" className={isHome ? "" : "shell"}>
      {children}
    </main>
  );
}
