"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { t, type Locale } from "@/lib/i18n";

function Switch({ locale }: { locale: Locale }) {
  const pathname = usePathname();
  const params = useSearchParams();
  const other: Locale = locale === "ar" ? "en" : "ar";
  const rest = pathname.replace(/^\/(ar|en)/, "");
  const qs = params.toString();
  return (
    <Link
      href={`/${other}${rest}${qs ? `?${qs}` : ""}`}
      hrefLang={other}
      className="shrink-0 text-sm hover:underline"
    >
      {t(locale).language}
    </Link>
  );
}

export function LanguageSwitch({ locale }: { locale: Locale }) {
  return (
    <Suspense>
      <Switch locale={locale} />
    </Suspense>
  );
}
