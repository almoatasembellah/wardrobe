import { Suspense } from "react";

import { CheckoutResult } from "@/components/site/CheckoutResult";
import type { Locale } from "@/lib/i18n";
import { site } from "@/lib/siteCopy";

export async function generateMetadata({ params }: PageProps<"/[locale]/checkout/result">) {
  const { locale } = await params;
  return { title: site(locale as Locale).checkout.title, robots: { index: false } };
}

export default async function ResultPage({ params }: PageProps<"/[locale]/checkout/result">) {
  const { locale } = await params;
  return (
    <Suspense>
      <CheckoutResult locale={locale as Locale} />
    </Suspense>
  );
}
