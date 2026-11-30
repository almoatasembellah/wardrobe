import { Suspense } from "react";

import { CartPage } from "@/components/site/CartPage";
import type { Locale } from "@/lib/i18n";
import { site } from "@/lib/siteCopy";

export async function generateMetadata({ params }: PageProps<"/[locale]/cart">) {
  const { locale } = await params;
  return { title: site(locale as Locale).cart.title };
}

export default async function Page({ params }: PageProps<"/[locale]/cart">) {
  const { locale } = await params;
  return (
    <Suspense>
      <CartPage locale={locale as Locale} />
    </Suspense>
  );
}
