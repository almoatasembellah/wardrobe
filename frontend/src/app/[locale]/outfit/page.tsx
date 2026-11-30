import { Suspense } from "react";

import { OutfitBuilder } from "@/components/site/OutfitBuilder";
import type { Locale } from "@/lib/i18n";
import { site } from "@/lib/siteCopy";

export async function generateMetadata({ params }: PageProps<"/[locale]/outfit">) {
  const { locale } = await params;
  return { title: site(locale as Locale).outfit.title };
}

export default async function Page({ params }: PageProps<"/[locale]/outfit">) {
  const { locale } = await params;
  return (
    <Suspense>
      <OutfitBuilder locale={locale as Locale} />
    </Suspense>
  );
}
